from pydantic import BaseModel, ConfigDict, Field
from abc import ABC


class AgentConfig(BaseModel, ABC):
    model_config = ConfigDict(extra="forbid")

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_iterations: int = 3
    max_tokens: int = 1000
    max_input_tokens: int = 6000
    max_output_tokens: int = 1500
    timeout: int = 120


class MBPPConfig(AgentConfig):
    max_iterations: int = Field(default=10, ge=1, le=10)
    max_tokens: int = Field(default=1000, ge=42, le=1500)
    max_output_tokens: int = Field(default=1500, ge=42, le=1500)
    max_input_tokens: int = Field(default=6000, ge=600, le=6000)
    timeout: int = Field(default=120, ge=1, le=120)


class SWEBenchConfig(AgentConfig):
    max_iterations: int = Field(default=30, ge=1, le=30)
    max_tokens: int = Field(default=5000, ge=42, le=10000)
    max_output_tokens: int = Field(default=10000, ge=42, le=10000)
    max_input_tokens: int = Field(default=300000, ge=10000, le=300000)
    timeout: int = Field(default=900, ge=1, le=900)
