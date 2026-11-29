"""Backend / model configuration. Both Groq and Ollama speak the OpenAI chat API,
so switching backend is a single env var (AGENT007_BACKEND)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BACKENDS = {
    "groq": {"base_url": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY",
             "default_model": "openai/gpt-oss-20b",
             "role_models": {"judge": "qwen/qwen3.8-27b"},     # different family than agent/factory
             "max_tokens": 1600},
    "ollama": {"base_url": "http://localhost:11434/v1", "key_env": None,
               "default_model": "qwen2.5:3b", "role_models": {}, "max_tokens": 700},
}

# agent   = the generated agent being tested
# factory = intake / generator / eval generation / critic
# judge   = grading (ideally a different model than `agent`)
ROLES = ("agent", "factory", "judge")


def load_env(path: Path | None = None) -> None:
    """Tiny .env loader (no extra dependency). Existing env vars win."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.split("  #")[0].strip().strip('"').strip("'")
        os.environ.setdefault(k.strip(), v)


@dataclass
class RoleConfig:
    role: str
    backend: str
    base_url: str
    api_key: str
    model: str
    temperature: float = 0.0
    max_tokens: int = 1200


def get_role_config(role: str) -> RoleConfig:
    load_env()
    backend = (os.getenv(f"AGENT007_BACKEND_{role.upper()}") or os.getenv("AGENT007_BACKEND", "groq")).lower()
    if backend not in BACKENDS:
        raise ValueError(f"Unknown backend '{backend}' for role {role} (use groq or ollama)")
    b = BACKENDS[backend]
    model = os.getenv(f"AGENT007_MODEL_{role.upper()}") or b["role_models"].get(role) or b["default_model"]
    key = os.getenv(b["key_env"], "") if b["key_env"] else "ollama"
    if b["key_env"] and not key:
        raise RuntimeError(f"{b['key_env']} is not set. Put it in .env (see .env.example).")
    return RoleConfig(role=role, backend=backend, base_url=b["base_url"], api_key=key, model=model,
                      max_tokens=b["max_tokens"])


def cache_enabled() -> bool:
    load_env()
    return os.getenv("AGENT007_CACHE", "1") != "0"
