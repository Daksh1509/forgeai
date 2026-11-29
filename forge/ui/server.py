"""ForgeAI web UI: a zero-dependency (standard library) server over the run artifacts.

    python -m forge ui            # http://127.0.0.1:8765

Read side: lists runs/<name>/ and serves their artifacts as one JSON bundle per run.
Write side: starts the factory in a background thread (with a live log and an optional interactive
interview) and chats with any produced agent. Binds to localhost only.
"""
from __future__ import annotations

import base64
import json
import os
import mimetypes
import re
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
RUNS = ROOT / "runs"
STATIC = Path(__file__).parent / "static"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
ALLOWED_EXT = {".pdf", ".txt", ".md", ".csv"}
MAX_UPLOAD = 25 * 1024 * 1024

def readonly() -> bool:
    """Hosted demo mode (FORGE_READONLY=1): browse the committed runs only; no model calls, no uploads, no keys."""
    return os.environ.get("FORGE_READONLY") == "1"


JOBS: dict[str, dict] = {}
AGENTS: dict[str, object] = {}
LOCK = threading.Lock()


# ------------------------------------------------------------------------------ artifacts
def _json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _yaml(path: Path, default=None):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return default


def _iteration_files(run: Path) -> list[Path]:
    return sorted(run.glob("iteration_*.json"), key=lambda p: p.name)


def final_results(run: Path) -> list[dict]:
    """Per-case results of the agent that was finally kept: the last accepted iteration, else the baseline."""
    best = None
    for f in _iteration_files(run):
        d = _json(f, {})
        if f.name.startswith("iteration_00") or d.get("accepted"):
            best = d
    return (best or {}).get("results", [])


def run_summary(run: Path) -> dict:
    sc = _json(run / "scorecard.json", {})
    meta = _json(run / "run_meta.json", {})
    brief = ""
    try:
        brief = (run / "brief.txt").read_text(encoding="utf-8").strip()
    except OSError:
        pass
    tools = [t["name"] for t in (_yaml(run / "agent.yaml", {}) or {}).get("tools", [])] if (run / "agent.yaml").exists() else []
    g = _json(run / "groundability.json", {})
    pick = lambda k: {x: sc.get(k, {}).get(x) for x in ("n", "passed", "pass_rate", "ci95")} if sc.get(k) else None
    return {"name": run.name, "brief": brief, "tools": tools, "status": g.get("status"),
            "baseline": pick("baseline"), "final": pick("final"), "holdout": pick("holdout"),
            "seconds": meta.get("seconds"), "models": meta.get("models", {}),
            "aborted": (run / "ABORTED.txt").exists() and not (run / "REPORT.md").exists(), "complete": (run / "REPORT.md").exists() and bool(sc),
            "modified": max((p.stat().st_mtime for p in run.iterdir()), default=0)}


def list_runs() -> list[dict]:
    if not RUNS.exists():
        return []
    out = [run_summary(d) for d in sorted(RUNS.iterdir()) if d.is_dir() and NAME_RE.match(d.name)]
    return sorted(out, key=lambda r: -r["modified"])


