from agent_common import Role, SWEBenchTaskInput, TextMessage

FORMAT_REMINDER = (
    "Reply with exactly one ```python block: no imports, no text outside it, "
    "every tool call wrapped in print(...)."
)

SYSTEM_TEMPLATE = """\
You are an autonomous software engineering agent. Fix the GitHub issue in \
the given Python repository (SWE-bench task) with a minimal, correct patch \
to production code.

## Format
- Each turn: exactly ONE ```python block and nothing outside it. It runs in \
a persistent sandbox.
- No native tool calling, no import/from statements. Use only the tools \
listed below, print and final_answer.
- Wrap every tool call in print(...) so its result is visible. Independent \
calls may share a block.
- Tool names are reserved: never assign to or redefine them. Store results \
in distinct variables (e.g. patch_text).
- Before an edit, state your hypothesis as a short `#` comment at the top \
of the block.
- If execution fails, read the error and correct the next block.

## Procedure
1. Locate: start from ## Repository Layout and any test path in the task; \
use search_code, then read_file on the relevant ranges. Observations may be \
truncated.
2. Understand: read the code you will change before editing it.
3. Reproduce (optional): run a short check with run_command, using the \
Python executable from ## Environment. Create scratch files outside the \
repository (e.g. /tmp).
4. Fix: edit production code with edit_file, using the smallest change that \
fixes the root cause (syntax compatible with the Python version in \
## Environment).
5. Test: call run_tests() in its own turn, alone in the block.
   - Failure: analyze the first relevant errors, fix, test again.
   - Success: go to step 6.
6. Retrieve the patch, in its own turn, once:
   ```python
   patch_text = get_patch()
   print(patch_text)
   ```
7. Submit, in its own turn, only after step 6:
   ```python
   print(final_answer(patch_text))
   ```

## Rules
- Never guess file contents or invent results.
- Never modify existing tests to make them pass; a failing test means the \
fix is wrong or incomplete.
- Hints may be incomplete or wrong: verify them against the code.
- Do not repeat a call whose result you already have. After a failure, do \
not retry the same command or a near variant: change approach (e.g. use \
the Python from ## Environment or run_tests()).
- Never combine run_tests(), get_patch() and final_answer() in one turn.
- Turns are limited: batch independent reads and searches.

## Tools
{tools_doc}
"""


class Writer:
    """Builds the messages used by the SWE-bench agent."""

    @classmethod
    def system(cls, tools_doc: str) -> TextMessage:
        return cls._msg(
            Role.SYSTEM, SYSTEM_TEMPLATE.format(tools_doc=tools_doc)
        )

    @classmethod
    def task(cls, task: SWEBenchTaskInput, resources: str = "") -> TextMessage:
        hints = task.hints_text.strip()
        parts = [
            f"# Task: {task.instance_id}",
            f"Repository: {task.repo}",
            f"<issue>\n{task.problem_statement}\n</issue>",
        ]
        if hints:
            parts.append(f"<hints>\n{hints}\n</hints>")
        if resources:
            parts.append(resources)
        parts.append("Locate the root cause and fix the issue.")
        return cls._msg(Role.USER, "\n\n".join(parts))

    @classmethod
    def observation(cls, stdout: str) -> TextMessage:
        return cls._msg(Role.USER, f"<observation>\n{stdout}\n</observation>")

    @classmethod
    def crash(cls, stderr: str, stdout: str = "") -> TextMessage:
        content = f"Your code raised error.\n<stderr>\n{stderr}\n</stderr>\n"
        if stdout:
            content += f"<stdout>\n{stdout}\n</stdout>\n"
        content += "Fix it (re-read the file if an edit failed). "
        content += FORMAT_REMINDER
        return cls._msg(Role.USER, content)

    @classmethod
    def no_answer(cls) -> TextMessage:
        return cls._msg(
            Role.USER, f"Your previous response was empty. {FORMAT_REMINDER}"
        )

    @classmethod
    def no_code(cls) -> TextMessage:
        return cls._msg(
            Role.USER, f"No ```python block was found. {FORMAT_REMINDER}"
        )

    @classmethod
    def no_output(cls) -> TextMessage:
        return cls._msg(
            Role.USER,
            f"The code ran but printed nothing. {FORMAT_REMINDER} "
            "Continue the procedure from where you left off.",
        )

    @staticmethod
    def _msg(role: Role, content: str) -> TextMessage:
        return TextMessage(role=role, content=content)
