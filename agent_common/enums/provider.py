from typing import Final

OPENAI: Final = "https://api.openai.com/v1"
ANTHROPIC: Final = "https://api.anthropic.com/v1"
GOOGLE: Final = "https://generativelanguage.googleapis.com/v1beta/openai"
OPENROUTER: Final = "https://openrouter.ai/api/v1"
GROQ: Final = "https://api.groq.com/openai/v1"
MISTRAL: Final = "https://api.mistral.ai/v1"
DEEPSEEK: Final = "https://api.deepseek.com"
TOGETHER: Final = "https://api.together.xyz/v1"
CEREBRAS: Final = "https://api.cerebras.ai/v1"
FIREWORKS: Final = "https://api.fireworks.ai/inference/v1"
COHERE: Final = "https://api.cohere.ai/compatibility/v1"
OLLAMA: Final = "http://127.0.0.1:35893/v1"

KEY_FORMAT: Final = {
    OPENAI: "OPENAI_API_KEY",
    ANTHROPIC: "ANTHROPIC_API_KEY",
    GOOGLE: "GOOGLE_API_KEY",
    OPENROUTER: "OPENROUTER_API_KEY",
    GROQ: "GROQ_API_KEY",
    MISTRAL: "MISTRAL_API_KEY",
    DEEPSEEK: "DEEPSEEK_API_KEY",
    TOGETHER: "TOGETHER_API_KEY",
    CEREBRAS: "CEREBRAS_API_KEY",
    FIREWORKS: "FIREWORKS_API_KEY",
    COHERE: "COHERE_API_KEY",
    OLLAMA: "OLLAMA_API_KEY"
}

MODELS_PER_PROVIDER: Final = {
    GOOGLE: [
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemma-4-31b-it",
        "gemma-4-26b-a4b-it",
    ],
    OPENROUTER: [
        "baidu/ernie-5.5-flash-preview:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "nvidia/nemotron-3.5-lightning:free",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        "particle-ai/particle-1:free",
        "recursive/flint-v1.0:free",
        "liquid/lfm-3-1.7b:free",
    ],
    GROQ: [
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "qwen/qwen3.8-27b",
    ],
    COHERE: [
        "command-r7b-12-2024"
    ],
    OLLAMA: [
            "gemma4:e4b",
            "mimo-v2.6:9b",
            "ornith:9b",
            "qwen2.5-coder:7b"
        ]
}
