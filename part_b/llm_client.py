"""Shared LLM client supporting Gemini, Groq, and OpenAI via environment variables."""

import os
import re
import time
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def get_provider() -> str:
    return os.getenv("LLM_PROVIDER", "gemini").strip().lower()


DEPRECATED_GEMINI_MODELS = {
    "gemini-2.5-flash": "gemini-3.5-flash",
    "gemini-2.5-flash-lite": "gemini-3.5-flash-lite",
}


def get_default_models(provider: str) -> tuple[str, str]:
    defaults = {
        "gemini": ("gemini-3.5-flash", "gemini-3.5-flash-lite"),
        "groq": ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"),
        "openai": ("gpt-4o", "gpt-4o-mini"),
    }
    default_large, default_small = defaults.get(provider, defaults["gemini"])
    large_model = os.getenv("LARGE_MODEL", "").strip() or default_large
    small_model = os.getenv("SMALL_MODEL", "").strip() or default_small
    if provider == "gemini":
        large_model = DEPRECATED_GEMINI_MODELS.get(large_model, large_model)
        small_model = DEPRECATED_GEMINI_MODELS.get(small_model, small_model)
    return large_model, small_model


class DailyQuotaExhaustedError(RuntimeError):
    """Raised when a model's daily Free Tier request quota is exhausted."""


def call_provider_llm(system: str, user: str, model: str | None = None) -> tuple[str, int, int]:
    """Call configured LLM provider and return (answer_text, input_tokens, output_tokens)."""
    provider = get_provider()
    large_model, _ = get_default_models(provider)
    chosen_model = model or large_model

    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in .env")
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = None
        for attempt in range(4):
            try:
                response = client.models.generate_content(
                    model=chosen_model,
                    contents=user,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        temperature=0.2,
                    ),
                )
                break
            except Exception as exc:
                msg = str(exc)
                if "GenerateRequestsPerDay" in msg:
                    raise DailyQuotaExhaustedError(msg) from exc
                if ("429" in msg or "RESOURCE_EXHAUSTED" in msg or "503" in msg or "UNAVAILABLE" in msg) and attempt < 3:
                    match = re.search(r"retry in (\d+(?:\.\d+)?)s", msg, re.IGNORECASE)
                    wait_s = float(match.group(1)) + 2.0 if match else (5.0 if "503" in msg else 20.0)
                    print(f"[retry] Waiting {wait_s:.1f}s before retrying {chosen_model}...")
                    time.sleep(wait_s)
                    continue
                raise

        usage = response.usage_metadata
        input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        total_tokens = int(getattr(usage, "total_token_count", 0) or 0)
        candidates_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        output_tokens = max(candidates_tokens, total_tokens - input_tokens) if total_tokens else candidates_tokens
        return (response.text or "").strip(), input_tokens, output_tokens

    if provider in ("groq", "openai"):
        from openai import OpenAI

        if provider == "groq":
            api_key = os.getenv("GROQ_API_KEY", "").strip()
            if not api_key:
                raise RuntimeError("GROQ_API_KEY is not set in .env")
            client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
        else:
            api_key = os.getenv("OPENAI_API_KEY", "").strip()
            if not api_key:
                raise RuntimeError("OPENAI_API_KEY is not set in .env")
            client = OpenAI(api_key=api_key)

        response = client.chat.completions.create(
            model=chosen_model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        answer_text = (response.choices[0].message.content or "").strip()
        usage = response.usage
        input_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        output_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        return answer_text, input_tokens, output_tokens

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}. Use 'gemini', 'groq', or 'openai'.")
