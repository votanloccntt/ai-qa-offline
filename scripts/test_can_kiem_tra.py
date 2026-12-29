import json
from utils import compute_can_kiem_tra, get_db_connection, normalize_record_keys

DB_PATH = "C:/qa-offline/data/qa_defects.duckdb"

def run_test():
    conn = get_db_connection(DB_PATH)
    conn.execute("DELETE FROM defect_records")

    with open("C:/qa-offline/data/extracted_json/latest_batch.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    for rec in data["records"]:
        can_kiem_tra = compute_can_kiem_tra(rec)
        norm_rec = normalize_record_keys(rec)
        conn.execute("INSERT INTO defect_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
            norm_rec.get("ngay"), norm_rec.get("ca"), norm_rec.get("chuyen"), norm_rec.get("ma_lo"),
            norm_rec.get("ma_loi"), norm_rec.get("ten_loi"), norm_rec.get("so_luong_loi"),
            norm_rec.get("tong_kiem_tra"), norm_rec.get("nghi_ngo_nguyen_nhan"),
            norm_rec.get("nguon_ghi_chu"), can_kiem_tra
        ))

    result = conn.execute("SELECT * FROM defect_records").fetchall()
    print("Bảng defect_records sau khi tải:")
    for r in result:
        print(f"  {r}")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    run_test()