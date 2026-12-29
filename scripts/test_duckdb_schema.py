import os
from utils import get_db_connection

DB_PATH = "C:/qa-offline/data/qa_defects.duckdb"

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = get_db_connection(DB_PATH)

result = conn.execute("""
    SELECT column_name, data_type
    FROM information_schema.columns
    WHERE table_name = 'defect_records'
""").fetchall()

print("Schema DuckDB (11 cột):")
for col in result:
    print(f"  {col[0]}: {col[1]}")

print(f"\nTổng cột: {len(result)}")

conn.close()