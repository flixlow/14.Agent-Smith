import argparse

import questionary

from agent_common.enums.provider import (
    COHERE,
    GOOGLE,
    GROQ,
    MODELS_PER_PROVIDER,
    OLLAMA,
    OPENROUTER,
)


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch Agent...")

    parser.add_argument("--task-file", required=True, help="path to task file")
    parser.add_argument("--output", required=True, help="path to output file")
    parser.add_argument("--model-name")
    parser.add_argument("--provider-url")

    args = parser.parse_args(argv)

    if args.provider_url is not None and args.model_name is None:
        parser.error("--model-name is required with --provider-url.")

    if args.provider_url is None:
        args.provider_url = questionary.select(
            "Choose a provider:",
            choices=[
                questionary.Choice("Google", GOOGLE),
                questionary.Choice("OpenRouter", OPENROUTER),
                questionary.Choice("Groq", GROQ),
                questionary.Choice("Cohere", COHERE),
                questionary.Choice("Ollama", OLLAMA)
            ],
        ).ask()
        if args.provider_url is None:
            parser.error("Provider selection was cancelled.")

    if args.model_name is None:
        models = MODELS_PER_PROVIDER[args.provider_url]
        args.model_name = questionary.select(
            "Choose a model:",
            choices=models,
        ).ask()
        if args.model_name is None:
            parser.error("Model selection was cancelled.")
        if not args.model_name.strip():
            parser.error("Model name cannot be empty.")

    return args
