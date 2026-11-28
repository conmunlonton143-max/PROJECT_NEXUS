"""
PROJECT NEXUS — Giao diện Terminal Tiếng Việt (Đơn giản, Dễ dùng)
Chạy: python D:\PROJECT_NEXUS\nexus_cli.py
"""
from __future__ import annotations
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Kích hoạt CUDA DLL từ PyTorch nếu có
try:
    import torch
    _torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
    if os.path.isdir(_torch_lib) and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(_torch_lib)
except Exception:
    pass

from core.nexus_context import get_nexus_context
from core.antigravity_bridge import start_bridge_server
from memory.memory_manager import MemoryType


def _in_tieu_de(ctx):
    os.system("cls" if os.name == "nt" else "clear")
    st = ctx.inference_engine.status()
    model_txt = st["model"] if st["loaded"] else "Chưa load model"
    print("=" * 62)
    print("   PROJECT NEXUS — PHÒNG LAB AI TỰ TIẾN HÓA (TERMINAL)")
    print("=" * 62)
    print(f"   Model hiện tại : {model_txt}")
    print(f"   Antigravity API: http://127.0.0.1:{ctx.settings.get('antigravity_bridge_port', 8765)}")
    print("-" * 62)


def _dam_bao_da_load_model(ctx) -> bool:
    if ctx.inference_engine.is_loaded:
        return True
    installed = ctx.model_manager.installed_models()
    if not installed:
        print("\n[!] Chưa có model nào được tải trong D:\\PROJECT_NEXUS\\models.")
        print("    Đang tải Qwen2.5-7B-Instruct (Q4_K_M, ~4.68 GB)...")
        ok = ctx.model_manager.download_model(
            "qwen2.5-7b-instruct-q4_k_m",
            progress_callback=lambda msg, pct: print(f"    [{pct*100:.0f}%] {msg}"),
        )
        if not ok:
            print("[X] Tải model thất bại.")
            return False
        installed = ctx.model_manager.installed_models()

    target = installed[0]
    print(f"\n[*] Đang nạp model '{target.name}'...")
    ok = ctx.inference_engine.load_model(
        target.path,
        progress_callback=lambda msg: print(f"    {msg}"),
    )
    if ok:
        print("[✓] Nạp model thành công!")
    else:
        print("[X] Không thể nạp model.")
    return ok


