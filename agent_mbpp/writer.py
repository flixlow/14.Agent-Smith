from enum import Enum

from agent_common import MBPPTaskInput, MBPPToolOutput, Role, TextMessage


class AgentMsg(Enum):
    MAX_ITERATIONS = "Max iterations reached without calling final_answer."
    CONFIG_FAILURE = "Configuration failure: {error}"


class Writer:

    @classmethod
    def system(cls, tools_doc: str) -> TextMessage:
        return cls._msg(
            Role.SYSTEM,
            "detailed thinking off\n"
            "/no_think\n"
            "You are a Python agent solving MBPP tasks in a sandbox.\n"
            f"Tools:\n{tools_doc}\n"
            "Built-in: final_answer(code: str) -> None\n"
            "Variables persist across turns.\n\n"
            "RULES:\n"
            "1. Output ONLY one ```python ... ``` block.\n"
            "2. Test and submit in the same block:\n"
            "```python\n"
            "code = '''def ...'''\n"
            "res = run_tests(code=code, test_list=...)\n"
            "print(res)\n"
            f"if '{MBPPToolOutput.SUCCESS.value}' in res:\n"
            "    final_answer(code)\n"
            "```\n"
            "3. Never call `final_answer` if tests fail."
        )

    @classmethod
    def task(
        cls, task: MBPPTaskInput, resources: str = ""
    ) -> TextMessage:
        context = f"\n\n{resources}" if resources else ""
        return cls._msg(
            Role.USER,
            f"Task: {task.task_definition}\n"
            "Signature:\n"
            f"{task.function_definition}\n"
            f"test_imports = {task.test_imports}\n"
            f"test_list = {task.test_list}"
            f"{context}"
        )

    @classmethod
    def no_answer(cls) -> TextMessage:
        return cls._msg(
            Role.USER,
            "[FORMAT ERROR] Empty response.\n"
            "Output ONLY one ```python ... ``` block."
        )

    @classmethod
    def no_code(cls, context: str = "") -> TextMessage:
        context_block = f"{context.rstrip()}\n" if context else ""
        return cls._msg(
            Role.USER,
            "[FORMAT ERROR] No ```python ... ``` block found.\n"
            f"{context_block}"
            "Output ONLY one ```python ... ``` block."
        )

    @classmethod
    def code_crash(cls, code: str, stderr: str, stdout: str) -> TextMessage:
        return cls._msg(
            Role.USER,
            "[EXECUTION CRASH] Your Python code crashed during execution.\n"
            f"Previous Code:\n{cls.code_block(code)}\n"
            f"Stderr:\n{stderr}\n"
            f"Stdout:\n{stdout}\n"
            "Fix `code`, run `print(run_tests(code=code, test_list=...))`, "
            "and call `final_answer(code)` if tests pass."
        )

    @classmethod
    def assert_crash(cls, code: str, stdout: str) -> TextMessage:
        return cls._msg(
            Role.USER,
            "[TEST FAILURE] Your code failed an assertion test.\n"
            f"Previous Code:\n{cls.code_block(code)}\n"
            f"Test Output:\n{stdout}\n"
            "Fix `code`, run `print(run_tests(code=code, test_list=...))`, "
            "and call `final_answer(code)` if tests pass."
        )

    @classmethod
    def assert_passed(cls) -> TextMessage:
        return cls._msg(
            Role.USER,
            "[TESTS PASSED] Output ONLY one ```python ... ``` block calling "
            "`final_answer` with the function source string."
        )

    @classmethod
    def final_answer_crash(cls, stderr: str = "") -> TextMessage:
        return cls._msg(
            Role.USER,
            "[SUBMISSION ERROR] Tests already passed.\n"
            f"{stderr}\n"
            "Output ONLY one ```python ... ``` block calling "
            "`final_answer` with the function source string."
        )

    @classmethod
    def missing_tests(cls, code: str) -> TextMessage:
        return cls._msg(
            Role.USER,
            "[NO TEST OUTPUT] Your code ran without errors, "
            "but `run_tests` was not printed and `final_answer` "
            "was not called.\n"
            f"Previous Code:\n{cls.code_block(code)}\n"
            "Assign the function string to `code`, run "
            "`print(run_tests(code=code, test_list=...))`, "
            "and call `final_answer(code)` if tests pass."
        )

    @classmethod
    def _msg(cls, role: Role, content: str) -> TextMessage:
        return TextMessage(role=role, content=content)

    @classmethod
    def code_block(cls, code: str) -> str:
        return f"```python\n{code}\n```"
