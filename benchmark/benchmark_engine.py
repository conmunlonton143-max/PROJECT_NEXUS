"""
PROJECT NEXUS — Benchmark Engine
Independent evaluation of model quality across 8 task categories.
"""
from __future__ import annotations
import time
import json
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional, Callable


BENCHMARK_DIR = Path("D:/PROJECT_NEXUS/benchmark")
RESULTS_DIR = Path("D:/PROJECT_NEXUS/reports")


@dataclass
class BenchmarkResult:
    run_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    model_name: str = ""
    timestamp: float = field(default_factory=time.time)
    # Category scores (0.0 – 1.0)
    python_programming: float = 0.0
    logic_reasoning: float = 0.0
    mathematics: float = 0.0
    instruction_following: float = 0.0
    error_correction: float = 0.0
    general_knowledge: float = 0.0
    context_retention: float = 0.0
    token_efficiency: float = 0.0
    # Aggregate
    overall_score: float = 0.0
    pass_rate: float = 0.0
    error_rate: float = 0.0
    avg_tokens_per_task: float = 0.0
    avg_tps: float = 0.0
    ram_gb: float = 0.0
    vram_gb: float = 0.0
    total_tasks: int = 0
    passed_tasks: int = 0
    failed_tasks: int = 0
    duration_sec: float = 0.0
    notes: str = ""


