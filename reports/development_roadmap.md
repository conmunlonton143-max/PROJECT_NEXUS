# PROJECT NEXUS — Kế Hoạch Phát Triển Mô Hình & Nâng Cấp Tra Mạng
**Ngày lập:** 2026-11-29  
**Model nền tảng:** `Qwen2.5-7B-Instruct-Q4_K_M.gguf` (Benchmark hiện tại: **95.0%**)

---

## Giai đoạn 1: Tra Mạng & Tìm Kiếm Thời Gian Thực (Web Search + RAG)
**Mục tiêu:** Cho phép mô hình tự tìm kiếm thông tin mới nhất trên Internet thay vì chỉ dựa vào dữ liệu huấn luyện cũ.
- **Module mới:** `core/web_search.py`
  - Tìm kiếm web không cần API key trả phí (hỗ trợ `ddgs` / DuckDuckGo Search + `httpx` / `BeautifulSoup` đọc nội dung trang).
  - **Tối ưu token:** Chỉ trích xuất đoạn văn bản chính (bỏ HTML/quảng cáo), giới hạn tối đa ~600–800 tokens/nguồn trước khi đưa vào `ContextManager`.
  - **Chống bịa đặt (Anti-Hallucination):** Bắt buộc đính kèm URL nguồn vào câu trả lời và lưu kết quả hữu ích vào `MemoryManager`.
- **Tích hợp giao diện:**
  - Nút bật/tắt **🌐 Web Search** trong tab **AI Chat** và tùy chọn `Tìm trên mạng` trong `nexus_cli.py`.
  - Endpoint `POST /nexus/search` trên Antigravity Bridge (`8765`).

---

## Giai đoạn 2: Mở Khóa Tốc Độ GPU RTX 5060 (3.1 tok/s → 35–50 tok/s)
**Mục tiêu:** Giải quyết nút thắt CPU AVX2 hiện tại để model chạy 100% trên 8GB VRAM.
- Tích hợp backend **`llama-server.exe` (CUDA 12.4/12.8 bản AVX2 chính thức)** hoặc **Ollama** vào `core/inference_engine.py`.
- Giảm tải CPU & RAM hệ thống (giữ RAM trống > 8 GB, nhiệt độ laptop mát hơn khi chạy lâu).

---

## Giai đoạn 3: Tự Tiến Hóa Chuyên Sâu Bằng LoRA & Dataset Thực Tế
**Mục tiêu:** Nâng chất lượng lập trình Python, sửa lỗi và suy luận của model mà không làm phình bộ nhớ.
1. **Tạo bộ dữ liệu chuẩn (Train / Val / Test tách biệt):**
   - Thu thập các cặp `(lỗi → bản sửa đạt pytest)` từ `error_database.db` và `CodeLab`.
   - Bổ sung bài toán suy luận & code Python trung bình/khó.
2. **Huấn luyện LoRA trên RTX 5060 (`evolution/lora_manager.py`):**
   - Dùng PyTorch 2.11+cu128 + PEFT (`r=16`, `lora_alpha=32`, 4-bit QLoRA) trên bản HuggingFace/Safetensors khi cần fine-tune.
3. **Kiểm định khắt khe (`benchmark/benchmark_engine.py`):**
   - Chỉ chấp nhận (`ACCEPT`) adapter/checkpoint mới nếu điểm tổng tăng mà **không có nhóm nào bị tụt > 5%**.

---

## Giai đoạn 4: Tự Động Hóa Hàng Đợi Nhiệm Vụ Từ Xa (Mobile ↔ PC ↔ Antigravity)
**Mục tiêu:** Giao việc từ iPhone (`/mobile`) để hệ thống ở nhà tự xử lý và báo kết quả.
- Thêm worker chạy nền đọc hàng đợi `/nexus/tasks` từ SQLite `short_term`.
- Tự phân loại tác vụ:
  - **Tác vụ nhẹ / tra mạng / giải thích:** `Qwen2.5-7B` + Web Search tự trả lời và lưu kết quả để iPhone xem lại.
  - **Tác vụ code / kiểm thử:** Chạy trong `Sandbox` + `SelfDiagnosis`, lưu diff/kết quả chờ duyệt hoặc phối hợp với Antigravity.

---

## Thứ tự triển khai đề xuất
1. **Bước 1:** Cài đặt và nối `core/web_search.py` vào Chat, Terminal CLI & Bridge.
2. **Bước 2:** Kiểm thử thực tế tra mạng + chấm lại `BenchmarkEngine` + `pytest`.
3. **Bước 3:** Nâng cấp GPU backend (`llama-server` CUDA / Ollama) để tăng tốc gấp 10 lần.
4. **Bước 4:** Chạy chu trình LoRA + Mobile Task Worker tự động.
