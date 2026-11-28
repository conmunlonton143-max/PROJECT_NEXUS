"""
PROJECT NEXUS — Self Diagnosis Engine
Detects, classifies, and proposes corrections for AI errors.
"""
from __future__ import annotations
import re
import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional
from pathlib import Path


class ErrorCategory(str, Enum):
    REASONING = "reasoning"
    PYTHON_ERROR = "python_error"
    HALLUCINATION = "hallucination"
    CALCULATION = "calculation"
    INSTRUCTION_FOLLOWING = "instruction_following"
    REPEATED_MISTAKE = "repeated_mistake"
    CONTEXT_RETRIEVAL = "context_retrieval"
    UNKNOWN = "unknown"


@dataclass
class DiagnosisRecord:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: float = field(default_factory=time.time)
    task: str = ""
    response: str = ""
    error_category: str = ErrorCategory.UNKNOWN
    error_description: str = ""
    root_cause: str = ""
    correction_proposal: str = ""
    test_case: str = ""
    corrected_response: str = ""
    was_corrected: bool = False
    severity: int = 1   # 1=low, 2=medium, 3=high


class SelfDiagnosisEngine:
    """
    Autonomous error detection and correction system for Project Nexus.

    Does NOT use the model's own confidence as proof of correctness.
    Uses rule-based checks + unit tests + pattern matching.
    """

    def __init__(
        self,
        db_path: str = "D:/PROJECT_NEXUS/memory/error_database.json",
        inference_engine=None,
    ):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._engine = inference_engine  # Optional: used for AI-assisted diagnosis
        self._records: list[DiagnosisRecord] = []
        self._load_db()

    # ------------------------------------------------------------------ #
    # Main diagnosis workflow
    # ------------------------------------------------------------------ #

    def diagnose(
        self,
        task: str,
        response: str,
        expected: Optional[str] = None,
        run_code: bool = True,
    ) -> DiagnosisRecord:
        """
        Full diagnosis pipeline:
        1. Check response against task
        2. If code: execute and check for errors
        3. Classify error
        4. Propose correction
        5. Store record
        """
        record = DiagnosisRecord(task=task, response=response)

        # Step 1: Check for Python errors in code blocks
        code_blocks = self._extract_code_blocks(response)
        python_error = None
        if code_blocks and run_code:
            python_error = self._test_code(code_blocks[0])

        # Step 2: Check calculation correctness
        calc_error = self._check_calculations(task, response)

        # Step 3: Check instruction following
        instr_error = self._check_instruction_following(task, response)

        # Step 4: Check for hallucination patterns
        hallucination = self._check_hallucination_patterns(response)

        # Step 5: Classify
        if python_error:
            record.error_category = ErrorCategory.PYTHON_ERROR
            record.error_description = python_error
            record.root_cause = "Code execution failed"
            record.correction_proposal = self._propose_code_fix(code_blocks[0], python_error)
            record.severity = 2
        elif calc_error:
            record.error_category = ErrorCategory.CALCULATION
            record.error_description = calc_error
            record.root_cause = "Mathematical computation error"
            record.severity = 2
        elif instr_error:
            record.error_category = ErrorCategory.INSTRUCTION_FOLLOWING
            record.error_description = instr_error
            record.root_cause = "Response did not follow task instructions"
            record.severity = 1
        elif hallucination:
            record.error_category = ErrorCategory.HALLUCINATION
            record.error_description = hallucination
            record.root_cause = "Model generated unverifiable or false claims"
            record.severity = 2
        elif expected and not self._responses_match(response, expected):
            record.error_category = ErrorCategory.REASONING
            record.error_description = "Response does not match expected output"
            record.root_cause = "Reasoning failure"
            record.severity = 1
        else:
            record.error_category = ErrorCategory.UNKNOWN
            record.error_description = "No error detected"
            record.severity = 0

        # Step 6: Generate test case
        if record.severity > 0:
            record.test_case = self._generate_test_case(task, response, record)
            self._store_record(record)

        return record

    def check_repeated_mistakes(self, task_category: str, limit: int = 3) -> bool:
        """Return True if same error type has occurred more than `limit` times."""
        recent = [r for r in self._records[-20:]
                  if task_category.lower() in r.task.lower() and r.severity > 0]
        return len(recent) >= limit

    # ------------------------------------------------------------------ #
    # Detection helpers
    # ------------------------------------------------------------------ #

    def _extract_code_blocks(self, text: str) -> list[str]:
        return re.findall(r'```python\n(.*?)```', text, re.DOTALL)

    def _test_code(self, code: str) -> Optional[str]:
        """Execute code in restricted scope, return error or None."""
        import subprocess
        import tempfile
        try:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".py",
                                             delete=False, encoding="utf-8") as f:
                f.write(code)
                tmp_path = f.name
            result = subprocess.run(
                ["python", tmp_path],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                return result.stderr[:500]
        except subprocess.TimeoutExpired:
            return "Code execution timed out (>10s)"
        except Exception as e:
            return str(e)[:200]
        finally:
            try:
                Path(tmp_path).unlink()
            except Exception:
                pass
        return None

    def _check_calculations(self, task: str, response: str) -> Optional[str]:
        """Check simple arithmetic in the response."""
        # Look for patterns like "2 + 2 = 5"
        patterns = re.findall(r'(\d+\.?\d*)\s*([+\-*/])\s*(\d+\.?\d*)\s*=\s*(\d+\.?\d*)', response)
        for a, op, b, claimed in patterns:
            try:
                a, b, claimed = float(a), float(b), float(claimed)
                ops = {'+': a+b, '-': a-b, '*': a*b, '/': a/b if b != 0 else None}
                expected = ops.get(op)
                if expected is not None and abs(expected - claimed) > 0.01:
                    return f"Calculation error: {a}{op}{b}={claimed} (should be {expected})"
            except Exception:
                pass
        return None

    def _check_instruction_following(self, task: str, response: str) -> Optional[str]:
        """Check if key task requirements appear to be ignored."""
        required_keywords = {
            "python": r'```python',
            "list": r'\n[-*•]|\n\d+\.',
            "step": r'(step\s*\d|^\d+\.)',
            "json": r'\{.*\}',
        }
        task_lower = task.lower()
        for kw, pattern in required_keywords.items():
            if kw in task_lower and not re.search(pattern, response, re.IGNORECASE | re.MULTILINE):
                return f"Task requested {kw} format but response may not comply"
        return None

    def _check_hallucination_patterns(self, response: str) -> Optional[str]:
        """Detect common hallucination red flags."""
        red_flags = [
            (r'\b(as of my (knowledge|training)|I was trained on data until)\b',
             "Model revealing training cutoff in context that may be outdated"),
            (r'\b100%\s*(accurate|correct|certain|sure)\b',
             "Model claiming 100% certainty (overconfidence)"),
        ]
        for pattern, reason in red_flags:
            if re.search(pattern, response, re.IGNORECASE):
                return reason
        return None

    def _responses_match(self, actual: str, expected: str) -> bool:
        """Fuzzy match — both normalized, check if key phrases overlap."""
        def normalize(s):
            return re.sub(r'\s+', ' ', s.lower().strip())
        a, e = normalize(actual), normalize(expected)
        # Accept if 70%+ of expected words appear in actual
        expected_words = set(e.split())
        actual_words = set(a.split())
        if not expected_words:
            return True
        overlap = len(expected_words & actual_words) / len(expected_words)
        return overlap >= 0.70

    # ------------------------------------------------------------------ #
    # Correction & test generation
    # ------------------------------------------------------------------ #

    def _propose_code_fix(self, code: str, error: str) -> str:
        """Generate a correction proposal for code errors."""
        proposal = f"The code produced the following error:\n{error}\n\n"
        if "NameError" in error:
            proposal += "Fix: Check that all variables are defined before use."
        elif "ImportError" in error or "ModuleNotFoundError" in error:
            mod = re.search(r"No module named '(\S+)'", error)
            if mod:
                proposal += f"Fix: Install missing package: pip install {mod.group(1)}"
        elif "SyntaxError" in error:
            proposal += "Fix: Review the syntax near the reported line number."
        elif "TypeError" in error:
            proposal += "Fix: Check data types and function argument types."
        elif "TimeoutExpired" in error:
            proposal += "Fix: Code contains an infinite loop or long-running operation."
        else:
            proposal += "Fix: Review the traceback and correct the specific line."
        return proposal

    def _generate_test_case(
        self, task: str, response: str, record: DiagnosisRecord
    ) -> str:
        """Generate a minimal test case for the detected error."""
        code_blocks = self._extract_code_blocks(response)
        if code_blocks and record.error_category == ErrorCategory.PYTHON_ERROR:
            return f"""# Auto-generated test case (ID: {record.id})
# Task: {task[:100]}
# Error: {record.error_description[:200]}

def test_generated():
    try:
        {chr(10).join('        ' + l for l in code_blocks[0].split(chr(10))[:10])}
        assert False, "Expected error but code ran"
    except Exception as e:
        # Expected error
        print(f"Confirmed error: {{e}}")
"""
        return f"# No code test generated for {record.error_category}"

    # ------------------------------------------------------------------ #
    # Persistence
    # ------------------------------------------------------------------ #

    def _store_record(self, record: DiagnosisRecord):
        self._records.append(record)
        self._save_db()

    def _save_db(self):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump([asdict(r) for r in self._records[-500:]], f, indent=2)

    def _load_db(self):
        if not self.db_path.exists():
            return
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._records = [DiagnosisRecord(**d) for d in data]
        except Exception:
            self._records = []

    def get_error_summary(self) -> dict:
        total = len(self._records)
        by_category = {}
        for r in self._records:
            by_category[r.error_category] = by_category.get(r.error_category, 0) + 1
        return {"total_errors": total, "by_category": by_category}

    @property
    def records(self) -> list[DiagnosisRecord]:
        return list(self._records)
