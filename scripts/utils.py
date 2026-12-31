import duckdb
import os
import re
import time
from datetime import datetime

SCHEMA = """
    ngay DATE,
    ca VARCHAR,
    chuyen VARCHAR,
    ma_lo VARCHAR,
    ma_loi VARCHAR,
    ten_loi VARCHAR,
    so_luong_loi INTEGER,
    tong_kiem_tra INTEGER,
    nghi_ngo_nguyen_nhan VARCHAR,
    nguon_ghi_chu VARCHAR,
    can_kiem_tra BOOLEAN
"""

def format_duration(seconds):
    if seconds < 60:
        return f"{int(seconds)}s"
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins}m{secs}s"

def normalize_record_keys(record: dict) -> dict:
    key_mapping = {
        "ngày": "ngay",
        "chuyến": "chuyen",
        "mã lô": "ma_lo",
        "mã lỗi": "ma_loi",
        "tên lỗi": "ten_loi",
        "số lượng lỗi": "so_luong_loi",
        "tổng kiểm tra": "tong_kiem_tra",
        "nguyên nhân": "nghi_ngo_nguyen_nhan",
        "nguồn ghi chú": "nguon_ghi_chu"
    }
    normalized = {}
    for k, v in record.items():
        lower_k = k.lower() if isinstance(k, str) else k
        normalized_key = key_mapping.get(lower_k, lower_k)
        normalized[normalized_key] = v
    return normalized

def compute_can_kiem_tra(record: dict) -> bool:
    norm_rec = normalize_record_keys(record)

    mandatory_fields = ["ngay", "ca", "chuyen", "tong_kiem_tra"]
    for field in mandatory_fields:
        val = norm_rec.get(field)
        if val is None or (isinstance(val, str) and not val.strip()):
            return True

    ma_lo = norm_rec.get("ma_lo")
    if ma_lo is None or (isinstance(ma_lo, str) and not ma_lo.strip()):
        return True

    try:
        so_luong = int(norm_rec.get("so_luong_loi", 0))
        tong = int(norm_rec.get("tong_kiem_tra", 0))
        if so_luong > tong:
            return True
    except (ValueError, TypeError):
        return True

    return False

def get_db_connection(db_path: str):
    db_dir = os.path.dirname(os.path.abspath(db_path))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = duckdb.connect(db_path)
    conn.execute(f"CREATE TABLE IF NOT EXISTS defect_records ({SCHEMA})")
    return conn

DEFAULT_DATE = "1970-01-01"

def normalize_date(ngay: str) -> str:
    if not ngay:
        raise ValueError("Date is empty or None")
    clean = str(ngay).strip()
    # Normalize all separators (/, -, space) to single hyphens
    clean = re.sub(r'[\s/-]+', '-', clean)
    try:
        dt = datetime.strptime(clean, '%Y-%m-%d')
        return dt.strftime('%Y-%m-%d')
    except ValueError:
        raise ValueError(f"Cannot normalize date: {ngay!r}")