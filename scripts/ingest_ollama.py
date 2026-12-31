import os
import sys
import json
import time
import re
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, Callable
from utils import compute_can_kiem_tra, get_db_connection, format_duration, normalize_date, DEFAULT_DATE

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MAX_WORKERS = 8 # Tăng số workers để tận dụng CPU
INPUT_MD = os.path.join(BASE_DIR, "data", "markdown_out")
INPUT_JSON = os.path.join(BASE_DIR, "data", "extracted_json", "latest_batch.json")
DB_PATH = os.path.join(BASE_DIR, "data", "qa_defects.duckdb")

CORRECTION_MAP = {
    "sàn xut": "sản xuất",
    "Ngày lp": "Ngày lập",
    "Chuyèn": "Chuyển",
    "sàn phm": "sản phẩm",
    "Dao ct": "Dao cắt",
    "H đuòng hàn": "Hở đường hàn",
    "Nhit hàn tháp": "Nhiệt hàn thấp",
    "Lch kích thuóc": "Lệch kích thước",
    "Nhǎn nhãn bao bi": "Nhăn nhãn bao bì",
    "Con lăn ép lch": "Con lăn ép lệch",
    "Tô trưng sn xut": "Tổ trưởng sản xuất",
    "xác nhn": "xác nhận",
    "Cr chn lồng": "Cơ chân lồng",
    "NgÃy lp": "Ngày lập",
    "XÆ°á»›c bá» máº·t vá»": "Xước bề mặt vỏ",
    "BÃ ng táº£i dÃ­nh bá»¥i": "Băng tải dính bụi",
    "Lá»‡ch mÃ u in": "Lệch màu in",
    "Má»±c in sáº¯p háº¿t": "Mực in sắp hết",
    "Bavia mÃ©p nhá»±a": "Bavia mép nhựa",
    "KhuÃ´n Ã©p bá»‹ rÆ¡": "Khuôn ép bị rơ",
    "Lá»‰ng náº¯p Ä‘áº­y": "Lỏng nắp đậy",
    "Lá»±c siáº¿t chÆ°a Ä‘á»§": "Lực siết chưa đủ",
    "Xuốc bè mt vỏ": "Xước bề mặt vỏ",
    "Mc in sp ht": "Mực in sắp hết",
    "Khuôn ép bi ro": "Khuôn ép bị rơ",
    "Lc sit chura np": "Lực siết chưa đủ",
    "Xuóc bè mt vò": "Xước bề mặt vỏ",
    "Băng tài dính bui": "Băng tải dính bụi",
    "Lch màu in": "Lệch màu in",
    "Lch": "Lệch",
    "nha": "nhựa",
    "np": "nước"
}

# Compile regex một lần duy nhất để tối ưu tốc độ
CORRECTION_PATTERN = re.compile("|".join(re.escape(k) for k in CORRECTION_MAP.keys()))

def correct_text(text: str) -> str:
    """Apply OCR corrections to Vietnamese text."""
    return CORRECTION_PATTERN.sub(lambda m: CORRECTION_MAP[m.group(0)], text)

def parse_markdown_table(file_path: str) -> dict:
    records = []
    # Đọc file theo dòng thay vì đọc toàn bộ
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith('|') and 'ngay' not in line.lower() and '---' not in line:
                parts = [correct_text(p.strip()) for p in line.split('|')]
                if len(parts) < 10:
                    continue
                try:
                    records.append({
                        "ngay": parts[1],
                        "ca": parts[2],
                        "chuyen": parts[3],
                        "ma_lo": parts[4],
                        "ma_loi": parts[5],
                        "ten_loi": parts[6],
                        "so_luong_loi": int(parts[7].replace(',', '')) if parts[7].replace(',', '').isdigit() else 0,
                        "tong_kiem_tra": int(parts[8].replace(',', '')) if parts[8].replace(',', '').isdigit() else 0,
                        "nghi_ngo_nguyen_nhan": parts[9],
                        "nguon_ghi_chu": "",
                        "can_kiem_tra": False
                    })
                except (ValueError, IndexError):
                    continue
    return {"records": records}

def _process_single_file(filename: str) -> dict:
    """Process một file markdown đơn lẻ - dùng cho parallel processing."""
    file_start = time.time()
    file_path = os.path.join(INPUT_MD, filename)
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Đang xử lý: {filename}")

    try:
        # Truyền đường dẫn file vào hàm parse
        result = parse_markdown_table(file_path)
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
            ngay = DEFAULT_DATE
        else:
            try:
                ngay = normalize_date(ngay)
            except ValueError as e:
                print(f"Warning: {e}, defaulting to {DEFAULT_DATE}")
                ngay = DEFAULT_DATE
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
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    process_and_ingest()
