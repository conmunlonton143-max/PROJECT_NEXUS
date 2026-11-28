"""
PROJECT NEXUS — Token Optimizer
Tracks token usage, compresses prompts, and enforces context budgets.
"""
from __future__ import annotations
import time
import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TokenUsageStats:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    tokens_per_second: float = 0.0
    context_utilization: float = 0.0
    generation_time_sec: float = 0.0
    session_total_input: int = 0
    session_total_output: int = 0


class TokenOptimizer:
    """
    Tracks and optimizes token consumption for every inference call.

    Responsibilities:
    - Count tokens (heuristic: 1 token ≈ 4 chars)
    - Enforce max_context and max_output limits
    - Detect and remove duplicate context blocks
    - Compress whitespace and boilerplate
    - Report live stats
    """

    CHARS_PER_TOKEN = 4  # Conservative English estimate

    def __init__(
        self,
        max_context_tokens: int = 6000,
        max_output_tokens: int = 2048,
    ):
        self.max_context_tokens = max_context_tokens
        self.max_output_tokens = max_output_tokens
        self._stats = TokenUsageStats()
        self._gen_start: Optional[float] = None
        self._output_token_count: int = 0

    # ------------------------------------------------------------------ #
    # Token counting
    # ------------------------------------------------------------------ #

    def count_tokens(self, text: str) -> int:
        """Fast heuristic token count. Replace with tiktoken when available."""
        try:
            import tiktoken
            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            return max(1, len(text) // self.CHARS_PER_TOKEN)

    def count_messages(self, messages: list[dict]) -> int:
        total = 0
        for m in messages:
            total += self.count_tokens(m.get("content", ""))
            total += 4  # Role + formatting overhead
        return total

    # ------------------------------------------------------------------ #
    # Compression
    # ------------------------------------------------------------------ #

    def compress_prompt(self, text: str) -> str:
        """Light compression: normalize whitespace, remove redundant blank lines."""
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)
        text = text.strip()
        return text

    def deduplicate_messages(self, messages: list[dict]) -> list[dict]:
        """Remove messages whose content is a near-duplicate of a previous one."""
        seen: set[str] = set()
        result = []
        for msg in messages:
            # Use first 100 chars as dedup key (keeps role-aware)
            key = f"{msg.get('role','')}::{msg.get('content','')[:100]}"
            if key not in seen:
                seen.add(key)
                result.append(msg)
        return result

    def enforce_context_limit(
        self,
        messages: list[dict],
        reserve_for_output: int = None,
    ) -> list[dict]:
        """
        Trim messages from the front (oldest) until they fit within budget.
        Always preserves the system message and at least the last 2 messages.
        """
        reserve = reserve_for_output or self.max_output_tokens
        budget = self.max_context_tokens - reserve

        # Always keep system message
        system_msgs = [m for m in messages if m.get("role") == "system"]
        other_msgs = [m for m in messages if m.get("role") != "system"]

        system_tokens = sum(self.count_tokens(m["content"]) for m in system_msgs)
        budget -= system_tokens

        # Keep trimming from front until fits, but keep at least last 2
        while len(other_msgs) > 2:
            total = sum(self.count_tokens(m["content"]) for m in other_msgs)
            if total <= budget:
                break
            other_msgs.pop(0)

        return system_msgs + other_msgs

    def optimize_messages(self, messages: list[dict]) -> list[dict]:
        """Full pipeline: compress → deduplicate → enforce limit."""
        compressed = []
        for m in messages:
            compressed.append({
                "role": m.get("role", "user"),
                "content": self.compress_prompt(m.get("content", "")),
            })
        compressed = self.deduplicate_messages(compressed)
        compressed = self.enforce_context_limit(compressed)
        return compressed

    # ------------------------------------------------------------------ #
    # Stats tracking
    # ------------------------------------------------------------------ #

    def begin_generation(self, input_messages: list[dict]):
        self._gen_start = time.time()
        self._output_token_count = 0
        input_tokens = self.count_messages(input_messages)
        self._stats.input_tokens = input_tokens
        self._stats.session_total_input += input_tokens
        utilization = input_tokens / max(1, self.max_context_tokens)
        self._stats.context_utilization = min(1.0, utilization)

    def on_token_generated(self):
        """Call once per output token during streaming."""
        self._output_token_count += 1

    def end_generation(self, output_text: str = ""):
        elapsed = time.time() - (self._gen_start or time.time())
        output_tokens = self.count_tokens(output_text) if output_text else self._output_token_count
        self._stats.output_tokens = output_tokens
        self._stats.total_tokens = self._stats.input_tokens + output_tokens
        self._stats.generation_time_sec = elapsed
        self._stats.tokens_per_second = output_tokens / max(0.01, elapsed)
        self._stats.session_total_output += output_tokens

    @property
    def stats(self) -> TokenUsageStats:
        return self._stats

    def stats_summary(self) -> str:
        s = self._stats
        return (
            f"In:{s.input_tokens} Out:{s.output_tokens} "
            f"Tok/s:{s.tokens_per_second:.1f} "
            f"Ctx:{s.context_utilization*100:.0f}%"
        )
