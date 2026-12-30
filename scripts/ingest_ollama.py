import os
import json
import requests
from utils import compute_can_kiem_tra, get_db_connection

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "qwen3:4b-q4_K_M"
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
        "max_tokens": 4000
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=300)
    response.raise_for_status()
    result = response.json()
    raw_text = result["response"].strip()

    # Extract JSON string if wrapped in markdown code blocks or extra text
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        import re
        match = re.search(r'(\{[\s\S]*\})', raw_text)
        if match:
            return json.loads(match.group(1))
        raise

def process_and_ingest(progress_callback=None):
    os.makedirs(os.path.dirname(INPUT_JSON), exist_ok=True)

    all_records = []
    files = [f for f in os.listdir(INPUT_MD) if f.endswith(".md")]
    total_files = len(files)

    for i, filename in enumerate(files):
        with open(os.path.join(INPUT_MD, filename), "r", encoding="utf-8") as f:
            md_content = f.read()

        try:
            result = generate_json_from_markdown(md_content)
            for rec in result.get("records", []):
                rec["can_kiem_tra"] = compute_can_kiem_tra(rec)
            all_records.extend(result.get("records", []))
        except Exception as e:
            print(f"Lỗi xử lý file {filename}: {e}")

        if progress_callback:
            progress_callback(i + 1, total_files, f"Đang ingesting: {filename}")

    output = {"records": all_records}
    with open(INPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    conn = get_db_connection(DB_PATH)
    conn.execute("DELETE FROM defect_records")
    for rec in all_records:
        ngay = rec.get("ngay")
        if not ngay or not isinstance(ngay, str) or len(ngay.strip()) < 8:
            ngay = "2026-01-01"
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