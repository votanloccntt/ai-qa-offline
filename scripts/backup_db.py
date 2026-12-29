import os
import shutil
from datetime import datetime

DB_PATH = "C:/qa-offline/data/qa_defects.duckdb"
BACKUP_DIR = "C:/qa-offline/data/backups"

def backup_database():
    if not os.path.exists(DB_PATH):
        print(f"Lỗi: Không tìm thấy database tại {DB_PATH}")
        return

    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"qa_defects_{timestamp}.duckdb")

    shutil.copy2(DB_PATH, backup_path)
    print(f"Đã sao lưu thành công database tới: {backup_path}")

if __name__ == "__main__":
    backup_database()
