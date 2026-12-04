from pathlib import Path

from pydantic import ValidationError

from agent_common.errors import ParsingError
from agent_common.models import TaskInputT


def parse_task(file: str | Path, model_cls: type[TaskInputT]) -> TaskInputT:
    task_file = Path(file)

    try:
        content = task_file.read_text(encoding="utf-8")
        return model_cls.model_validate_json(content)

    except OSError as e:
        raise ParsingError(f"Error occurs with file {file}: {e}.") from e
    except ValidationError as e:
        raise ParsingError(f"Invalid task file {file}: {e}.") from e
