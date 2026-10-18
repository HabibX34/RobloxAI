
from app.core.config import load_config
from app.llm.ollama_provider import OllamaProvider


def main() -> None:
    config = load_config()
    llm = config["llm"]

    provider = OllamaProvider(
        base_url=llm["base_url"],
        model=llm["model"],
        timeout_seconds=llm["timeout_seconds"],
        generation=config["generation"],
    )

    try:
        print("Checking Ollama connection...")

        if not provider.health_check():
            raise RuntimeError(
                "Ollama is unreachable. "
                "Make sure Ollama is running."
            )

        print(f"Connected to Ollama: {llm['model']}")
        print("Generating a test response...\n")

        answer = provider.generate(
            prompt=(
                "You are testing RobloxAI. "
                "Reply with one short sentence confirming "
                "you can help develop Roblox games using Luau."
            )
        )

        print("Model response:")
        print(answer)

    finally:
        provider.close()


if __name__ == "__main__":
    main()