def run_bundle(name: str) -> dict | None:
    run = RUNS / name
    if not NAME_RE.match(name) or not run.is_dir():
        return None
    results = final_results(run)
    hold = _json(run / "holdout_results.json", {})
    slim = lambda r: {k: r.get(k) for k in ("id", "category", "question", "answer", "refused", "sources",
                                            "expected_facts", "expected_refusal", "expects_tool", "tool_calls",
                                            "failure_category")} | {
        "passed": r["verdict"]["passed"], "problems": r["verdict"].get("problems", []),
        "notes": r["verdict"].get("notes", [])}
    iters = _json(run / "iterations.json", {})
    history = []
    for h in iters.get("history", []):
        n = h.get("iteration", 0)
        f = next(iter(run.glob(f"iteration_{n:02d}*.json")), None)
        d = _json(f, {}) if f else {}
        history.append({"iteration": n, "label": h.get("label"), "accepted": h.get("accepted", True),
                        "score": h.get("score") or h.get("score_after"), "score_before": h.get("score_before"), "decision": d.get("decision"),
                        "fixed": d.get("fixed", []), "regressed": d.get("regressed", []),
                        "changes": [{k: c.get(k) for k in ("type", "category", "target", "why", "section")}
                                    | {"before": str(c.get("before"))[:600], "after": str(c.get("after"))[:600]}
                                    for c in (h.get("changes") or d.get("changes") or [])]})
    return {"summary": run_summary(run), "brief": (run / "brief.txt").read_text(encoding="utf-8").strip()
            if (run / "brief.txt").exists() else "",
            "requirements": _yaml(run / "requirements.yaml", {}), "groundability": _json(run / "groundability.json", {}),
            "tool_decisions": _json(run / "tool_decisions.json", []), "scorecard": _json(run / "scorecard.json", {}),
            "iterations": {"stop_reason": iters.get("stop_reason"), "history": history},
            "meta": _json(run / "run_meta.json", {}), "cases": [slim(r) for r in results],
            "holdout_cases": [slim(r) for r in hold.get("results", [])],
            "documents": sorted(p.name for p in (run / "documents").glob("*")) if (run / "documents").exists() else [],
            "aborted": (run / "ABORTED.txt").read_text(encoding="utf-8") if (run / "ABORTED.txt").exists() and not (run / "REPORT.md").exists() else "",
            "has_agent": (run / "agent.yaml").exists()}


# ------------------------------------------------------------------------------ chat
def get_agent(name: str):
    with LOCK:
        if name in AGENTS:
            return AGENTS[name]
        run = RUNS / name
        if not NAME_RE.match(name) or not (run / "agent.yaml").exists():
            return None
        from ..chat import build_agent
        AGENTS[name] = build_agent(str(run / "agent.yaml"), str(run / "documents"))
        return AGENTS[name]


def chat(name: str, question: str, history: list) -> dict:
    agent = get_agent(name)
    if agent is None:
        return {"error": "no such agent"}
    hist = [(h[0], h[1]) for h in history if isinstance(h, list) and len(h) == 2][-3:]
    t0 = time.time()
    r = agent.ask(question, hist)
    return {"answer": r.answer, "refused": r.refused, "sources": r.sources, "retrieved": r.retrieved,
            "tool_calls": [{"tool": c["tool"], "args": c["args"], "result": json.dumps(c["result"], default=str)[:700]}
                           for c in r.tool_calls],
            "contract_ok": r.contract_ok, "error": r.error, "seconds": round(time.time() - t0, 1)}


# ------------------------------------------------------------------------------ jobs
def start_job(body: dict) -> dict:
    name = str(body.get("name", "")).strip()
    brief = str(body.get("brief", "")).strip()
    if not NAME_RE.match(name):
        return {"error": "Name: letters, digits, - and _ only (max 40)."}
    if len(brief) < 20:
        return {"error": "Write the brief as a sentence or two."}
    run = RUNS / name
    if (run / "REPORT.md").exists() and not body.get("overwrite"):
        return {"error": f"An edition called '{name}' already exists. Pick another name."}
    uploads, total = [], 0
    for f in body.get("files") or []:               # validate everything in memory first: a refusal must leave no folder behind
        fn = Path(str(f.get("name", ""))).name
        if Path(fn).suffix.lower() not in ALLOWED_EXT:
            return {"error": f"'{fn}': only PDF, TXT, MD and CSV are accepted."}
        try:
            data = base64.b64decode(f.get("b64", ""), validate=True)
        except ValueError:
            return {"error": f"'{fn}' could not be read."}
        total += len(data)
        if total > MAX_UPLOAD:
            return {"error": "Documents are over 25 MB in total."}
        uploads.append((fn, data))
    if not uploads:
        return {"error": "Add at least one document."}
    docs = run / "documents"
    docs.mkdir(parents=True, exist_ok=True)
    for old in docs.glob("*"):
        if old.is_file():
            old.unlink()
    for fn, data in uploads:
        (docs / fn).write_bytes(data)
    job = {"id": uuid.uuid4().hex[:10], "name": name, "log": [], "status": "running", "question": None,
           "answer": None, "event": threading.Event(), "started": time.time(), "error": ""}
    JOBS[job["id"]] = job
    interactive = bool(body.get("interview"))
    n_cases = max(8, min(int(body.get("cases") or 24), 40))
    holdout = max(0, min(int(body.get("holdout") if body.get("holdout") is not None else 12), 20))

    def say(msg):
        job["log"].append({"t": round(time.time() - job["started"], 1), "msg": str(msg)})

    def ask(q):
        say(f"? {q}")
        job["question"], job["answer"] = q, None
        job["event"].clear()
        job["event"].wait()
        a = job["answer"] or ""
        job["question"] = None
        say(f"> {a}")
        return a

    def work():
        try:
            from ..pipeline import run_factory
            out = run_factory(brief, str(docs), str(run), ask_fn=ask if interactive else None, n_cases=n_cases,
                              holdout=holdout, progress=say, force=bool(body.get("force")))
            job["status"] = "done" if out.get("status") == "ok" else out.get("status", "done")
        except Exception as e:  # noqa: BLE001 - surfaced to the UI
            job["status"], job["error"] = "error", f"{type(e).__name__}: {e}"
            say(f"ABORTED: {e}")
        finally:
            AGENTS.pop(name, None)
    threading.Thread(target=work, daemon=True).start()
    return {"job": job["id"]}


