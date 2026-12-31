import os
import sys
import json
import time
import re
import threading
import requests
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, Callable
from utils import compute_can_kiem_tra, get_db_connection, format_duration

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "qwen3:4b-q4_K_M"
OLLAMA_TIMEOUT = 300
MAX_TOKENS = 1500
MAX_WORKERS = 4
INPUT_MD = os.path.join(BASE_DIR, "data", "markdown_out")
INPUT_JSON = os.path.join(BASE_DIR, "data", "extracted_json", "latest_batch.json")
DB_PATH = os.path.join(BASE_DIR, "data", "qa_defects.duckdb")

def generate_json_from_markdown(content: str) -> dict:
    structure_example = '{"records": [{"ngay": "DATE", "ca": "SÁNG/TỐI", "chuyen": "...", "ma_lo": "...", "ma_loi": "ERRxx", "ten_loi": "...", "so_luong_loi": SỐ, "tong_kiem_tra": SỐ, "nghi_ngo_nguyen_nhan": "...", "nguon_ghi_chu": "...", "can_kiem_tra": ĐÚNG/SAI}]}'
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": f"""Hãy chuyển đổi nội dung markdown sau thành JSON hợp lệ với cấu trúc sau:
{structure_example}
 KHÔNG TÍNH TOÁN, KHÔNG LÀM PARETO, CHỈ TRẢ VỀ JSON THUẦN (chỉ bắt đầu bằng {{ và kết thúc bằng }}).
Nội dung: {content}""",
        "format": "json",
        "stream": False,
        "temperature": 0,
        "max_tokens": MAX_TOKENS
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_TIMEOUT)
    response.raise_for_status()
    result = response.json()
    raw_text = result["response"].strip()

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        import re
        match = re.search(r'(\{[\s\S]*\})', raw_text)
        if match:
            return json.loads(match.group(1))
        raise

def normalize_date(ngay: str) -> str:
    clean = re.sub(r'\s+', '-', ngay.strip())
    match = re.match(r'(\d{4})-(\d{2})-(\d{2})', clean)
    return f"{match.group(1)}-{match.group(2)}-{match.group(3)}" if match else "2026-01-01"

def _process_single_file(filename: str) -> dict:
    """Process một file markdown đơn lẻ - dùng cho parallel processing."""
    file_start = time.time()
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Đang xử lý: {filename}")

    with open(os.path.join(INPUT_MD, filename), "r", encoding="utf-8") as f:
        md_content = f.read()

    try:
        print(f"  → Gửi yêu cầu đến Ollama ({OLLAMA_TIMEOUT}s timeout)...")
        result = generate_json_from_markdown(md_content)
        for rec in result.get("records", []):
            rec["can_kiem_tra"] = compute_can_kiem_tra(rec)
        records = result.get("records", [])

        file_time = time.time() - file_start
        print(f"  ✓ Hoàn thành: {len(records)} bản ghi [{format_duration(file_time)}]")
        return {"success": True, "records": records, "filename": filename, "elapsed": file_time}
    except Exception as e:
        print(f"  ✗ Lỗi xử lý file {filename}: {e}")
        return {"success": False, "error": str(e), "filename": filename}

def process_and_ingest(progress_callback: Optional[Callable] = None, use_parallel: bool = True):
    os.makedirs(os.path.dirname(INPUT_JSON), exist_ok=True)

    all_records = []
    files = [f for f in os.listdir(INPUT_MD) if f.endswith(".md")]
    total_files = len(files)

    if total_files == 0:
        print("=== Không có file markdown nào để xử lý ===")
        return {"records": []}

    start_time = time.time()
    print(f"\n=== Bắt đầu ingest {total_files} file {'(song song)' if use_parallel else '(tuần tố)'} ===")

    if use_parallel and total_files > 1:
        completed = 0
        lock = threading.Lock()

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_file = {executor.submit(_process_single_file, f): f for f in files}

            for future in as_completed(future_to_file):
                result = future.result()
                if result["success"]:
                    all_records.extend(result["records"])
                completed += 1
                if progress_callback:
                    with lock:
                        progress_callback(completed, total_files, f"Đã ingesting: {result['filename']}")
    else:
        for i, filename in enumerate(files):
            result = _process_single_file(filename)
            if result["success"]:
                all_records.extend(result["records"])
            if progress_callback:
                progress_callback(i + 1, total_files, f"Đang ingesting: {filename}")

    total_time = time.time() - start_time
    print(f"\n=== Tổng: {len(all_records)} bản ghi, lưu vào {INPUT_JSON} [{format_duration(total_time)}] ===")

    output = {"records": all_records}
    with open(INPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    conn = get_db_connection(DB_PATH)
    conn.execute("DELETE FROM defect_records")
    for rec in all_records:
        ngay = rec.get("ngay")
        if not ngay or not isinstance(ngay, str) or len(ngay.strip()) < 8:
            ngay = "2026-01-01"
        else:
            ngay = normalize_date(ngay)
        conn.execute("""
            INSERT INTO defect_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ngay, rec.get("ca"), rec.get("chuyen"), rec.get("ma_lo"),
            rec.get("ma_loi"), rec.get("ten_loi"), rec.get("so_luong_loi"),
            rec.get("tong_kiem_tra"), rec.get("nghi_ngo_nguyen_nhan"),
            rec.get("nguon_ghi_chu"), rec.get("can_kiem_tra")
        ))
    conn.commit()
    conn.close()
    print(f"Đã xử lý {len(all_records)} bản ghi, lưu vào {INPUT_JSON}")

if __name__ == "__main__":
    process_and_ingest()