"""Prompt loader. All LLM-facing generation prompts live as .md files in agent007/prompts/ (committed
evidence). Placeholders look like {{name}} so JSON braces inside prompts are left alone."""
from __future__ import annotations

from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"


def load(name: str, **vars) -> str:
    text = (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
    for k, v in vars.items():
        text = text.replace("{{" + k + "}}", str(v))
    if "{{" in text:
        left = text[text.index("{{"):text.index("{{") + 30]
        raise KeyError(f"unfilled placeholder in prompt '{name}': {left}")
    return text