def muc_1_chat(ctx):
    if not _dam_bao_da_load_model(ctx):
        input("\nNhấn Enter để quay lại menu...")
        return
    if not ctx.conversation_manager.active_id:
        ctx.conversation_manager.new_conversation("terminal")

    print("\n--- CHAT VỚI AI LOCAL (Gõ 'thoat' để về Menu, 'moi' để tạo chat mới) ---")
    while True:
        try:
            prompt = input("\nBạn > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not prompt:
            continue
        if prompt.lower() in ("thoat", "exit", "quit", "q"):
            break
        if prompt.lower() in ("moi", "new"):
            ctx.conversation_manager.new_conversation()
            print("[✓] Đã tạo cuộc trò chuyện mới.")
            continue
        if prompt.lower().startswith("/web "):
            from core.web_search import WebSearchEngine
            q = prompt[5:].strip()
            print("[🌐] Đang tra mạng...", flush=True)
            web_ctx = WebSearchEngine().format_context(q, max_results=4)
            prompt = f"{web_ctx}\n\nDựa trên kết quả tra mạng trên (kèm link nguồn), hãy trả lời bằng tiếng Việt: {q}"

        print("NEXUS > ", end="", flush=True)
        for chunk in ctx.conversation_manager.chat_stream(prompt):
            print(chunk, end="", flush=True)
        print()
        s = ctx.conversation_manager.get_stats()
        print(f"   [Tốc độ: {s['tokens_per_second']} tok/s | Ngữ cảnh: {s['context_utilization']}%]")


def muc_2_phan_cung(ctx):
    rep = ctx.hardware_detector.detect_all()
    snap = ctx.resource_manager.snapshot()
    print("\n--- THÔNG SỐ PHẦN CỨNG & TÀI NGUYÊN ---")
    print(f"• CPU : {rep.cpu.name} ({rep.cpu.physical_cores} nhân / {rep.cpu.logical_cores} luồng) — Đang dùng: {snap.cpu_percent:.0f}%")
    print(f"• GPU : {rep.gpu.name} | VRAM: {rep.gpu.total_vram_gb:.2f} GB | CUDA: {'Có' if rep.gpu.cuda_available else 'Không'}")
    print(f"• RAM : Đang dùng {snap.ram_used_gb:.1f} / {snap.ram_total_gb:.1f} GB (Còn trống: {snap.ram_available_gb:.1f} GB)")
    print(f"• Ổ D : Còn trống {[d.free_gb for d in rep.drives if d.letter.startswith('D')][0] if any(d.letter.startswith('D') for d in rep.drives) else '?'} GB")
    input("\nNhấn Enter để quay lại menu...")


def muc_3_sandbox(ctx):
    print("\n--- CHẠY THỬ CODE PYTHON AN TOÀN (SANDBOX) & CHẨN ĐOÁN ---")
    print("Nhập 1 dòng lệnh Python (hoặc để trống để chạy thử test mặc định):")
    code = input("Code > ").strip()
    if not code:
        code = "print('Xin chào từ Sandbox! 2 + 2 =', 2 + 2)"
    res = ctx.execution_manager.execute(code, timeout=10)
    if res.was_blocked:
        print(f"[BỊ CHẶN] {res.block_reason}")
    else:
        print(f"[Mã thoát: {res.returncode} | Thời gian: {res.duration_sec}s]")
        if res.stdout:
            print("Kết quả:\n" + res.stdout.strip())
        if res.stderr:
            print("Lỗi:\n" + res.stderr.strip())
            diag = ctx.diagnosis_engine.diagnose("Chạy code Python", f"```python\n{code}\n```", run_code=False)
            print(f"Chẩn đoán: [{diag.error_category}] {diag.correction_proposal}")
    input("\nNhấn Enter để quay lại menu...")


def muc_4_benchmark(ctx):
    if not _dam_bao_da_load_model(ctx):
        input("\nNhấn Enter để quay lại menu...")
        return
    print("\n[*] Đang chạy Benchmark đánh giá model (tập test độc lập)...")
    res = ctx.benchmark_engine.run_full(
        ctx.inference_engine.model_name,
        split="test",
        progress_callback=lambda msg, pct: print(f"    [{pct*100:.0f}%] {msg}"),
    )
    print(f"\n[✓] Hoàn tất! Điểm tổng: {res.overall_score*100:.1f}% ({res.passed_tasks}/{res.total_tasks} câu đạt)")
    print(f"    • Python: {res.python_programming*100:.0f}% | Logic: {res.logic_reasoning*100:.0f}% | Toán: {res.mathematics*100:.0f}%")
    print(f"    • Tốc độ trung bình: {res.avg_tps:.1f} tok/s | Thời gian: {res.duration_sec:.1f}s")
    input("\nNhấn Enter để quay lại menu...")


def muc_5_bo_nho(ctx):
    print("\n--- TRUNG TÂM TRÍ NHỚ (MEMORY) ---")
    stats = ctx.memory_manager.stats()
    print(f"Tổng số mục nhớ: {stats['total']} | Chi tiết: {stats['by_type']}")
    print("1. Tìm kiếm trí nhớ")
    print("2. Lưu thêm ghi nhớ mới")
    print("0. Quay lại")
    ch = input("Chọn > ").strip()
    if ch == "1":
        q = input("Từ khóa tìm kiếm > ").strip()
        hits = ctx.memory_manager.search(q, limit=10)
        for h in hits:
            print(f"  - [{h.type}] ({h.key}): {h.content[:100]}")
        if not hits:
            print("  (Không tìm thấy kết quả)")
    elif ch == "2":
        key = input("Tên gợi nhớ (Key) > ").strip()
        val = input("Nội dung cần nhớ > ").strip()
        if val:
            ctx.memory_manager.store(val, MemoryType.LONG_TERM, key=key, importance=0.8)
            print("[✓] Đã lưu vào trí nhớ dài hạn.")
    input("\nNhấn Enter để quay lại menu...")


def muc_6_tien_hoa(ctx):
    print("\n--- VÒNG LẶP TỰ TIẾN HÓA (OBSERVE → DIAGNOSE → PROPOSE) ---")
    records = [vars(r) for r in ctx.diagnosis_engine.records]
    obs = ctx.evolution_engine.observe(records)
    diag = ctx.evolution_engine.diagnose(obs)
    print(f"• Số lỗi đã ghi nhận : {len(records)}")
    print(f"• Cơ hội cải thiện   : {obs.get('opportunity') or 'Chưa phát hiện lỗi lặp lại'}")
    if diag.get("viable"):
        exp = ctx.evolution_engine.propose(diag)
        print(f"[✓] Đã đề xuất thí nghiệm mới: {exp.id} — {exp.description}")
    else:
        print(f"[i] Trạng thái ổn định: {diag.get('reason')}")
    input("\nNhấn Enter để quay lại menu...")


def muc_7_gui():
    print("\n[*] Đang mở giao diện đồ họa PySide6...")
    from app.main import launch
    launch()


def main():
    ctx = get_nexus_context()
    try:
        start_bridge_server(port=ctx.settings.get("antigravity_bridge_port", 8765), background=True)
    except OSError:
        pass

    while True:
        _in_tieu_de(ctx)
        print("  1. Chat với AI Local (Qwen2.5-7B)")
        print("  2. Kiểm tra Phần cứng & RAM/GPU")
        print("  3. Chạy thử Code an toàn (Sandbox) & Bắt lỗi")
        print("  4. Chạy Benchmark đánh giá Model")
        print("  5. Xem & Lưu Trí nhớ (Memory)")
        print("  6. Chạy Tự tiến hóa (Observe → Diagnose → Propose)")
        print("  7. Mở Giao diện Đồ họa (GUI)")
        print("  8. Tra mạng nhanh (Web Search)")
        print("  0. Thoát")
        print("=" * 62)

        try:
            chon = input("Nhập số bạn muốn chọn > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nTạm biệt!")
            break

        if chon == "1":
            muc_1_chat(ctx)
        elif chon == "2":
            muc_2_phan_cung(ctx)
        elif chon == "3":
            muc_3_sandbox(ctx)
        elif chon == "4":
            muc_4_benchmark(ctx)
        elif chon == "5":
            muc_5_bo_nho(ctx)
        elif chon == "6":
            muc_6_tien_hoa(ctx)
        elif chon == "7":
            muc_7_gui()
        elif chon == "8":
            from core.web_search import WebSearchEngine
            q = input("\nNhập từ khóa cần tra mạng > ").strip()
            if q:
                print(WebSearchEngine().format_context(q, max_results=5))
            input("\nNhấn Enter để quay lại menu...")
        elif chon == "0":
            print("Tạm biệt!")
            break


if __name__ == "__main__":
    main()
