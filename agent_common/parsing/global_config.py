import logging
from pathlib import Path

from pydantic import ValidationError

from agent_common.errors import ParsingError
from agent_common.models import AgentConfig


logger = logging.getLogger(__name__)


def load_global_config(file: str, model_cls: type[AgentConfig]) -> AgentConfig:
    config_file = Path(file)

    try:
        if not config_file.exists():
            default_config = model_cls()
            config_file.write_text(
                default_config.model_dump_json(indent=4),
                encoding="utf-8",
            )
            logger.info(f"Created configuration file {config_file}")
            return default_config

        content = config_file.read_text(encoding="utf-8")
        return model_cls.model_validate_json(content)

    except OSError as e:
        raise ParsingError(f"Cannot read config file {file}: {e}") from e
    except ValidationError as e:
        errors = ", ".join(
            f"{err['loc']}: {err['msg']}" for err in e.errors()
        )
        logger.error(f"Invalid config file {file}: {errors}")
        return model_cls()
