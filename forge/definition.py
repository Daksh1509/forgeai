"""The declarative agent definition: a YAML file that fully describes an agent.

prompt_sections is the source of truth for the system prompt. The optimizer patches ONE
section (or one retrieval knob) per fix - that is what makes fixes targeted, not regenerations."""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

from .tools import REGISTRY

SECTION_ORDER = ["role", "scope", "tone", "grounding", "refusal"]
SECTION_TITLES = {"role": "Role", "scope": "Scope", "tone": "Tone", "grounding": "Grounding rules",
                  "refusal": "Refusal rules"}

DEFAULT_RUNTIME = {"verify_citations": False}
DEFAULT_RETRIEVAL = {"chunk_size": 150, "overlap": 25, "top_k": 4, "min_score": 0.0, "query_rewrite": False}
REQUIRED_KEYS = ["name", "prompt_sections", "retrieval", "tools", "output_contract"]


class _Dumper(yaml.SafeDumper):
    pass


def _str_presenter(dumper, data):
    if "\n" in data:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")
    return dumper.represent_scalar("tag:yaml.org,2002:str", data)


_Dumper.add_representer(str, _str_presenter)


def dump_yaml(obj) -> str:
    return yaml.dump(obj, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100)


def save(defn: dict, path: str | Path) -> None:
    defn = copy.deepcopy(defn)
    defn["system_prompt"] = render_system_prompt(defn)     # human-readable rendered copy
    Path(path).write_text(dump_yaml(defn), encoding="utf-8")


def load(path: str | Path) -> dict:
    defn = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    validate(defn)
    defn.pop("system_prompt", None)                        # always re-rendered from sections
    return defn


def validate(defn: dict) -> None:
    missing = [k for k in REQUIRED_KEYS if k not in defn]
    if missing:
        raise ValueError(f"agent definition missing keys: {missing}")
    for t in defn["tools"]:
        n = t["name"] if isinstance(t, dict) else t
        if n not in REGISTRY:
            raise ValueError(f"unknown tool '{n}'")
    for s in SECTION_ORDER:
        if not str(defn["prompt_sections"].get(s, "")).strip():
            raise ValueError(f"prompt section '{s}' is empty")


def tool_names(defn: dict) -> list[str]:
    return [t["name"] if isinstance(t, dict) else t for t in defn.get("tools", [])]


def render_system_prompt(defn: dict) -> str:
    sec = defn["prompt_sections"]
    parts = []
    for s in SECTION_ORDER:
        body = str(sec.get(s, "")).strip()
        parts.append(body if s == "role" else f"## {SECTION_TITLES[s]}\n{body}")
    extra = [k for k in sec if k not in SECTION_ORDER]
    for k in extra:                                       # optimizer may add named sections
        parts.append(f"## {k.replace('_', ' ').title()}\n{str(sec[k]).strip()}")
    names = tool_names(defn)
    if names:
        parts.append("## Tools\nYou may call a tool when the CONTEXT is not enough, for exact lookups or "
                     "arithmetic. Available tools:\n" + "\n".join("- " + REGISTRY[n].spec() + (f"\n  RULE: {REGISTRY[n].rule}" if REGISTRY[n].rule else "")
                                           for n in names)
                     + "\nNever invent tool results; use only what a TOOL RESULT message returns.")
    parts.append(_format_section(defn, bool(names)))
    return "\n\n".join(parts)


def _format_section(defn: dict, has_tools: bool) -> str:
    refusal = defn["output_contract"].get("refusal_message", "I can't help with that.")
    s = ("## Response format\nReply with ONE JSON object and nothing else.\n"
         'Final answer: {"action": "answer", "answer": "<text>", "sources": ["<document file names you used>"], '
         '"refused": false}\n'
         f'If you must refuse (out of scope, or the documents do not contain the answer): {{"action": "answer", "answer": "{refusal}", '
         '"sources": [], "refused": true}\n')
    if has_tools:
        s += 'To call a tool: {"action": "tool", "tool": "<name>", "args": {...}}\n'
    s += ('For every answer that is not a refusal, "sources" MUST contain at least one document file name, copied '
          'exactly from the "(source: ...)" labels in the CONTEXT - never leave it empty. Cite only documents you '
          "actually used. Keep answers concise. Do not add any text outside the JSON object.")
    return s


def new_definition(name: str, description: str, sections: dict, tools: list[dict],
                   retrieval: dict | None = None, refusal_message: str | None = None,
                   documents: list[str] | None = None) -> dict:
    return {
        "name": name,
        "description": description,
        "documents": documents or [],
        "prompt_sections": sections,
        "retrieval": {**DEFAULT_RETRIEVAL, **(retrieval or {})},
        "tools": tools,
        "runtime": dict(DEFAULT_RUNTIME),
        "output_contract": {
            "fields": {"answer": "string", "sources": "list of document file names", "refused": "boolean"},
            "refusal_message": refusal_message or "I can only help with questions covered by the provided documents.",
        },
        "llm": {"temperature": 0.0},
    }