def job_view(jid: str) -> dict | None:
    j = JOBS.get(jid)
    if not j:
        return None
    return {"id": j["id"], "name": j["name"], "status": j["status"], "log": j["log"], "question": j["question"],
            "error": j["error"], "elapsed": round(time.time() - j["started"], 1)}


def answer_job(jid: str, answer: str) -> dict:
    j = JOBS.get(jid)
    if not j or j["question"] is None:
        return {"error": "no question is waiting"}
    j["answer"] = answer.strip() or "No preference."
    j["event"].set()
    return {"ok": True}


# ------------------------------------------------------------------------------ http
class Handler(BaseHTTPRequestHandler):
    server_version = "ForgeAIUI"

    def log_message(self, *a):  # keep the console clean
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/api/config":
            return self._json({"readonly": readonly()})
        if path == "/api/runs":
            return self._json(list_runs())
        m = re.fullmatch(r"/api/runs/([^/]+)", path)
        if m:
            b = run_bundle(m.group(1))
            return self._json(b) if b else self._json({"error": "not found"}, 404)
        m = re.fullmatch(r"/api/jobs/([a-f0-9]+)", path)
        if m:
            v = job_view(m.group(1))
            return self._json(v) if v else self._json({"error": "not found"}, 404)
        if path in ("/", ""):
            path = "/index.html"
        f = (STATIC / path.lstrip("/")).resolve()
        if STATIC.resolve() not in f.parents or not f.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, f.read_bytes(), (mimetypes.guess_type(str(f))[0] or "application/octet-stream")
                   + ("; charset=utf-8" if f.suffix in (".html", ".css", ".js") else ""))

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD * 2:
            return self._json({"error": "too large"}, 413)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json({"error": "bad json"}, 400)
        path = urlparse(self.path).path
        if readonly() and (path in ("/api/chat", "/api/start") or path.endswith("/answer")):
            return self._json({"error": "This hosted copy is read-only: it has no model and no keys. "
                                        "Run ForgeAI locally to build and chat."}, 403)
        if path == "/api/chat":
            return self._json(chat(str(body.get("run", "")), str(body.get("question", ""))[:2000],
                                   body.get("history") or []))
        if path == "/api/start":
            r = start_job(body)
            return self._json(r, 400 if "error" in r else 200)
        m = re.fullmatch(r"/api/jobs/([a-f0-9]+)/answer", path)
        if m:
            return self._json(answer_job(m.group(1), str(body.get("answer", ""))))
        self._json({"error": "not found"}, 404)


def serve(port: int = 8765, open_browser: bool = True, host: str | None = None):
    host = host or os.environ.get("FORGE_HOST", "127.0.0.1")
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"
    print(f"ForgeAI UI on {url}  (Ctrl+C to stop)" + ("  [read-only]" if readonly() else ""))
    if open_browser:
        import webbrowser
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("bye")
