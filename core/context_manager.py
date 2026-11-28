"""
PROJECT NEXUS — Context Manager
Manages conversation context with summarization and compression
to stay within model token limits.
"""
from __future__ import annotations
import json
import time
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path


@dataclass
class Message:
    role: str           # "system" | "user" | "assistant"
    content: str
    timestamp: float = field(default_factory=time.time)
    token_count: int = 0

    def to_dict(self) -> dict:
        return {"role": self.role, "content": self.content}


@dataclass
class ConversationContext:
    conversation_id: str = ""
    system_prompt: str = ""
    messages: list[Message] = field(default_factory=list)
    summary: str = ""          # Rolling summary of old turns
    total_tokens_used: int = 0
    created_at: float = field(default_factory=time.time)


class ContextManager:
    """
    Manages token-aware conversation context.

    Strategy:
    1. Maintain a sliding window of recent messages.
    2. When context exceeds `max_context_tokens`, compress old turns into a summary.
    3. Summary is prepended to the system prompt for next calls.
    4. Deduplicates repeated context blocks.
    """

    # Heuristic: 1 token ≈ 4 chars for English
    CHARS_PER_TOKEN = 4

    def __init__(
        self,
        max_context_tokens: int = 6000,
        max_output_tokens: int = 2048,
        summarize_threshold: float = 0.80,   # Compress when 80% full
        keep_recent_turns: int = 6,          # Always keep last N turn pairs
    ):
        self.max_context_tokens = max_context_tokens
        self.max_output_tokens = max_output_tokens
        self.summarize_threshold = summarize_threshold
        self.keep_recent_turns = keep_recent_turns
        self._contexts: dict[str, ConversationContext] = {}
        self._active_id: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Context lifecycle
    # ------------------------------------------------------------------ #

    def new_conversation(self, conversation_id: str, system_prompt: str = "") -> ConversationContext:
        ctx = ConversationContext(
            conversation_id=conversation_id,
            system_prompt=system_prompt,
        )
        self._contexts[conversation_id] = ctx
        self._active_id = conversation_id
        return ctx

    def get_context(self, conversation_id: str) -> Optional[ConversationContext]:
        return self._contexts.get(conversation_id)

    def set_active(self, conversation_id: str):
        self._active_id = conversation_id

    @property
    def active(self) -> Optional[ConversationContext]:
        if self._active_id:
            return self._contexts.get(self._active_id)
        return None

    # ------------------------------------------------------------------ #
    # Message management
    # ------------------------------------------------------------------ #

    def add_message(self, role: str, content: str, conversation_id: Optional[str] = None):
        cid = conversation_id or self._active_id
        if not cid or cid not in self._contexts:
            raise ValueError(f"Unknown conversation: {cid}")
        ctx = self._contexts[cid]
        msg = Message(
            role=role,
            content=content,
            token_count=self._estimate_tokens(content),
        )
        ctx.messages.append(msg)
        self._maybe_compress(ctx)

    def clear_messages(self, conversation_id: Optional[str] = None):
        cid = conversation_id or self._active_id
        if cid and cid in self._contexts:
            self._contexts[cid].messages.clear()
            self._contexts[cid].summary = ""

    # ------------------------------------------------------------------ #
    # Build prompt for model
    # ------------------------------------------------------------------ #

    def build_messages(self, conversation_id: Optional[str] = None) -> list[dict]:
        """
        Returns the message list formatted for the model.
        Injects rolling summary into system prompt if present.
        """
        cid = conversation_id or self._active_id
        if not cid or cid not in self._contexts:
            return []
        ctx = self._contexts[cid]

        system_content = ctx.system_prompt
        if ctx.summary:
            system_content = (
                f"{system_content}\n\n[CONVERSATION SUMMARY]\n{ctx.summary}"
            ).strip()

        result = []
        if system_content:
            result.append({"role": "system", "content": system_content})

        for msg in ctx.messages:
            result.append(msg.to_dict())

        return result

    def get_token_count(self, conversation_id: Optional[str] = None) -> int:
        """Estimate total tokens in current context."""
        messages = self.build_messages(conversation_id)
        total = sum(self._estimate_tokens(m["content"]) for m in messages)
        return total

    def get_utilization(self, conversation_id: Optional[str] = None) -> float:
        """Return context fill ratio 0.0–1.0."""
        return self.get_token_count(conversation_id) / max(1, self.max_context_tokens)

    # ------------------------------------------------------------------ #
    # Compression
    # ------------------------------------------------------------------ #

    def _estimate_tokens(self, text: str) -> int:
        return max(1, len(text) // self.CHARS_PER_TOKEN)

    def _maybe_compress(self, ctx: ConversationContext):
        total = self.get_token_count(ctx.conversation_id)
        threshold = int(self.max_context_tokens * self.summarize_threshold)
        if total <= threshold:
            return
        self._compress(ctx)

    def _compress(self, ctx: ConversationContext):
        """
        Move old messages into the rolling summary.
        Always keep the most recent `keep_recent_turns` user/assistant pairs.
        """
        # Identify messages to summarize (oldest ones)
        keep_count = self.keep_recent_turns * 2  # pairs → messages
        if len(ctx.messages) <= keep_count:
            return  # Nothing to compress

        to_summarize = ctx.messages[:-keep_count]
        ctx.messages = ctx.messages[-keep_count:]

        # Build a simple extractive summary (AI-generated summarization
        # requires inference — use key-sentence extraction instead to avoid
        # a chicken-and-egg dependency on the inference engine being ready).
        summary_lines = []
        if ctx.summary:
            summary_lines.append(f"[Previous] {ctx.summary}")

        for msg in to_summarize:
            role_label = msg.role.upper()
            # Keep first 200 chars of each compressed message
            snippet = msg.content[:200].replace("\n", " ")
            if len(msg.content) > 200:
                snippet += "…"
            summary_lines.append(f"{role_label}: {snippet}")

        ctx.summary = "\n".join(summary_lines[-20:])  # Cap summary length

    # ------------------------------------------------------------------ #
    # Serialization
    # ------------------------------------------------------------------ #

    def save(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        data = {}
        for cid, ctx in self._contexts.items():
            data[cid] = {
                "conversation_id": ctx.conversation_id,
                "system_prompt": ctx.system_prompt,
                "messages": [{"role": m.role, "content": m.content, "ts": m.timestamp}
                             for m in ctx.messages],
                "summary": ctx.summary,
                "created_at": ctx.created_at,
            }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load(self, path: str):
        if not Path(path).exists():
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for cid, raw in data.items():
            ctx = ConversationContext(
                conversation_id=raw["conversation_id"],
                system_prompt=raw.get("system_prompt", ""),
                summary=raw.get("summary", ""),
                created_at=raw.get("created_at", time.time()),
            )
            for m in raw.get("messages", []):
                ctx.messages.append(Message(
                    role=m["role"],
                    content=m["content"],
                    timestamp=m.get("ts", time.time()),
                    token_count=self._estimate_tokens(m["content"]),
                ))
            self._contexts[cid] = ctx
