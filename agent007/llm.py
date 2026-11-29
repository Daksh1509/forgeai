"""One thin LLM client for the whole factory.

Why it exists: every stage runs on a small, imperfect model. This wrapper adds the
things that make that survivable - retry/backoff on rate limits, JSON extraction and
repair with feedback-retries, a disk cache (so re-runs are cheap and deterministic),
and a usage meter (for budgets and the report)."""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Callable

import requests

from .config import ROOT, RoleConfig, cache_enabled, get_role_config


class LLMError(RuntimeError):
    pass


@dataclass
class Meter:
    calls: int = 0
    cache_hits: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0
    by_role: dict = field(default_factory=dict)
    quota_error: str = ""                       # set when a daily quota stopped a call and no fallback was possible
    fallbacks: list = field(default_factory=list)  # model switches made after a quota error

    def add(self, role, pt, ct, secs):
        self.calls += 1
        self.prompt_tokens += pt
        self.completion_tokens += ct
        self.seconds += secs
        r = self.by_role.setdefault(role, {"calls": 0, "tokens": 0, "seconds": 0.0})
        r["calls"] += 1
        r["tokens"] += pt + ct
        r["seconds"] = round(r.get("seconds", 0.0) + secs, 1)

    @property
    def total_tokens(self):
        return self.prompt_tokens + self.completion_tokens

    def snapshot(self):
        return {"calls": self.calls, "cache_hits": self.cache_hits,
                "prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "total_tokens": self.total_tokens, "seconds": round(self.seconds, 1),
                "by_role": self.by_role}


METER = Meter()


# ----------------------------------------------------------------- JSON helpers
def extract_json(text: str):
    """Pull the first JSON object/array out of messy model output. Raises ValueError."""
    if text is None:
        raise ValueError("empty response")
    t = text.strip()
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()   # reasoning models
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, flags=re.S)
    if fence:
        t = fence.group(1).strip()
    candidates = [t]
    start = min([i for i in (t.find("{"), t.find("[")) if i != -1], default=-1)
    if start != -1:
        candidates.append(_balanced(t, start))
    for c in candidates:
        if not c:
            continue
        for variant in (c, re.sub(r",\s*([}\]])", r"\1", c)):
            try:
                return json.loads(variant)
            except Exception:
                continue
    raise ValueError("no valid JSON found in response")


