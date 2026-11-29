"""Generic agent runtime: loads ANY definition and answers questions.

Protocol: the model replies with one JSON object per step, either
  {"action":"tool","tool":...,"args":{...}}   -> we run the tool and feed the result back
  {"action":"answer","answer":...,"sources":[...],"refused":bool}
A plain JSON protocol (instead of provider-native function calling) works the same on Groq and Ollama
and gives us a trace we can judge."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .definition import render_system_prompt, tool_names
from .docs import Document, chunk_documents
from .llm import LLM, LLMError
from .retrieval import Retriever
from .textmatch import numbers_in, words_in
from .tools import ToolContext, run_tool

MAX_STEPS = 4
REWRITE_PROMPT = ("Rewrite the user's question as a short keyword query (6-12 words) for searching policy and "
                  "catalogue documents. Add likely synonyms. Reply with JSON: {\"query\": \"...\"}")


@dataclass
class AgentResult:
    answer: str
    sources: list[str] = field(default_factory=list)
    refused: bool = False
    retrieved: list[str] = field(default_factory=list)      # chunk ids shown to the model
    tool_calls: list[dict] = field(default_factory=list)
    contract_ok: bool = True
    error: str = ""
    citation_repaired: bool = False
    context: str = ""          # everything the model saw as evidence (passages + tool results)

    def to_dict(self):
        return self.__dict__.copy()


class Agent:
    def __init__(self, definition: dict, docs: list[Document], llm=None):
        self.defn = definition
        self.docs = docs
        self.llm = llm or LLM("agent")
        r = definition["retrieval"]
        self.chunks = chunk_documents(docs, int(r["chunk_size"]), int(r["overlap"]))
        self.retriever = Retriever(self.chunks)
        self.ctx = ToolContext(docs)
        self.tools = tool_names(definition)
        self.system = render_system_prompt(definition)
        self.doc_names = {d.name for d in docs}

    # -- retrieval
    def _retrieve(self, question: str):
        r = self.defn["retrieval"]
        query = question
        if r.get("query_rewrite"):
            try:
                obj = self.llm.chat_json([{"role": "system", "content": REWRITE_PROMPT},
                                          {"role": "user", "content": question}], required=["query"], retries=1)
                query = f"{question} {obj['query']}"
            except LLMError:
                pass
        return self.retriever.search(query, int(r["top_k"]), float(r.get("min_score", 0.0)))

    def ask(self, question: str, history: list[tuple[str, str]] | None = None) -> AgentResult:
        hits = self._retrieve(question)
        ctx_txt = "\n\n".join(f"[{c.id}] (source: {c.doc})\n{c.text}" for c, _ in hits) or \
                  "(no relevant passages were found in the documents)"
        msgs = [{"role": "system", "content": self.system}]
        for q, a in (history or [])[-3:]:
            msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
        msgs.append({"role": "user", "content": f"CONTEXT:\n{ctx_txt}\n\nQUESTION: {question}"})
        res = AgentResult(answer="", retrieved=[c.id for c, _ in hits], context=ctx_txt)
        temp = float(self.defn.get("llm", {}).get("temperature", 0.0))
        nudged, seen = False, set()
        try:
            for step in range(MAX_STEPS):
                last = step == MAX_STEPS - 1
                if last and res.tool_calls:
                    msgs.append({"role": "user", "content": "You now have all the tool results you need. "
                                 "Reply with the final answer JSON now. Do not call another tool."})
                obj = self.llm.chat_json(msgs, required=["action"],
                                         validator=(lambda o: self._validate(o, allow_tool=not last)),
                                         temperature=temp, retries=2)
                if obj["action"] == "tool":
                    key = json.dumps([obj.get("tool"), obj.get("args")], sort_keys=True, default=str)
                    if key in seen:                       # same call again: don't re-run it, push the model to answer
                        msgs += [{"role": "assistant", "content": json.dumps(obj)},
                                 {"role": "user", "content": "You already made exactly this call; its result is above. "
                                  "Reply with the final answer JSON now."}]
                        continue
                    seen.add(key)
                    out = run_tool(obj.get("tool", ""), obj.get("args") or {}, self.ctx, self.tools)
                    res.tool_calls.append({"tool": obj.get("tool"), "args": obj.get("args"), "result": out})
                    res.context += "\nTOOL RESULT: " + json.dumps(out, ensure_ascii=False)
                    msgs += [{"role": "assistant", "content": json.dumps(obj)},
                             {"role": "user", "content": "TOOL RESULT: " + json.dumps(out, ensure_ascii=False)[:3000]
                              + "\nNow reply with the final answer JSON (or another tool call if essential)."}]
                    continue
                if not nudged and not res.tool_calls and "csv_lookup" in self.tools:
                    ref = self._table_reference(question)
                    if ref:                               # question names a table row but the model answered unaided
                        nudged = True
                        msgs += [{"role": "assistant", "content": json.dumps(obj)},
                                 {"role": "user", "content": f"The question refers to the table row '{ref}'. Table values "
                                  "must come from csv_lookup, not from memory or the CONTEXT rows. Call csv_lookup "
                                  "now with the right filter."}]
                        continue
                res.answer = str(obj.get("answer", "")).strip()
                res.refused = bool(obj.get("refused", False))
                srcs = obj.get("sources") or []
                res.sources = self._normalize_sources(srcs)
                if self.defn.get("runtime", {}).get("verify_citations") and not res.refused:
                    fixed = self._verify_citations(res.answer, res.sources, hits)
                    res.citation_repaired = fixed != res.sources
                    res.sources = fixed
                return res
            res.error, res.contract_ok = "tool loop did not produce an answer", False
        except LLMError as e:
            res.error, res.contract_ok = str(e), False
            if "RATE LIMIT" not in str(e):
                self._plain_fallback(res, msgs, question, hits)
        return res

    def _plain_fallback(self, res, msgs, question, hits):
        """The model could not produce the JSON contract. Ask once for a plain-text answer so the content can still
        be judged; the result stays flagged contract_ok=False and cites only what retrieval supports."""
        try:
            txt = self.llm.chat(msgs + [{"role": "user", "content":
                "Reply in plain text (no JSON): answer QUESTION using only CONTEXT and tool results above, "
                "briefly. If the context does not contain the answer, say you could not find it."}])
        except LLMError:
            return
        txt = (txt or "").strip()
        if txt:
            res.answer, res.refused = txt, False
            if hits:
                res.sources = self._verify_citations(txt, [], hits) or [hits[0][0].doc]

    def _normalize_sources(self, srcs) -> list[str]:
        """Map what the model wrote ('01_leave_policy.pdf#1', 'leave_policy', a path) to real document names.
        Names that match no document are dropped - the model may not invent sources."""
        out = []
        for s in srcs if isinstance(srcs, list) else [srcs]:
            if not isinstance(s, str):
                continue
            t = s.strip().lower().split("#")[0].replace("\\", "/").split("/")[-1]
            stem = t.rsplit(".", 1)[0]
            for name in self.doc_names:
                n = name.lower()
                if t == n or (stem and (stem == n.rsplit(".", 1)[0] or (len(stem) > 5 and stem in n))):
                    if name not in out:
                        out.append(name)
        return out

    @staticmethod
    def _tokens(text: str) -> set:
        return set(words_in(text)) | {str(int(n)) if n == int(n) else str(n) for n in numbers_in(text)}

    def _verify_citations(self, answer: str, declared: list[str], hits) -> list[str]:
        """Runtime safeguard (definition: runtime.verify_citations). A small model often cites the wrong file even
        when the answer is right. We check the answer against the retrieved passages and, if the declared document
        supports it clearly worse than another retrieved document, cite the better-supported one instead."""
        a = self._tokens(answer)
        if len(a) < 3 or not hits:
            return declared
        scored = [(len(a & self._tokens(c.text)) / len(a), c.doc) for c, _ in hits]
        best = max(s for s, _ in scored)
        if best < 0.5:
            return declared                                   # nothing convincingly supports it: leave as is
        decl_best = max((s for s, d in scored if d in declared), default=0.0)
        if declared and decl_best >= best - 0.15:
            return declared                                   # the model's own choice is about as good: keep it
        out = []
        for s_, d in sorted(scored, reverse=True):
            if s_ >= best - 0.05 and d not in out:
                out.append(d)
        return out

    def _table_reference(self, question: str) -> str | None:
        """A key value (first column, e.g. a part id) of an attached CSV that the question mentions."""
        q = question.lower()
        for d in self.ctx.csv_docs():
            if not d.columns:
                continue
            col = d.columns[0]
            for r in d.rows:
                v = str(r.get(col, "")).strip()
                if len(v) >= 2 and re.search(r"(?<![\w-])" + re.escape(v.lower()) + r"(?![\w-])", q):
                    return v
        return None

    def _validate(self, obj, allow_tool: bool = True):
        if not isinstance(obj, dict):
            return "reply must be a JSON object"
        if obj.get("action") == "tool":
            if not allow_tool:
                return 'no more tool calls: reply with {"action": "answer", ...}'
            if obj.get("tool") not in self.tools:
                return f"tool must be one of {self.tools}"
            return None
        if obj.get("action") != "answer":
            return 'action must be "answer" or "tool"'
        if "answer" not in obj:
            return 'answer reply needs an "answer" field'
        return None
