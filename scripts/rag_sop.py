import os
import sys
import argparse
import requests
import duckdb

sys.stdout.reconfigure(encoding='utf-8')
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils import get_db_connection

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.environ.get("QA_DB_PATH", os.path.join(BASE_DIR, "data", "qa_defects.duckdb"))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "bge-m3:567m")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3:4b-q4_K_M")

def init_sop_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sop_chunks (
            chunk_id INTEGER PRIMARY KEY,
            source_file VARCHAR,
            section_title VARCHAR,
            content TEXT,
            embedding DOUBLE[]
        )
    """)

def get_embedding(text):
    try:
        res = requests.post(f"{OLLAMA_URL}/embeddings", json={
            "model": EMBED_MODEL,
            "prompt": text
        }, timeout=120)
        res.raise_for_status()
        return res.json()["embedding"]
    except requests.RequestException as e:
        raise RuntimeError(f"Ollama embedding failed: {e}") from e

def index_docs(progress_callback=None):
    conn = get_db_connection(DB_PATH)
    init_sop_table(conn)

    docs_dir = os.path.join(BASE_DIR, "data", "sop_docs")
    chunk_id = 0

    # Xóa cũ để re-index cho sạch
    conn.execute("DELETE FROM sop_chunks")

    files = [f for f in os.listdir(docs_dir) if f.endswith(".md")]
    total_files = len(files)

    for i, filename in enumerate(files):
        path = os.path.join(docs_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        # Chunking đơn giản theo tiêu đề (Markdown)
        sections = content.split("\n#")
        for sec in sections:
            if not sec.strip(): continue

            title = sec.split("\n")[0].strip("# ")
            body = sec.strip()

            print(f"Indexing {filename} -> {title}...")
            vector = get_embedding(body)

            conn.execute(
                "INSERT INTO sop_chunks VALUES (?, ?, ?, ?, ?)",
                (chunk_id, filename, title, body, vector)
            )
            chunk_id += 1

        if progress_callback:
            progress_callback(i + 1, total_files, f"Đang xử lý SOP: {filename}")

    count = conn.execute("SELECT COUNT(*) FROM sop_chunks").fetchone()[0]
    conn.commit()
    conn.close()
    print(f"Hoàn thành! Đã nạp {count} chunks vào DuckDB.")

def ask_question(question):
    conn = get_db_connection(DB_PATH)

    try:
        # 1. Embed câu hỏi
        q_vector = get_embedding(question)

        # 2. Vector search (Cosine Similarity)
        res = conn.execute("""
            SELECT content, list_cosine_similarity(embedding, ?::DOUBLE[]) as score
            FROM sop_chunks
            ORDER BY score DESC
            LIMIT 3
        """, [q_vector]).fetchall()

        if not res or res[0][1] < 0.3:
            print("Không tìm thấy thông tin liên quan trong SOP.")
            return

        context = "\n---\n".join([r[0] for r in res])

        # 3. LLM Generation
        prompt = f"""Bạn là trợ lý AI offline. Dựa vào thông tin SOP sau đây:
{context}

Hãy trả lời câu hỏi: {question}
Trả lời ngắn gọn, chính xác bằng tiếng Việt. Nếu không có trong context, hãy nói không biết.
"""

        response = requests.post(f"{OLLAMA_URL}/generate", json={
            "model": LLM_MODEL,
            "prompt": prompt,
            "stream": False
        }, timeout=120)
        response.raise_for_status()
        print("\n[Trả lời]:", response.json()["response"])
    except requests.RequestException as e:
        print(f"Lỗi gọi LLM: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", action="store_true")
    parser.add_argument("--ask", type=str)
    args = parser.parse_args()

    if args.index:
        index_docs()
    elif args.ask:
        ask_question(args.ask)
    else:
        parser.print_help()
