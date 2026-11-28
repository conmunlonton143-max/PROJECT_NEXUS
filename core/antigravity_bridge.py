"""
PROJECT NEXUS — Antigravity Collaboration Bridge
Local HTTP JSON + OpenAI-compatible API server so Antigravity and external tools
can collaborate with the local NEXUS engine (query model, run self-diagnosis,
inspect memory, and execute sandboxed tests).
"""
from __future__ import annotations
import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional
from core.nexus_context import get_nexus_context


class NexusBridgeHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return  # Silence default stdout spam

    def do_GET(self):
        ctx = get_nexus_context()
        if self.path == "/health":
            self._send_json(200, {
                "status": "ok",
                "model": ctx.inference_engine.status(),
                "resources": vars(ctx.resource_manager.snapshot()),
            })
        elif self.path == "/mobile":
            html = (
                "<!doctype html><html><head><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<meta name='apple-mobile-web-app-capable' content='yes'>"
                "<title>PROJECT NEXUS Mobile</title>"
                "<style>body{background:#0D0D1A;color:#E0E0F0;font-family:sans-serif;padding:16px}"
                "textarea,button{width:100%;padding:10px;margin-top:8px;border-radius:8px;border:1px solid #3A3A6A;background:#131325;color:#fff}"
                "button{background:#7B4FFF;font-weight:bold;border:none}</style></head><body>"
                "<h2>PROJECT NEXUS Mobile</h2><p>Giao nhiem vu cho Local AI / Antigravity:</p>"
                "<textarea id='q' rows='4' placeholder='Nhap nhiem vu hoac cau hoi...'></textarea>"
                "<button onclick='sendTask()'>Gui nhiem vu</button><pre id='out'></pre>"
                "<script>async function sendTask(){const q=document.getElementById('q').value;"
                "const r=await fetch('/nexus/tasks',{method:'POST',headers:{'Content-Type':'application/json'},"
                "body:JSON.stringify({task:q})});document.getElementById('out').textContent=await r.text();}</script>"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
        elif self.path == "/nexus/tasks":
            entries = ctx.memory_manager.get_by_type("short_term", limit=20)
            done_entries = [e for e in ctx.memory_manager.get_by_type("long_term", limit=20) if e.key.startswith("mobile_result:")]
            self._send_json(200, {
                "pending": [{"id": e.id, "task": e.content} for e in entries if e.key == "mobile_task"],
                "completed": [{"id": e.id, "task": e.metadata.get("task", ""), "result": e.content[:500]} for e in done_entries],
            })
        elif self.path == "/v1/models":
            self._send_json(200, {
                "object": "list",
                "data": [{"id": m.id, "name": m.name, "path": m.path}
                         for m in ctx.model_manager.installed_models()],
            })
        elif self.path == "/nexus/memory":
            self._send_json(200, ctx.memory_manager.stats())
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        ctx = get_nexus_context()
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "Invalid JSON"})
            return

        if self.path == "/v1/chat/completions":
            messages = data.get("messages", [])
            if not ctx.inference_engine.is_loaded:
                self._send_json(503, {"error": "No model loaded in Project Nexus"})
                return
            reply = ctx.inference_engine.generate_text(
                messages,
                max_tokens=data.get("max_tokens"),
                temperature=data.get("temperature"),
            )
            self._send_json(200, {
                "object": "chat.completion",
                "model": ctx.inference_engine.model_name,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}}],
            })
        elif self.path == "/nexus/diagnose":
            rec = ctx.diagnosis_engine.diagnose(
                data.get("task", ""),
                data.get("response", ""),
                expected=data.get("expected"),
            )
            self._send_json(200, {
                "id": rec.id,
                "category": rec.error_category,
                "description": rec.error_description,
                "proposal": rec.correction_proposal,
                "severity": rec.severity,
            })
        elif self.path == "/nexus/tasks":
            task_text = data.get("task", "").strip()
            if not task_text:
                self._send_json(400, {"error": "Empty task"})
                return
            tid = ctx.memory_manager.store(task_text, memory_type="short_term", key="mobile_task", importance=0.9)
            self._send_json(200, {"queued": True, "id": tid, "task": task_text})
        elif self.path == "/nexus/search":
            from core.web_search import WebSearchEngine
            query = data.get("query", "").strip()
            if not query:
                self._send_json(400, {"error": "Empty query"})
                return
            ws = WebSearchEngine()
            hits = ws.search(query, max_results=data.get("max_results", 5))
            self._send_json(200, {
                "query": query,
                "results": [{"title": h.title, "url": h.url, "snippet": h.snippet} for h in hits],
            })
        elif self.path == "/nexus/sandbox":
            res = ctx.execution_manager.execute(data.get("code", ""), timeout=data.get("timeout", 10))
            self._send_json(200, {
                "success": res.success,
                "returncode": res.returncode,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "was_blocked": res.was_blocked,
            })
        else:
            self._send_json(404, {"error": "Not found"})


def start_bridge_server(port: int = 8765, background: bool = False, host: str = "0.0.0.0") -> HTTPServer:
    from core.task_worker import MobileTaskWorker
    ctx = get_nexus_context()
    worker = MobileTaskWorker(ctx)
    worker.start()
    server = HTTPServer((host, port), NexusBridgeHandler)
    if background:
        t = threading.Thread(target=server.serve_forever, daemon=True, name="NexusBridge")
        t.start()
    else:
        print(f"PROJECT NEXUS Bridge listening on http://{host}:{port}")
        server.serve_forever()
    return server
