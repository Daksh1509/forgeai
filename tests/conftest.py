import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from agent007.llm import LLMError


class MockLLM:
    """Scripted stand-in for LLM. `script` is a list of dicts (or callables(messages)->dict)."""
    model = "mock"

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def chat_json(self, messages, required=None, validator=None, retries=0, **kw):
        self.calls.append(messages)
        if not self.script:
            raise LLMError("mock script exhausted")
        item = self.script.pop(0)
        obj = item(messages) if callable(item) else item
        if required and any(k not in obj for k in required):
            raise LLMError("mock: missing required keys")
        if validator:
            err = validator(obj)
            if err:
                raise LLMError("mock: " + err)
        return obj

    def chat(self, messages, **kw):
        import json
        return json.dumps(self.chat_json(messages))


@pytest.fixture
def docs_dir(tmp_path):
    (tmp_path / "leave.txt").write_text(
        "Annual leave\n\nEmployees get 24 days of annual leave per year. Up to 5 unused days carry over.\n\n"
        "Sick leave\n\nA medical certificate is required after 3 consecutive sick days.", encoding="utf-8")
    (tmp_path / "parts.csv").write_text(
        "part_id,name,price,lead_days\nP1,Fuel filter,120.5,5\nP2,Gasket,10,2\nP3,Pump seal,75,9\n",
        encoding="utf-8")
    return tmp_path
