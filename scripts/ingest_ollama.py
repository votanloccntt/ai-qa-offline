import os
import json
import requests
from utils import compute_can_kiem_tra, get_db_connection

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "qwen3:4b-q4_K_M"
INPUT_MD = "C:/qa-offline/data/markdown_out"
INPUT_JSON = "C:/qa-offline/data/extracted_json/latest_batch.json"
DB_PATH = "C:/qa-offline/data/qa_defects.duckdb"

def generate_json_from_markdown(content: str) -> dict:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": f"""Hãy chuyển đổi nội dung markdown sau thành JSON hợp lệ với cấu trúc sau:
{{"records": [{"ngay": "DATE", "ca": "SÁNG/TỐI", "chuyen": "...", "ma_lo": "...", "ma_loi": "ERRxx", "ten_loi": "...", "so_luong_loi": SỐ, "tong_kiem_tra": SỐ, "nghi_ngo_nguyen_nhan": "...", "nguon_ghi_chu": "...", "can_kiem_tra": ĐÚNG/SAI}]}},
 KHÔNG TÍNH TOÁN, KHÔNG LÀM PARETO, CHỈ TRẢ VỀ JSON THUẦN.
Nội dung: {content}""",
        "format": "json",
        "temperature": 0,
        "max_tokens": 4000
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=300)
    response.raise_for_status()
    result = response.json()
    return json.loads(result["response"])

def process_and_ingest():
    os.makedirs(os.path.dirname(INPUT_JSON), exist_ok=True)

    all_records = []
    for filename in os.listdir(INPUT_MD):
        if filename.endswith(".md"):
            with open(os.path.join(INPUT_MD, filename), "r", encoding="utf-8") as f:
                md_content = f.read()
            result = generate_json_from_markdown(md_content)
            for rec in result.get("records", []):
                rec["can_kiem_tra"] = compute_can_kiem_tra(rec)
            all_records.extend(result.get("records", []))

    output = {"records": all_records}
    with open(INPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    conn = get_db_connection(DB_PATH)
    conn.execute("DELETE FROM defect_records")
    for rec in all_records:
        conn.execute("""
            INSERT INTO defect_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            rec.get("ngay"), rec.get("ca"), rec.get("chuyen"), rec.get("ma_lo"),
            rec.get("ma_loi"), rec.get("ten_loi"), rec.get("so_luong_loi"),
            rec.get("tong_kiem_tra"), rec.get("nghi_ngo_nguyen_nhan"),
            rec.get("nguon_ghi_chu"), rec.get("can_kiem_tra")
        ))
    conn.commit()
    conn.close()
    print(f"Đã xử lý {len(all_records)} bản ghi, lưu vào {INPUT_JSON}")

if __name__ == "__main__":
    process_and_ingest()