from app.core.config import load_config


def main() -> None:
    config = load_config()

    print("RobloxAI configuration loaded successfully.")
    print(f"Application: {config['app'].get('name')}")
    print(f"Active profile: {config['llm']['active_profile']}")
    print(f"Provider: {config['llm']['provider']}")
    print(f"Model: {config['llm']['model']}")
    print(f"Base URL: {config['llm']['base_url']}")
    print(f"Context size: {config['generation'].get('num_ctx')}")
    print(f"Max output tokens: {config['generation'].get('num_predict')}")


if __name__ == "__main__":
    main()