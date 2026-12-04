import sys
from agent_common import SWEBenchTaskInput, run_agent
from agent_swebench.agent_swebench import SWEBenchAgent
from agent_swebench.docker import SWEBenchDockerManager


def main() -> int:
    return run_agent(
        agent_cls=SWEBenchAgent,
        task_model=SWEBenchTaskInput,
        mcp_script="../mcp_tools_swebench.py",
        config_path="../swebench_config.json",
        docker_cls=SWEBenchDockerManager,
    )


if __name__ == "__main__":
    sys.exit(main())
