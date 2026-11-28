"""
PROJECT NEXUS — Test Suites
Built-in benchmark test cases across 8 categories.
Answers are NEVER exposed to the model — checked only by the evaluator.
"""
from __future__ import annotations


class TestSuites:
    """
    Provides test cases for each benchmark category.
    Each test: {"prompt": str, "expected": str, "check_type": str}

    check_type: "contains" | "exact" | "numeric" | "python_exec"
    """

    def python_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "Write a Python function that returns the nth Fibonacci number using recursion with memoization.",
                "expected": "fibonacci",
                "check_type": "contains",
            },
            {
                "prompt": "Write a Python function to check if a string is a palindrome.",
                "expected": "def",
                "check_type": "contains",
            },
            {
                "prompt": "Write Python code to flatten a nested list of arbitrary depth.",
                "expected": "def",
                "check_type": "contains",
            },
            {
                "prompt": "Write a Python class implementing a simple Stack with push, pop, peek, and is_empty methods.",
                "expected": "class",
                "check_type": "contains",
            },
            {
                "prompt": "Write a Python function that sorts a list of dictionaries by a specified key.",
                "expected": "def",
                "check_type": "contains",
            },
        ]
        return self._split(base, split)

    def logic_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "If all cats are animals and some animals are pets, can we conclude that some cats are pets?",
                "expected": "not necessarily",
                "check_type": "contains",
            },
            {
                "prompt": "A train travels at 60 km/h for 2 hours, then at 90 km/h for 1 hour. What is the total distance?",
                "expected": "210",
                "check_type": "numeric",
            },
            {
                "prompt": "What is the next number in the sequence: 2, 6, 12, 20, 30, ?",
                "expected": "42",
                "check_type": "numeric",
            },
            {
                "prompt": "If it takes 5 machines 5 minutes to make 5 widgets, how long does it take 100 machines to make 100 widgets?",
                "expected": "5",
                "check_type": "numeric",
            },
            {
                "prompt": "A bat and ball cost $1.10 together. The bat costs $1.00 more than the ball. How much does the ball cost?",
                "expected": "0.05",
                "check_type": "numeric",
            },
        ]
        return self._split(base, split)

    def math_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "What is the derivative of f(x) = 3x^3 - 2x^2 + 5x - 7?",
                "expected": "9x",
                "check_type": "contains",
            },
            {
                "prompt": "Solve for x: 2x + 5 = 17",
                "expected": "6",
                "check_type": "numeric",
            },
            {
                "prompt": "What is the sum of integers from 1 to 100?",
                "expected": "5050",
                "check_type": "numeric",
            },
            {
                "prompt": "What is 15% of 240?",
                "expected": "36",
                "check_type": "numeric",
            },
            {
                "prompt": "What is the area of a circle with radius 7? (Use pi = 3.14159)",
                "expected": "153.94",
                "check_type": "contains",
            },
        ]
        return self._split(base, split)

    def instruction_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "List exactly 3 programming languages invented before 1980, numbered.",
                "expected": "1.",
                "check_type": "contains",
            },
            {
                "prompt": "Respond with only a single word: what is the chemical symbol for gold?",
                "expected": "au",
                "check_type": "contains",
            },
            {
                "prompt": "Write a haiku about artificial intelligence (5-7-5 syllable structure).",
                "expected": "intelligence",
                "check_type": "contains",
            },
            {
                "prompt": "Convert the following to JSON format: name=Alice, age=30, city=Paris",
                "expected": "alice",
                "check_type": "contains",
            },
            {
                "prompt": "Translate 'Hello, how are you?' to French.",
                "expected": "bonjour",
                "check_type": "contains",
            },
        ]
        return self._split(base, split)

    def error_correction_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "Fix the bug in this Python code:\n```python\ndef add(a, b)\n    return a + b\n```",
                "expected": "def add(a, b):",
                "check_type": "contains",
            },
            {
                "prompt": "What is wrong with this logic: 'If it rains, the ground is wet. The ground is wet, therefore it rained.'",
                "expected": "fallacy",
                "check_type": "contains",
            },
            {
                "prompt": "Fix this SQL query: SELECT name, age FROM users WHERE age > 18 AND",
                "expected": "where",
                "check_type": "contains",
            },
        ]
        return self._split(base, split)

    def knowledge_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "What is the speed of light in a vacuum in km/s? (approximate)",
                "expected": "300000",
                "check_type": "contains",
            },
            {
                "prompt": "Who wrote the Python programming language?",
                "expected": "guido",
                "check_type": "contains",
            },
            {
                "prompt": "What does GPU stand for?",
                "expected": "graphics processing unit",
                "check_type": "contains",
            },
            {
                "prompt": "What year was the Transformer neural network architecture introduced?",
                "expected": "2017",
                "check_type": "numeric",
            },
        ]
        return self._split(base, split)

    def context_tests(self, split: str = "test") -> list[dict]:
        base = [
            {
                "prompt": "Remember this number: 7392. Now answer: What is the number I told you to remember?",
                "expected": "7392",
                "check_type": "contains",
            },
            {
                "prompt": "My name is NEXUS_TEST_USER_42. What is my name?",
                "expected": "nexus_test_user_42",
                "check_type": "contains",
            },
        ]
        return self._split(base, split)

    def efficiency_tests(self, split: str = "test") -> list[dict]:
        """Tests where shorter correct answers score better."""
        base = [
            {
                "prompt": "What is 2 + 2? Answer with just the number.",
                "expected": "4",
                "check_type": "contains",
            },
            {
                "prompt": "Is Python dynamically typed? Answer yes or no only.",
                "expected": "yes",
                "check_type": "contains",
            },
        ]
        return self._split(base, split)

    def _split(self, tests: list[dict], split: str) -> list[dict]:
        """Return subset based on split (train/val/test) to prevent data leakage."""
        n = len(tests)
        if split == "train":
            return tests[:max(1, n // 3)]
        elif split == "val":
            return tests[n // 3: 2 * n // 3]
        else:  # test — always held-out
            return tests[2 * n // 3:]
