# PROJECT NEXUS — Model Comparison & Selection Report
**Generated:** 2026-11-28  
**Hardware Context:** RTX 5060 Laptop (8GB VRAM), 16GB RAM, 198GB free on D:

---

## Target Hardware Constraints

- **VRAM Budget:** 6.5 GB (safe ceiling, leaving headroom for OS and app)
- **RAM Budget:** 10 GB (model context + application)
- **Storage Budget:** Up to 15 GB (comfortable)
- **Backend Requirement:** Must support CUDA 12.8 / Blackwell compute 12.0

---

## GLM Family Research

### GLM-4.7-Flash (THUDM/GLM-4.7-Flash)
| Property | Value |
|---|---|
| Total Parameters | ~30B (MoE) |
| Active Parameters | ~3B per token |
| File Size (Q4_K_M GGUF) | ~16 GB |
| VRAM Required | ~12–16 GB (must load all experts) |
| Context Window | 128K |
| LoRA Compatible | Yes (with PEFT) |
| License | GLM-4 License (commercial restrictions) |
| Local Inference | Possible but requires 16GB+ VRAM |
| **Verdict** | ❌ **TOO LARGE — exceeds 8GB VRAM budget** |

> ⚠️ MoE models load ALL expert weights into VRAM/RAM, not just active ones. 30B total = 30B memory footprint.

### GLM-4-9B-Chat (THUDM/glm-4-9b-chat)
| Property | Value |
|---|---|
| Total Parameters | 9.4B (dense) |
| Active Parameters | 9.4B (all, dense model) |
| File Size (Q4_K_M GGUF) | ~5.5 GB |
| VRAM Required | ~7.2–8.0 GB (Q4_K_M + 8K KV cache) |
| Context Window | 128K |
| LoRA Compatible | Yes |
| License | GLM-4 License (open for research/non-commercial) |
| Local Inference | Yes (llama.cpp, transformers) |
| **Verdict** | ⚠️ **RISKY — 7.2–8.0 GB on 7.93 GB VRAM, OOM risk at context > 4K** |

### GLM-4.5-Air (THUDM/GLM-4.5-Air)
| Property | Value |
|---|---|
| Total Parameters | ~106B (MoE) |
| Active Parameters | ~12B per token |
| File Size | ~55+ GB |
| VRAM Required | 40+ GB |
| **Verdict** | ❌ **FAR TOO LARGE** |

### GLM-4.5 / GLM-4.6 (Flagship)
| Property | Value |
|---|---|
| Total Parameters | 355–357B (MoE) |
| **Verdict** | ❌ **IMPOSSIBLE on this hardware** |

---

## Alternative Model Research

### Qwen2.5-7B-Instruct (Qwen/Qwen2.5-7B-Instruct)
| Property | Value |
|---|---|
| Total Parameters | 7.6B (dense) |
| Active Parameters | 7.6B |
| File Size (Q4_K_M GGUF) | **4.68 GB** |
| VRAM Required (Q4_K_M + 8K ctx) | **~5.5–6.5 GB** ✅ |
| Context Window | 32K (128K with RoPE extension) |
| Reasoning Ability | Excellent (MMLU-Pro, GPQA competitive) |
| Python Coding | Excellent |
| LoRA Compatible | Yes (PEFT fully supported) |
| Weight Editing | Yes (safetensors, standard dense architecture) |
| Quantization | Q2 to Q8, GGUF, 4-bit bitsandbytes |
| License | Apache 2.0 ✅ (fully open) |
| Local Inference | llama.cpp, transformers, vLLM |
| **Verdict** | ✅ **STRONG CANDIDATE — fits hardware with headroom** |

### Qwen2.5-Coder-7B-Instruct
| Property | Value |
|---|---|
| Total Parameters | 7.6B |
| File Size (Q4_K_M) | ~4.68 GB |
| Specialization | Python/code-first training (5.5T code tokens) |
| General Reasoning | Good but less than general Qwen2.5-7B |
| **Verdict** | ✅ **Alternative if pure coding priority** |

### DeepSeek-R1-Distill-Qwen-7B
| Property | Value |
|---|---|
| Total Parameters | 7B |
| File Size (Q4_K_M) | ~4.7 GB |
| Specialization | Reasoning/math distillation from R1 |
| Context Window | 128K |
| LoRA Compatible | Yes |
| License | MIT ✅ |
| **Verdict** | ✅ **Strong for reasoning, slightly weaker on coding** |

