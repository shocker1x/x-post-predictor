"""Calls the configured LLM(s). LLM_PROVIDER can be one name or a fallback list, e.g. "gemini,groq,claude"."""
import os, time
import httpx

PROVIDERS = [p.strip().lower() for p in os.getenv("LLM_PROVIDER", "gemini,groq").split(",") if p.strip()]
RETRYABLE = {429, 500, 502, 503, 504}

# OpenAI-compatible providers: (url, key env var, model env var, default model)
OPENAI_COMPAT = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-flash-latest"),
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "GROQ_API_KEY", "GROQ_MODEL", "openai/gpt-oss-120b"),
}


def _openai_compat(name: str, prompt: str, max_tokens: int) -> str:
    url, key_env, model_env, default_model = OPENAI_COMPAT[name]
    key = os.getenv(key_env)
    if not key:
        raise RuntimeError(f"{key_env} is not set")
    model = os.getenv(model_env, default_model)
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
        "max_tokens": max_tokens * 3,  # room for models that think before answering
    }
    for attempt in range(3):  # retry briefly on overload / rate limits
        r = httpx.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=90)
        if r.status_code in RETRYABLE and attempt < 2:
            time.sleep(1.5 * 2 ** attempt)
            continue
        break
    if r.status_code == 404:
        raise RuntimeError(f"{name} model '{model}' not found. Set {model_env} in .env. {r.text[:200]}")
    if r.status_code >= 400:
        raise RuntimeError(f"{name} error {r.status_code}: {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"] or ""


def _claude(prompt: str, max_tokens: int) -> str:
    from anthropic import Anthropic
    msg = Anthropic().messages.create(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"),
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if b.type == "text")


def complete(prompt: str, max_tokens: int = 2500) -> str:
    errors = []
    for name in PROVIDERS:
        try:
            if name == "claude":
                return _claude(prompt, max_tokens)
            if name in OPENAI_COMPAT:
                return _openai_compat(name, prompt, max_tokens)
            raise RuntimeError(f"unknown provider '{name}'")
        except Exception as e:
            errors.append(f"{name}: {e}")
            print(f"[llm] {name} failed, trying next: {e}")
    raise RuntimeError(" | ".join(errors))
