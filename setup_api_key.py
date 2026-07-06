import os
import sys

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")


def _read_existing_env() -> dict:
    values = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    values[k.strip()] = v.strip()
    return values


def _write_env(values: dict) -> None:
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        for k, v in values.items():
            f.write(f"{k}={v}\n")


def test_anthropic_key(api_key: str) -> bool:
    try:
        import anthropic
    except ImportError:
        print("Installing the 'anthropic' package...")
        os.system(f"{sys.executable} -m pip install anthropic --break-system-packages -q")
        import anthropic

    try:
        client = anthropic.Anthropic(api_key=api_key)
        client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=10,
            messages=[{"role": "user", "content": "Say OK"}],
        )
        return True
    except Exception as exc:
        print(f"\n Key test failed: {exc}")
        return False


def test_openai_key(api_key: str) -> bool:
    try:
        from openai import OpenAI
    except ImportError:
        print("Installing the 'openai' package...")
        os.system(f"{sys.executable} -m pip install openai --break-system-packages -q")
        from openai import OpenAI

    try:
        client = OpenAI(api_key=api_key)
        client.chat.completions.create(
            model="gpt-3.5-turbo",
            max_tokens=10,
            messages=[{"role": "user", "content": "Say OK"}],
        )
        return True
    except Exception as exc:
        print(f"\n Key test failed: {exc}")
        return False


def test_nvidia_key(api_key: str, model: str = "nvidia/nemotron-3-ultra-550b-a55b") -> bool:
    try:
        from openai import OpenAI
    except ImportError:
        print("Installing the 'openai' package...")
        os.system(f"{sys.executable} -m pip install openai --break-system-packages -q")
        from openai import OpenAI

    try:
        client = OpenAI(api_key=api_key, base_url="https://integrate.api.nvidia.com/v1")
        client.chat.completions.create(
            model=model,
            max_tokens=10,
            messages=[{"role": "user", "content": "Say OK"}],
        )
        return True
    except Exception as exc:
        print(f"\n Key test failed: {exc}")
        return False


def main():
    print("=" * 60)
    print("EA Outreach Automation -- LLM API key setup")
    print("=" * 60)
    print()
    print("Which LLM do you want to use to write outreach messages?")
    print("  1) Claude (Anthropic)  -- recommended")
    print("  2) GPT-3.5 (OpenAI)")
    print("  3) NVIDIA-hosted model (OpenAI-compatible endpoint)")
    choice = input("Enter 1, 2, or 3: ").strip()

    values = _read_existing_env()

    if choice == "2":
        provider = "openai"
        api_key = input("\nPaste your OpenAI API key (starts with sk-...): ").strip()
        print("\nTesting your key with a tiny real request...")
        ok = test_openai_key(api_key)
        values["LLM_PROVIDER"] = "openai"
        values["OPENAI_API_KEY"] = api_key
        values.setdefault("OPENAI_MODEL", "gpt-3.5-turbo")
    elif choice == "3":
        provider = "nvidia"
        api_key = input("\nPaste your NVIDIA API key (starts with nvapi-...): ").strip()
        model = input(
            "Model to use [nvidia/nemotron-3-ultra-550b-a55b]: "
        ).strip() or "nvidia/nemotron-3-ultra-550b-a55b"
        print("\nTesting your key with a tiny real request...")
        ok = test_nvidia_key(api_key, model=model)
        values["LLM_PROVIDER"] = "nvidia"
        values["NVIDIA_API_KEY"] = api_key
        values["NVIDIA_BASE_URL"] = "https://integrate.api.nvidia.com/v1"
        values["NVIDIA_MODEL"] = model
    else:
        provider = "anthropic"
        api_key = input("\nPaste your Anthropic API key (starts with sk-ant-...): ").strip()
        print("\nTesting your key with a tiny real request...")
        ok = test_anthropic_key(api_key)
        values["LLM_PROVIDER"] = "anthropic"
        values["ANTHROPIC_API_KEY"] = api_key
        values.setdefault("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    values.setdefault("GOOGLE_SHEET_NAME", "EA Job Outreach Pipeline")
    values.setdefault("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")

    _write_env(values)

    print()
    if ok:
        print(f"Your {provider} key works and has been saved to .env.")
        print("You're ready to run: python main.py")
    else:
        print(f"Saved the key to .env, but the test request failed.")
        print("Double check the key is correct and has available quota, then")
        print("re-run this script, or just re-run 'python main.py' once fixed --")
        print("it reads .env fresh on every run.")


if __name__ == "__main__":
    main()