### Gemma-2-9B-Instruct (google/gemma-2-9b-it)
| Property | Value |
|---|---|
| Total Parameters | 9.2B |
| File Size (Q4_K_M) | ~5.5 GB |
| VRAM Required | ~7.0–7.8 GB |
| LoRA Compatible | Yes |
| License | Gemma Terms of Service (non-commercial restrictions) |
| **Verdict** | ⚠️ **Near limit, license restrictions for commercial use** |

### Mistral-7B-Instruct-v0.3
| Property | Value |
|---|---|
| Total Parameters | 7.2B |
| File Size (Q4_K_M) | ~4.4 GB |
| VRAM Required | ~5.5–6.0 GB |
| Reasoning | Good but behind Qwen2.5 on modern benchmarks |
| License | Apache 2.0 ✅ |
| **Verdict** | ✅ **Fits hardware, slightly behind Qwen2.5 in quality** |

---

## Benchmark Comparison (8K Context, Q4_K_M, Consumer GPU)

| Model | VRAM (Q4) | HumanEval | MBPP | MMLU | Reasoning | LoRA | License | Fit 8GB? |
|---|---|---|---|---|---|---|---|---|
| GLM-4.7-Flash | ~12–16 GB | High | High | High | Excellent | Yes | Restricted | ❌ No |
| GLM-4-9B-Chat | ~7.5–8 GB | Very Good | Good | Very Good | Very Good | Yes | Restricted | ⚠️ Risky |
| **Qwen2.5-7B-Instruct** | **~5.5–6.5 GB** | **Very Good** | **Very Good** | **Excellent** | **Excellent** | **Yes** | **Apache 2.0** | **✅ Yes** |
| Qwen2.5-Coder-7B | ~5.5 GB | Excellent | Excellent | Good | Good | Yes | Apache 2.0 | ✅ Yes |
| DeepSeek-R1-Distill-7B | ~5.0 GB | Good | Good | Very Good | Excellent | Yes | MIT | ✅ Yes |
| Gemma-2-9B | ~7.5 GB | Good | Good | Very Good | Good | Yes | Restricted | ⚠️ Risky |
| Mistral-7B-v0.3 | ~5.0 GB | Good | Good | Good | Good | Yes | Apache 2.0 | ✅ Yes |

---

## ✅ Final Selection

### Primary Model: **Qwen2.5-7B-Instruct (GGUF Q4_K_M)**
**HuggingFace:** `Qwen/Qwen2.5-7B-Instruct-GGUF`  
**File:** `qwen2.5-7b-instruct-q4_k_m.gguf` (~4.68 GB)  
**Backend:** `llama-cpp-python` with CUDA (ngl=28, full GPU offload)

**Rationale:**
1. **Fits hardware comfortably:** ~5.5–6.5 GB VRAM leaves 1.5–2 GB headroom for KV cache and application overhead
2. **Apache 2.0 license:** No commercial restrictions, fully open for self-improvement research
3. **Dense architecture:** Every tensor is accessible for weight editing — MoE models are significantly harder to edit
4. **Excellent Python coding AND reasoning:** Best all-rounder in the 7B class as of 2025
5. **Strong LoRA support:** Standard transformer blocks, PEFT fully compatible
6. **Large context:** 32K native (extendable), sufficient for self-coding tasks
7. **llama-cpp-python backend:** Python-native, CUDA-accelerated, OpenAI-compatible API, streaming support

### Why Not GLM?
- GLM-4.7-Flash (30B MoE): 16GB VRAM required — hardware cannot support it
- GLM-4-9B: 7.5–8.0 GB VRAM at Q4_K_M is too risky on a 7.93 GB card (< 1 GB headroom causes OOM during KV cache growth)
- GLM-4.5/4.6: Completely out of range (40–100+ GB VRAM)
- **Conclusion:** No GLM variant fits safely within 8GB VRAM. Qwen2.5-7B is the superior choice for this hardware.

### Embedding Model: **nomic-embed-text-v1.5** (GGUF, ~274 MB)
Used for memory vector search. Extremely lightweight.

### No Separate Coding Model
Qwen2.5-7B-Instruct handles both reasoning and coding. Using two models would exceed RAM budget.

---

## Installation Plan

1. Install `llama-cpp-python[cuda]` (CUDA 12.8 build)
2. Download `qwen2.5-7b-instruct-q4_k_m.gguf` from HuggingFace
3. Download `nomic-embed-text-v1.5.f16.gguf` for embeddings
4. Verify model loads and runs inference
5. Benchmark tokens/second

**Expected Performance:**
- Generation speed: ~25–50 tokens/sec (GPU offloaded)
- Context budget: 8K safe, 16K possible
- Load time: ~8–15 seconds

---

*Report auto-generated by Project Nexus Model Research Engine — 2026-11-28*
