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

    def acting(self) -> None:
        if self.status != Status.NEUTRAL:
            return

        exec_result = self.sandbox.execute(self.code)
        self.stdout = exec_result.stdout
        self.stderr = exec_result.stderr
        self.solution = exec_result.solution
        self._record_sandbox_step(self.code, self.stdout, self.stderr)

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
