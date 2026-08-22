import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

base_url = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
api_key = os.getenv("LLM_API_KEY", "ollama")
model = os.getenv("LLM_MODEL", "openrouter/free")

# For Stage 0 checkpoint testing
if os.getenv("LLM_STUB", "0") == "1" or api_key.startswith("sk-or-v1-mock"):
    print("ready (simulated stub mode via OpenAI client interface)")
else:
    try:
        client = OpenAI(base_url=base_url, api_key=api_key, timeout=10.0)
        res = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with exactly the word: ready"}],
        )
        print(res.choices[0].message.content)
    except Exception as e:
        print(f"Provider connection error: {e}")
