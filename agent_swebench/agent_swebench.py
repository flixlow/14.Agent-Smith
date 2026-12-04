import logging
import time

from agent_common import (
    Agent,
    AgentConfig,
    Extractor,
    LLMClient,
    Message,
    Role,
    Status,
    SWEBenchConfig,
    SWEBenchTaskInput,
)

from agent_swebench.writer import Writer
from sandbox import Sandbox

logger = logging.getLogger(__name__)


class SWEBenchAgent(Agent[SWEBenchTaskInput]):
    benchmark = "swebench"
    config_model: type[AgentConfig] = SWEBenchConfig
    code: str = ""
    solution: str = ""
    status: Status = Status.NEUTRAL

    def __init__(
            self,
            client: LLMClient,
            extractor: Extractor,
            sandbox: Sandbox,
            output_file: str,
            config: AgentConfig) -> None:

        super().__init__(client, extractor, sandbox, output_file, config)
        self.history: list[Message] = []

    @property
    def task_id(self) -> str:
        return self.task.instance_id

    def _update_history(self, assistant_reply: str, user_msg: Message) -> None:
        self.history.extend([
            Message(role=Role.ASSISTANT, content=assistant_reply), user_msg,
        ])
        self.history[:] = self.history[:2] + self.history[2:][-30:]

    def get_system_prompt(self) -> str:
        return Writer.system(self.sandbox.tools).content

    def initialize(self, task: SWEBenchTaskInput) -> None:
        self.history = [
            Writer.system(self.sandbox.tools),
            Writer.task(task, resources=self.sandbox.ressources),
        ]
        self.task: SWEBenchTaskInput = task
        self.start_time: float = time.time()

    def thought(self) -> None:
        self.raw_text = ""

        llm_answer = self.client.call_llm(self.history)
        if llm_answer is None:
            logger.info("No valid response from LLM.")
            self.set_status(Status.NO_ANSWER)
            return

        raw_text = llm_answer.content or ''
        if not raw_text and llm_answer.reasoning:
            logger.warning("Empty content, falling back on reasoning.")
            raw_text = llm_answer.reasoning

        if not raw_text:
            logger.info("Empty response from LLM.")
            self.set_status(Status.NO_ANSWER)
            return

        self.raw_text = raw_text

    def extracting(self) -> None:
        if self.status != Status.NEUTRAL:
            return

        raw_extracted_code = self.extractor.extract_code(self.raw_text)
        logger.info(f"Extracted code: {raw_extracted_code}")

        if not raw_extracted_code:
            logger.info("No valid code extracted.")
            self.set_status(Status.NO_CODE)
        else:
            self.code = self.extractor.clean_code(raw_extracted_code)

    def acting(self) -> None:
        if self.status in {Status.NO_ANSWER, Status.NO_CODE}:
            return

        exec_result = self.sandbox.execute(self.code)
        self._record_sandbox_step(
            self.code, exec_result.stdout, exec_result.stderr
        )

        self.stdout, self.stderr = exec_result.stdout, exec_result.stderr
        self.solution = exec_result.solution

        if self.solution:
            self.set_status(Status.FINISHED)

        elif not self.stdout and not self.stderr:
            self.set_status(Status.NO_OUTPUT)

        elif self.stderr:
            self.set_status(Status.CRASH)

        elif self.stdout and not self.stderr:
            self.set_status(Status.OUTPUT)

    def observation(self) -> None:
        match self.status:
            case Status.NO_ANSWER:
                self._update_history('', Writer.no_answer())

            case Status.NO_CODE:
                msg = Writer.no_code()
                self._record_sandbox_step("", "", msg.content)
                self._update_history(self.raw_text, msg)

            case Status.NO_OUTPUT:
                self._update_history(self.code, Writer.no_output())

            case Status.CRASH:
                self._update_history(
                    self.code, Writer.crash(self.stderr, self.stdout)
                )

            case Status.OUTPUT:
                self._update_history(
                    self.raw_text, Writer.observation(self.stdout)
                )

            case Status.FINISHED:
                return
