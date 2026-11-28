"""
PROJECT NEXUS — Inference Engine
Unified local AI inference using llama-cpp-python (primary)
with Transformers fallback. Supports streaming, CUDA, stop tokens.
"""
from __future__ import annotations
import os
import threading
import time
import json
from dataclasses import dataclass
from typing import Generator, Optional, Callable
from pathlib import Path


@dataclass
class InferenceConfig:
    model_path: str = ""
    n_gpu_layers: int = -1          # -1 = all layers on GPU
    n_ctx: int = 8192               # Context window
    n_threads: int = 6              # CPU threads for prompt processing
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 40
    repeat_penalty: float = 1.1
    max_tokens: int = 2048
    stream: bool = True
    seed: int = -1                  # -1 = random
    verbose: bool = False


class InferenceEngine:
    """
    Local AI inference engine for Project Nexus.

    Backend priority:
    1. llama-cpp-python (GGUF, CUDA-accelerated) — primary
    2. Transformers + bitsandbytes 4-bit — fallback for HF models

    Thread-safe streaming via callback or generator.
    """

    def __init__(self, config: Optional[InferenceConfig] = None):
        self.config = config or InferenceConfig()
        self._model = None           # Llama instance
        self._hf_model = None        # Transformers model
        self._hf_tokenizer = None
        self._backend: str = "none"  # "llamacpp" | "transformers"
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._loaded_model_path: str = ""

        # Stats
        self.total_tokens_generated: int = 0
        self.last_tps: float = 0.0
        self.load_time_sec: float = 0.0

    # ------------------------------------------------------------------ #
    # Model loading
    # ------------------------------------------------------------------ #

    def load_model(
        self,
        model_path: str,
        backend: str = "auto",
        progress_callback: Optional[Callable[[str], None]] = None,
    ) -> bool:
        """
        Load a model from disk.

        Args:
            model_path: Absolute path to .gguf file or HF model directory
            backend: "llamacpp" | "transformers" | "auto"
            progress_callback: Receives status strings during loading
        """
        def _log(msg: str):
            if progress_callback:
                progress_callback(msg)

        model_path = str(Path(model_path).resolve())
        if not os.path.exists(model_path):
            _log(f"ERROR: Model not found: {model_path}")
            return False

        is_gguf = model_path.lower().endswith(".gguf")
        use_backend = backend
        if backend == "auto":
            use_backend = "llamacpp" if is_gguf else "transformers"

        t0 = time.time()

        with self._lock:
            if use_backend == "llamacpp":
                success = self._load_llamacpp(model_path, _log)
            else:
                success = self._load_transformers(model_path, _log)

        if success:
            self.load_time_sec = time.time() - t0
            self._loaded_model_path = model_path
            _log(f"Model loaded in {self.load_time_sec:.1f}s via {self._backend}")

        return success

    def _load_llamacpp(self, model_path: str, log: Callable) -> bool:
        try:
            try:
                import torch
                _torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
                if os.path.isdir(_torch_lib) and hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(_torch_lib)
            except Exception:
                pass
            import llama_cpp
            from llama_cpp import Llama
            ngl = self.config.n_gpu_layers if llama_cpp.llama_supports_gpu_offload() else 0
            log(f"Loading GGUF: {os.path.basename(model_path)}")
            log(f"GPU layers: {ngl}, Context: {self.config.n_ctx}")

            self._model = Llama(
                model_path=model_path,
                n_gpu_layers=ngl,
                n_ctx=self.config.n_ctx,
                n_threads=self.config.n_threads,
                verbose=self.config.verbose,
                seed=self.config.seed,
            )
            self._backend = "llamacpp"
            return True
        except ImportError:
            log("llama-cpp-python not installed, trying transformers...")
            return False
        except Exception as e:
            log(f"llama-cpp load error: {e}")
            return False

    def _load_transformers(self, model_path: str, log: Callable) -> bool:
        try:
            import torch
            from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

            log(f"Loading HF model: {os.path.basename(model_path)}")
            cuda_ok = torch.cuda.is_available()
            device = "cuda" if cuda_ok else "cpu"
            log(f"Device: {device}")

            self._hf_tokenizer = AutoTokenizer.from_pretrained(
                model_path, trust_remote_code=True
            )

            quant_config = None
            if cuda_ok:
                try:
                    quant_config = BitsAndBytesConfig(
                        load_in_4bit=True,
                        bnb_4bit_quant_type="nf4",
                        bnb_4bit_compute_dtype=torch.float16,
                    )
                    log("4-bit quantization enabled")
                except Exception:
                    log("bitsandbytes 4-bit unavailable, loading in fp16")

            self._hf_model = AutoModelForCausalLM.from_pretrained(
                model_path,
                quantization_config=quant_config,
                device_map="auto" if cuda_ok else None,
                torch_dtype=torch.float16 if cuda_ok else torch.float32,
                trust_remote_code=True,
            )
            self._backend = "transformers"
            return True
        except Exception as e:
            log(f"Transformers load error: {e}")
            return False

    def unload_model(self):
        """Release model from VRAM/RAM."""
        with self._lock:
            if self._model is not None:
                del self._model
                self._model = None
            if self._hf_model is not None:
                del self._hf_model
                self._hf_model = None
            if self._hf_tokenizer is not None:
                del self._hf_tokenizer
                self._hf_tokenizer = None
            self._backend = "none"
            self._loaded_model_path = ""
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    @property
    def is_loaded(self) -> bool:
        return self._backend != "none"

    @property
    def model_name(self) -> str:
        if self._loaded_model_path:
            return os.path.basename(self._loaded_model_path)
        return "No model loaded"

    @property
    def backend(self) -> str:
        return self._backend

    # ------------------------------------------------------------------ #
    # Inference
    # ------------------------------------------------------------------ #

    def generate(
        self,
        messages: list[dict],
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        stream: bool = True,
        stop_sequences: Optional[list[str]] = None,
    ) -> Generator[str, None, None]:
        """
        Run inference and yield tokens as they are generated.

        Args:
            messages: Chat messages [{"role": ..., "content": ...}]
            max_tokens: Override config max_tokens
            temperature: Override config temperature
            top_p: Override config top_p
            stream: If True, yield tokens incrementally
            stop_sequences: Additional stop strings
        """
        if not self.is_loaded:
            yield "[ERROR: No model loaded]"
            return

        self._stop_event.clear()
        max_tok = max_tokens or self.config.max_tokens
        temp = temperature if temperature is not None else self.config.temperature
        tp = top_p if top_p is not None else self.config.top_p

        if self._backend == "llamacpp":
            yield from self._generate_llamacpp(messages, max_tok, temp, tp, stream, stop_sequences)
        else:
            yield from self._generate_transformers(messages, max_tok, temp, tp, stream)

    def _generate_llamacpp(
        self, messages, max_tokens, temperature, top_p, stream, stop_sequences
    ) -> Generator[str, None, None]:
        stops = stop_sequences or []
        t0 = time.time()
        token_count = 0

        try:
            response = self._model.create_chat_completion(
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
                repeat_penalty=self.config.repeat_penalty,
                stop=stops if stops else None,
                stream=stream,
            )

            if stream:
                for chunk in response:
                    if self._stop_event.is_set():
                        break
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    text = delta.get("content", "")
                    if text:
                        token_count += 1
                        self.total_tokens_generated += 1
                        yield text
            else:
                text = response["choices"][0]["message"]["content"]
                yield text
                token_count = len(text.split())

        except Exception as e:
            yield f"\n[InferenceError: {e}]"
        finally:
            elapsed = time.time() - t0
            self.last_tps = token_count / max(0.01, elapsed)

    def _generate_transformers(
        self, messages, max_tokens, temperature, top_p, stream
    ) -> Generator[str, None, None]:
        try:
            import torch
            from transformers import TextIteratorStreamer
            import threading as th

            tokenizer = self._hf_tokenizer
            model = self._hf_model

            # Build prompt using chat template
            text = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = tokenizer(text, return_tensors="pt")
            if torch.cuda.is_available():
                inputs = {k: v.cuda() for k, v in inputs.items()}

            if stream:
                streamer = TextIteratorStreamer(
                    tokenizer, skip_prompt=True, skip_special_tokens=True
                )
                gen_kwargs = dict(
                    **inputs,
                    max_new_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    do_sample=temperature > 0,
                    streamer=streamer,
                )
                t = th.Thread(target=model.generate, kwargs=gen_kwargs)
                t.start()
                t0 = time.time()
                token_count = 0
                for token in streamer:
                    if self._stop_event.is_set():
                        break
                    token_count += 1
                    yield token
                t.join()
                self.last_tps = token_count / max(0.01, time.time() - t0)
            else:
                with torch.no_grad():
                    out = model.generate(**inputs, max_new_tokens=max_tokens)
                result = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:],
                                          skip_special_tokens=True)
                yield result

        except Exception as e:
            yield f"\n[TransformersError: {e}]"

    def stop_generation(self):
        """Signal the generation to stop at next token."""
        self._stop_event.set()

    # ------------------------------------------------------------------ #
    # Simple blocking generate
    # ------------------------------------------------------------------ #

    def generate_text(self, messages: list[dict], **kwargs) -> str:
        """Blocking generate — returns full response string."""
        parts = []
        for chunk in self.generate(messages, stream=True, **kwargs):
            parts.append(chunk)
        return "".join(parts)

    # ------------------------------------------------------------------ #
    # Status
    # ------------------------------------------------------------------ #

    def status(self) -> dict:
        return {
            "loaded": self.is_loaded,
            "model": self.model_name,
            "backend": self._backend,
            "tokens_per_second": round(self.last_tps, 1),
            "total_tokens_generated": self.total_tokens_generated,
            "load_time_sec": round(self.load_time_sec, 1),
            "context_window": self.config.n_ctx,
        }
