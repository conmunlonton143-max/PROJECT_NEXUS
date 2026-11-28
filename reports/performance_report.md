# PROJECT NEXUS — Performance & Resource Report
**Date:** 2026-11-28  
**Hardware:** Intel Core i7-13650HX | NVIDIA GeForce RTX 5060 Laptop (7.93 GB VRAM) | 15.71 GB RAM

## Resource Budgets
- **Safe Model VRAM Ceiling:** 6.5 GB (leaves ~1.4 GB for Windows DWM + GUI + KV cache)
- **Selected Primary Model:** `Qwen2.5-7B-Instruct` (`Q4_K_M` GGUF, 4.68 GB file size)
- **Embedding Model:** `nomic-embed-text-v1.5` (`F16` GGUF, 0.27 GB)
- **PyTorch CUDA Matrix Check:** Verified operational on `cuda:0` (`sm_120`, CUDA 12.8)
- **GUI Startup Footprint:** Offscreen instantiation + 9 pages verified clean with zero crashes.

> **Note:** Live model weights (`qwen2.5-7b-instruct-q4_k_m.gguf`, 4.68 GB) can be downloaded on demand from the **Models** page in the GUI or via `huggingface_hub` into `D:\PROJECT_NEXUS\models\`.
