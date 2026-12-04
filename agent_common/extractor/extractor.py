import ast
import logging
from re import DOTALL, Pattern, compile
from textwrap import dedent

logger = logging.getLogger(__name__)


class Extractor:
    def __init__(self) -> None:
        self.pattern: Pattern[str] = compile(r"```python\n(.*?)```", DOTALL)

    @staticmethod
    def clean_code(code: str) -> str:
        try:
            return ast.unparse(ast.parse(code))
        except SyntaxError:
            return code.strip()

    def extract_code(self, answer: str) -> str:
        if not answer:
            return ""
        matches = self.pattern.findall(answer)
        return dedent(matches[-1]).strip() if matches else ""
