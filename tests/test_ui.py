"""The web UI end to end, offline: start a run from uploaded files, answer the interview, read the finished edition."""
import base64
import time

from test_pipeline_e2e import Fake

from forge import agent as agent_mod, pipeline
from forge.ui import server


def _wait(cond, secs=60):
    t0 = time.time()
    while time.time() - t0 < secs:
        v = cond()
        if v:
            return v
        time.sleep(0.05)
    raise AssertionError("timed out")


def test_commission_run_from_the_ui(docs_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "LLM", lambda role: Fake())
    monkeypatch.setattr(agent_mod, "LLM", lambda role: Fake())
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    files = [{"name": p.name, "b64": base64.b64encode(p.read_bytes()).decode()} for p in docs_dir.iterdir()]
    bad = server.start_job({"name": "../evil", "brief": "x" * 30, "files": files})
    assert "error" in bad                                                    # path traversal in the name is refused
    assert "error" in server.start_job({"name": "ok", "brief": "short", "files": files})
    assert "error" in server.start_job({"name": "ok", "brief": "x" * 30, "files": [{"name": "a.exe", "b64": "AA=="}]})
    r = server.start_job({"name": "hr-test", "brief": "An HR leave assistant for staff", "files": files,
                          "interview": True, "cases": 14, "holdout": 6})
    jid = r["job"]
    answered = 0
    while True:
        v = server.job_view(jid)
        if v["question"]:
            server.answer_job(jid, "Friendly and brief.")
            answered += 1
            time.sleep(0.2)
        elif v["status"] != "running":
            break
        else:
            time.sleep(0.05)
    v = server.job_view(jid)
    assert v["status"] == "done", v["error"] or v["log"][-3:]
    assert answered >= 1 and any(l["msg"].startswith("[1/7]") for l in v["log"])
    b = server.run_bundle("hr-test")
    assert b["summary"]["complete"] and b["cases"] and b["has_agent"] and b["groundability"]["topics"]
    assert [x["name"] for x in server.list_runs()] == ["hr-test"]
    a = server.chat("hr-test", "How many days of annual leave?", [])
    assert a["answer"] and not a["error"]


def test_readonly_mode_blocks_chat_and_commissioning(monkeypatch):
    import json
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    monkeypatch.setenv("FORGE_READONLY", "1")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        assert json.load(urllib.request.urlopen(base + "/api/config")) == {"readonly": True}
        for path in ("/api/chat", "/api/start"):
            req = urllib.request.Request(base + path, data=b"{}", headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req)
                raise AssertionError("should have been refused")
            except urllib.error.HTTPError as e:
                assert e.code == 403
        assert urllib.request.urlopen(base + "/api/runs").status == 200        # browsing still works
    finally:
        httpd.shutdown()
