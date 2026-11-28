"""
PROJECT NEXUS — Conversation Manager
Ties together ContextManager + InferenceEngine + TokenOptimizer.
"""
from __future__ import annotations
import uuid
import time
from typing import Generator, Optional, Callable
from pathlib import Path

from core.context_manager import ContextManager
from core.token_optimizer import TokenOptimizer
from core.inference_engine import InferenceEngine, InferenceConfig


NEXUS_SYSTEM_PROMPT = """You are NEXUS, an advanced AI research assistant running locally.
You assist with coding, reasoning, self-analysis, and scientific research.
You are part of a self-evolving AI system capable of analyzing its own errors and improving.
Be concise, accurate, and think step by step when solving complex problems.
When writing Python code, include type hints and docstrings.
Admit uncertainty rather than hallucinating facts."""


class ConversationManager:
    """
    High-level conversation orchestrator for Project Nexus.

    Manages multiple named conversations, routes to InferenceEngine,
    and tracks stats per conversation.
    """

    def __init__(
        self,
        engine: Optional[InferenceEngine] = None,
        max_context_tokens: int = 6000,
        max_output_tokens: int = 2048,
        save_dir: str = "D:/PROJECT_NEXUS/logs",
    ):
        self.engine = engine or InferenceEngine()
        self.context_mgr = ContextManager(
            max_context_tokens=max_context_tokens,
            max_output_tokens=max_output_tokens,
        )
        self.token_opt = TokenOptimizer(
            max_context_tokens=max_context_tokens,
            max_output_tokens=max_output_tokens,
        )
        self.save_dir = Path(save_dir)
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self._active_cid: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Conversation lifecycle
    # ------------------------------------------------------------------ #

    def new_conversation(
        self,
        name: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> str:
        """Create a new conversation and return its ID."""
        cid = name or str(uuid.uuid4())[:8]
        self.context_mgr.new_conversation(
            cid,
            system_prompt=system_prompt or NEXUS_SYSTEM_PROMPT,
        )
        self._active_cid = cid
        return cid

    def set_active(self, cid: str):
        self._active_cid = cid
        self.context_mgr.set_active(cid)

    @property
    def active_id(self) -> Optional[str]:
        return self._active_cid

    def list_conversations(self) -> list[str]:
        return list(self.context_mgr._contexts.keys())

    def clear_history(self, cid: Optional[str] = None):
        self.context_mgr.clear_messages(cid or self._active_cid)

    # ------------------------------------------------------------------ #
    # Chat
    # ------------------------------------------------------------------ #

    def chat_stream(
        self,
        user_message: str,
        cid: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> Generator[str, None, str]:
        """
        Send a user message and stream back the assistant response.

        Yields individual token strings.
        Returns the full response text when exhausted.
        """
        cid = cid or self._active_cid
        if not cid:
            cid = self.new_conversation()

        # Add user message to context
        self.context_mgr.add_message("user", user_message, cid)

        # Build + optimize messages
        messages = self.context_mgr.build_messages(cid)
        messages = self.token_opt.optimize_messages(messages)

        # Track input tokens
        self.token_opt.begin_generation(messages)

        # Stream from engine
        full_response = []
        for chunk in self.engine.generate(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        ):
            full_response.append(chunk)
            self.token_opt.on_token_generated()
            if on_token:
                on_token(chunk)
            yield chunk

        response_text = "".join(full_response)
        self.token_opt.end_generation(response_text)

        # Store assistant response in context
        self.context_mgr.add_message("assistant", response_text, cid)

        # Auto-save after each exchange
        self._auto_save(cid)

        return response_text

    def chat(self, user_message: str, **kwargs) -> str:
        """Blocking chat — returns full response."""
        parts = []
        for chunk in self.chat_stream(user_message, **kwargs):
            parts.append(chunk)
        return "".join(parts)

    def stop(self):
        """Stop current generation."""
        self.engine.stop_generation()

    # ------------------------------------------------------------------ #
    # Stats
    # ------------------------------------------------------------------ #

    def get_stats(self) -> dict:
        s = self.token_opt.stats
        ctx_util = self.context_mgr.get_utilization(self._active_cid)
        return {
            "input_tokens": s.input_tokens,
            "output_tokens": s.output_tokens,
            "tokens_per_second": round(self.engine.last_tps, 1),
            "context_utilization": round(ctx_util * 100, 1),
            "session_total_input": s.session_total_input,
            "session_total_output": s.session_total_output,
            "model": self.engine.model_name,
            "backend": self.engine.backend,
        }

    # ------------------------------------------------------------------ #
    # Persistence
    # ------------------------------------------------------------------ #

    def _auto_save(self, cid: str):
        try:
            path = self.save_dir / f"conv_{cid}.json"
            self.context_mgr.save(str(path))
        except Exception:
            pass

    def load_conversation(self, cid: str) -> bool:
        path = self.save_dir / f"conv_{cid}.json"
        if not path.exists():
            return False
        self.context_mgr.load(str(path))
        self._active_cid = cid
        return True