def _balanced(t: str, start: int) -> str:
    open_c = t[start]
    close_c = "}" if open_c == "{" else "]"
    depth, in_str, esc = 0, False, False
    for i in range(start, len(t)):
        ch = t[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == open_c:
            depth += 1
        elif ch == close_c:
            depth -= 1
            if depth == 0:
                return t[start:i + 1]
    return t[start:]


# ----------------------------------------------------------------------- client
class QuotaError(LLMError):
    """A provider's daily/rolling token quota is exhausted. Retrying the same model will not help."""


class LLM:
    def __init__(self, role: str = "factory", cfg: RoleConfig | None = None):
        self.cfg = cfg or get_role_config(role)
        self.role = role
        self._json_mode_ok = True
        self._extras_ok = True

    @property
    def model(self):
        return self.cfg.model

    def _extras(self) -> dict:
        """Provider-specific knobs: keep reasoning models from burning the token budget on hidden thinking."""
        if self.cfg.backend != "groq" or not self._extras_ok:
            return {}
        m = self.cfg.model
        if "gpt-oss" in m:
            return {"reasoning_effort": "low"}
        if "qwen3" in m:
            return {"reasoning_effort": "none"}
        return {}

    def _fail_over(self) -> bool:
        """Switch to the next fallback model for this role after a quota error. Candidates, in order:
        AGENT007_MODEL_<ROLE>_FALLBACK (comma-separated), the model of the other Groq role (a separate rate-limit
        bucket), then openai/gpt-oss-120b. Each model is tried at most once per client."""
        if self.cfg.backend != "groq":
            return False
        import os
        tried = self.__dict__.setdefault("_tried", {self.cfg.model})
        cands = [m.strip() for m in os.getenv(f"AGENT007_MODEL_{self.role.upper()}_FALLBACK", "").split(",") if m.strip()]
        if self.role in ("factory", "judge"):
            cands.append(get_role_config("judge" if self.role == "factory" else "factory").model)
        cands.append("openai/gpt-oss-120b")
        for fb in cands:
            if fb not in tried:
                tried.add(fb)
                self.cfg.model = fb
                return True
        return False

    def _key(self, messages, temperature, max_tokens, json_mode):
        blob = json.dumps([self.cfg.backend, self.cfg.model, messages, temperature,
                           max_tokens, json_mode], sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]

    def _post(self, payload):
        url = self.cfg.base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {self.cfg.api_key}", "Content-Type": "application/json"}
        last = ""
        for attempt in range(7):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=180)
            except requests.RequestException as e:
                last = str(e)
                time.sleep(min(2 ** attempt, 20))
                continue
            if resp.status_code == 200:
                return resp.json()
            last = f"HTTP {resp.status_code}: {resp.text[:300]}"
            if resp.status_code == 400:
                if "reasoning_effort" in payload and "reasoning" in resp.text.lower():
                    payload = {k: v for k, v in payload.items() if k != "reasoning_effort"}
                    self._extras_ok = False
                    continue
                if "response_format" in payload:
                    payload = {k: v for k, v in payload.items() if k != "response_format"}
                    self._json_mode_ok = False
                    continue
            if resp.status_code in (429, 500, 502, 503, 504):
                wait = resp.headers.get("retry-after")
                try:
                    wait = float(wait)
                except (TypeError, ValueError):
                    m = re.search(r"try again in ([\d.]+)s", resp.text)
                    wait = float(m.group(1)) + 0.5 if m else min(2 ** attempt, 30)
                if wait > 120:       # daily quota, not a blip: fail over to another model, else fail loudly
                    old = self.cfg.model
                    if self._fail_over():
                        payload = {k: v for k, v in payload.items() if k not in ("reasoning_effort",)}
                        payload["model"] = self.cfg.model
                        payload.update(self._extras())
                        METER.fallbacks.append(f"{self.role}: {old} -> {self.cfg.model} (quota)")
                        continue
                    msg = (f"RATE LIMIT on {old}: retry in {wait / 60:.0f} min (daily token quota). "
                           f"Wait, or set AGENT007_MODEL_{self.role.upper()} / AGENT007_MODEL_{self.role.upper()}_FALLBACK "
                           f"to a model with quota left.")
                    METER.quota_error = msg
                    raise QuotaError(msg)
                time.sleep(min(wait, 120))
                continue
            break
        raise LLMError(f"LLM call failed ({self.cfg.backend}/{self.cfg.model}): {last}")

    def chat(self, messages: list[dict], temperature: float | None = None,
             max_tokens: int | None = None, json_mode: bool = False,
             use_cache: bool | None = None) -> str:
        temperature = self.cfg.temperature if temperature is None else temperature
        max_tokens = max_tokens or self.cfg.max_tokens
        use_cache = cache_enabled() if use_cache is None else use_cache
        key = self._key(messages, temperature, max_tokens, json_mode)
        cache_file = ROOT / ".cache" / "llm" / f"{key}.json"
        if use_cache and cache_file.exists():
            METER.cache_hits += 1
            return json.loads(cache_file.read_text(encoding="utf-8"))["text"]
        payload = {"model": self.cfg.model, "messages": messages,
                   "temperature": temperature, "max_tokens": max_tokens}
        payload.update(self._extras())
        if json_mode and self._json_mode_ok:
            payload["response_format"] = {"type": "json_object"}
        t0 = time.time()
        data = self._post(payload)
        secs = time.time() - t0
        text = (data["choices"][0]["message"].get("content") or "").strip()
        u = data.get("usage") or {}
        METER.add(self.role, u.get("prompt_tokens", 0), u.get("completion_tokens", 0), secs)
        if use_cache and text:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps({"text": text}), encoding="utf-8")
        return text

    def chat_json(self, messages: list[dict], required: list[str] | None = None,
                  validator: Callable[[dict], str | None] | None = None,
                  retries: int = 3, **kw):
        """Ask for JSON; on bad output, show the model its own error and retry."""
        msgs = list(messages)
        last_err = ""
        for _ in range(retries + 1):
            text = self.chat(msgs, json_mode=True, **kw)
            try:
                obj = extract_json(text)
                if required:
                    if not isinstance(obj, dict):
                        raise ValueError("top-level JSON must be an object")
                    missing = [k for k in required if k not in obj]
                    if missing:
                        raise ValueError(f"missing keys: {missing}")
                if validator:
                    err = validator(obj)
                    if err:
                        raise ValueError(err)
                return obj
            except ValueError as e:
                last_err = str(e)
                msgs = msgs + [
                    {"role": "assistant", "content": text[:1500]},
                    {"role": "user", "content": f"That reply was invalid: {last_err}. "
                     "Reply again with ONLY one valid JSON object, no prose, no code fences."}]
        raise LLMError(f"could not get valid JSON after {retries + 1} tries: {last_err}")


def list_models() -> list[str]:
    cfg = get_role_config("factory")
    r = requests.get(cfg.base_url.rstrip("/") + "/models",
                     headers={"Authorization": f"Bearer {cfg.api_key}"}, timeout=30)
    r.raise_for_status()
    return sorted(m["id"] for m in r.json().get("data", []))
