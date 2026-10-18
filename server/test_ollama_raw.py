
import requests

from app.core.config import load_config


def main() -> None:
    config = load_config()
    llm = config["llm"]
    generation = config["generation"]

    payload = {
        "model": llm["model"],
        "prompt": (
            "Design a modular architecture for a Roblox simulator game. "
            "Give five modules and briefly explain each."
        ),
        "system": (
            "You are RobloxAI, a helpful Roblox game development assistant. "
            "Always provide a useful response."
        ),
        "stream": False,
        "options": {
            key: generation[key]
            for key in (
                "num_ctx",
                "num_predict",
                "temperature",
                "top_p",
                "seed",
                "num_thread",
            )
            if key in generation
        },
    }

    response = requests.post(
        f"{llm['base_url'].rstrip('/')}/api/generate",
        json=payload,
        timeout=llm["timeout_seconds"],
    )

    print("HTTP status:", response.status_code)
    response.raise_for_status()

    data = response.json()

    print("\nRaw response fields:")
    for key, value in data.items():
        if key == "response":
            print(f"{key}: {value!r}")
        else:
            print(f"{key}: {value}")

    print("\nGenerated text length:", len(data.get("response", "")))


if __name__ == "__main__":
    main()