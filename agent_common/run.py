import asyncio
import logging
import shlex
import signal
import sys
from pathlib import Path
from typing import Any

from agent_common.agent_abc import Agent
from agent_common.errors import AgentError
from agent_common.extractor import Extractor
from agent_common.llm_client import LLMClient
from agent_common.logger.config_logging import setup_logging
from agent_common.models import SWEBenchTaskInput, TaskInputT
from agent_common.parsing import (
    load_global_config,
    parse_arguments,
    parse_task,
)
from sandbox import (
    Sandbox,
    SandboxConfigManager,
    TransportData,
    TransportType,
)


def create_sandbox(
        mcp_script: str,
        mcp_env: dict[str, str] | None = None) -> Sandbox:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    config = SandboxConfigManager(
        "../sandbox_template.json"
    ).get_config()
    sandbox = Sandbox(config)
    transport = TransportData(TransportType.STDIO, mcp_script, mcp_env)
    loop.run_until_complete(sandbox.setup(transport))
    return sandbox


def run_agent(
    agent_cls: type[Agent[TaskInputT]],
    task_model: type[TaskInputT],
    mcp_script: str,
    config_path: str,
    docker_cls: type[Any] | None = None,
) -> int:

    try:
        setup_logging()
        logger = logging.getLogger(__name__)
        client: LLMClient | None = None
        signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(143))
        args = parse_arguments(sys.argv[1:])
        agent_config = load_global_config(config_path, agent_cls.config_model)
        task = parse_task(args.task_file, task_model)
        client = LLMClient(
            model=args.model_name,
            url=args.provider_url,
            max_tokens=agent_config.max_tokens,
            max_input_tokens=agent_config.max_input_tokens,
            max_output_tokens=agent_config.max_output_tokens,
            timeout=agent_config.timeout,
            temperature=agent_config.temperature,
        )

        if docker_cls is not None and isinstance(task, SWEBenchTaskInput):
            mcp_path = Path(mcp_script).resolve()
            if not mcp_path.is_file():
                raise AgentError(f"MCP server not found: {mcp_path}")
            with docker_cls(
                docker_image=task.docker_image,
                eval_script=task.eval_script,
                mcp_tools_path=mcp_path,
                repo=task.repo,
            ) as docker:
                sandbox = create_sandbox(
                    shlex.join(docker.get_mcp_command()),
                    mcp_env=docker.get_mcp_env())
                agent = agent_cls(
                    client=client,
                    extractor=Extractor(),
                    sandbox=sandbox,
                    output_file=args.output,
                    config=agent_config,
                )
                agent.run(task)
        else:
            sandbox = create_sandbox(f"python {mcp_script}")
            agent = agent_cls(
                client=client,
                extractor=Extractor(),
                sandbox=sandbox,
                output_file=args.output,
                config=agent_config,
            )
            agent.run(task)
        return 0

    except AgentError as error:
        logger.error(f"Application error [{type(error).__name__}]: {error}")
        return 1
    except KeyboardInterrupt:
        logger.warning("Manual interruption by the user.")
        return 130

    finally:
        if client is not None:
            client.close()
