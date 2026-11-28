"""
PROJECT NEXUS — Autonomous Mobile Task Worker (Phase 4)
Processes tasks queued from iPhone (/mobile -> /nexus/tasks),
runs Web Search / Local AI / Sandbox, and stores results for mobile viewing.
"""
from __future__ import annotations
import time
import threading
from typing import Optional


class MobileTaskWorker:
    """Background worker that processes mobile_task entries from MemoryManager."""

    def __init__(self, ctx, poll_sec: float = 5.0):
        self.ctx = ctx
        self.poll_sec = poll_sec
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="MobileTaskWorker")
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)

    def process_once(self) -> int:
        """Process all pending mobile tasks once. Returns count processed."""
        from core.web_search import WebSearchEngine
        from memory.memory_manager import MemoryType

        entries = self.ctx.memory_manager.get_by_type(MemoryType.SHORT_TERM, limit=20)
        pending = [e for e in entries if e.key == "mobile_task" and not e.metadata.get("done")]
        processed = 0

        for entry in pending:
            task_text = entry.content.strip()
            result_text = ""

            # Route: web search if requested, else local AI or sandbox
            if task_text.lower().startswith(("/web ", "tra ", "tim ")):
                q = task_text.split(" ", 1)[1] if " " in task_text else task_text
                result_text = WebSearchEngine().format_context(q, max_results=3)
            elif self.ctx.inference_engine.is_loaded:
                result_text = self.ctx.inference_engine.generate_text(
                    [{"role": "user", "content": task_text}],
                    max_tokens=512,
                )
            else:
                result_text = (
                    f"[Đã nhận nhiệm vụ: {task_text}]\n"
                    "Gợi ý: Nạp model Qwen2.5-7B hoặc dùng tiền tố '/web <từ khóa>' để tra mạng."
                )

            self.ctx.memory_manager.store(
                result_text,
                memory_type=MemoryType.LONG_TERM,
                key=f"mobile_result:{entry.id}",
                importance=0.8,
                metadata={"task": task_text, "source_id": entry.id},
            )
            # Mark short-term task as done by updating content prefix
            entry.metadata["done"] = True
            self.ctx.memory_manager.delete(entry.id)
            processed += 1

        return processed

    def _loop(self):
        while self._running:
            try:
                self.process_once()
            except Exception:
                pass
            time.sleep(self.poll_sec)