class BenchmarkEngine:
    """
    Independent benchmark runner for Project Nexus.

    Key principles:
    - Model under test cannot access answer keys
    - Separate train/val/test splits enforced
    - Regression checking across ALL categories
    - Configurable acceptance threshold
    """

    def __init__(
        self,
        inference_fn: Optional[Callable] = None,
        acceptance_threshold: float = 0.60,
    ):
        self.inference_fn = inference_fn
        self.acceptance_threshold = acceptance_threshold
        self._results: list[BenchmarkResult] = []
        self._baseline: Optional[BenchmarkResult] = None
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        self._load_history()

    # ------------------------------------------------------------------ #
    # Run full benchmark
    # ------------------------------------------------------------------ #

    def run_full(
        self,
        model_name: str,
        split: str = "test",
        progress_callback: Optional[Callable[[str, float], None]] = None,
    ) -> BenchmarkResult:
        """Run all benchmark categories and return results."""
        from benchmark.test_suites import TestSuites

        suites = TestSuites()
        result = BenchmarkResult(model_name=model_name)
        t0 = time.time()

        def _log(msg, pct):
            if progress_callback:
                progress_callback(msg, pct)

        categories = [
            ("python_programming", suites.python_tests(split)),
            ("logic_reasoning", suites.logic_tests(split)),
            ("mathematics", suites.math_tests(split)),
            ("instruction_following", suites.instruction_tests(split)),
            ("error_correction", suites.error_correction_tests(split)),
            ("general_knowledge", suites.knowledge_tests(split)),
            ("context_retention", suites.context_tests(split)),
            ("token_efficiency", suites.efficiency_tests(split)),
        ]

        all_passed = 0
        all_failed = 0
        all_tokens = []
        all_tps = []

        for i, (category, tests) in enumerate(categories):
            _log(f"Running {category}...", i / len(categories))
            score, passed, failed, tokens, tps = self._run_category(tests)
            setattr(result, category, round(score, 4))
            all_passed += passed
            all_failed += failed
            all_tokens.extend(tokens)
            all_tps.extend(tps)

        total = all_passed + all_failed
        result.total_tasks = total
        result.passed_tasks = all_passed
        result.failed_tasks = all_failed
        result.pass_rate = all_passed / max(1, total)
        result.error_rate = all_failed / max(1, total)
        result.avg_tokens_per_task = sum(all_tokens) / max(1, len(all_tokens))
        result.avg_tps = sum(all_tps) / max(1, len(all_tps))
        result.duration_sec = time.time() - t0

        # Collect resource usage
        try:
            import psutil, torch
            result.ram_gb = round(psutil.virtual_memory().used / 1024**3, 2)
            if torch.cuda.is_available():
                result.vram_gb = round(torch.cuda.memory_reserved(0) / 1024**3, 2)
        except Exception:
            pass

        # Overall score = weighted average
        weights = {
            "python_programming": 0.20,
            "logic_reasoning": 0.20,
            "mathematics": 0.15,
            "instruction_following": 0.15,
            "error_correction": 0.10,
            "general_knowledge": 0.10,
            "context_retention": 0.05,
            "token_efficiency": 0.05,
        }
        result.overall_score = round(
            sum(getattr(result, k) * w for k, w in weights.items()), 4
        )

        self._results.append(result)
        if self._baseline is None:
            self._baseline = result

        self._save_history()
        _log("Benchmark complete.", 1.0)
        return result

    def _run_category(self, tests: list[dict]) -> tuple:
        """Run a list of test cases. Returns (score, passed, failed, tokens, tps)."""
        if not tests or not self.inference_fn:
            return (0.0, 0, len(tests) if tests else 0, [], [])

        passed = 0
        tokens = []
        tps_list = []

        for test in tests:
            try:
                messages = [
                    {"role": "system", "content": "Answer the following question accurately and concisely."},
                    {"role": "user", "content": test["prompt"]},
                ]
                t0 = time.time()
                response = self.inference_fn(messages)
                elapsed = time.time() - t0
                token_count = len(response.split())
                tokens.append(token_count)
                tps_list.append(token_count / max(0.01, elapsed))

                if self._check_answer(response, test.get("expected", ""), test.get("check_type", "contains")):
                    passed += 1
            except Exception:
                pass

        total = len(tests)
        score = passed / max(1, total)
        return (score, passed, total - passed, tokens, tps_list)

    def _check_answer(self, response: str, expected: str, check_type: str) -> bool:
        """Evaluate whether the model's response is correct."""
        resp_lower = response.lower().strip()
        exp_lower = expected.lower().strip()

        if check_type == "exact":
            return resp_lower == exp_lower
        elif check_type == "contains":
            return exp_lower in resp_lower
        elif check_type == "python_exec":
            # Run the code and check for expected output
            import subprocess, tempfile
            with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
                import re
                code_blocks = re.findall(r'```python\n(.*?)```', response, re.DOTALL)
                code = code_blocks[0] if code_blocks else response
                f.write(code)
                tmp = f.name
            try:
                r = subprocess.run(["python", tmp], capture_output=True, text=True, timeout=5)
                return expected in r.stdout
            except Exception:
                return False
        elif check_type == "numeric":
            import re
            nums = re.findall(r'-?\d+\.?\d*', response)
            return expected in nums
        return False

    # ------------------------------------------------------------------ #
    # Comparison & acceptance
    # ------------------------------------------------------------------ #

    def compare_with_baseline(self, result: BenchmarkResult) -> dict:
        """Compare result against the established baseline."""
        if not self._baseline:
            return {"status": "no_baseline"}

        improvements = {}
        regressions = {}
        categories = [
            "python_programming", "logic_reasoning", "mathematics",
            "instruction_following", "error_correction", "general_knowledge",
            "context_retention", "token_efficiency",
        ]
        for cat in categories:
            before = getattr(self._baseline, cat)
            after = getattr(result, cat)
            delta = after - before
            if delta > 0.02:
                improvements[cat] = round(delta, 4)
            elif delta < -0.05:
                regressions[cat] = round(delta, 4)

        overall_delta = result.overall_score - self._baseline.overall_score
        meets_threshold = result.overall_score >= self.acceptance_threshold
        no_regressions = len(regressions) == 0

        return {
            "baseline_score": round(self._baseline.overall_score, 4),
            "new_score": round(result.overall_score, 4),
            "overall_delta": round(overall_delta, 4),
            "improvements": improvements,
            "regressions": regressions,
            "meets_threshold": meets_threshold,
            "no_regressions": no_regressions,
            "recommendation": "accept" if (meets_threshold and no_regressions) else "reject",
        }

    def set_as_baseline(self, result: BenchmarkResult):
        self._baseline = result

    # ------------------------------------------------------------------ #
    # History
    # ------------------------------------------------------------------ #

    def get_history(self) -> list[dict]:
        return [asdict(r) for r in self._results]

    def _save_history(self):
        path = RESULTS_DIR / "benchmark_history.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump([asdict(r) for r in self._results], f, indent=2)

    def _load_history(self):
        path = RESULTS_DIR / "benchmark_history.json"
        if not path.exists():
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._results = [BenchmarkResult(**d) for d in data]
            if self._results:
                self._baseline = self._results[0]
        except Exception:
            pass
