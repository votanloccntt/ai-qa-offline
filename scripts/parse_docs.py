import os
import sys
from docling.document_converter import DocumentConverter

# Thiết lập encoding cho stdout để in tiếng Việt
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def parse_documents():
    # artifacts_path đã được set trong biến môi trường DOCLING_ARTIFACTS_PATH

    converter = DocumentConverter()

    # Danh sách thư mục cần quét
    input_dirs = ["C:/qa-offline/data/raw_reports", "C:/qa-offline/data/sop_docs"]
    output_dir = "C:/qa-offline/data/markdown_out"

    os.makedirs(output_dir, exist_ok=True)

    for s_dir in input_dirs:
        if not os.path.exists(s_dir):
            continue
        for filename in os.listdir(s_dir):
            if filename.endswith((".pdf", ".docx", ".xlsx", ".csv")):
                input_path = os.path.join(s_dir, filename)
                print(f"Đang xử lý: {filename}...")

                try:
                    result = converter.convert(input_path)
                    md_output = result.document.export_to_markdown()

                    output_path = os.path.join(output_dir, f"{os.path.splitext(filename)[0]}.md")
                    with open(output_path, "w", encoding="utf-8") as f:
                        f.write(md_output)
                    print(f"Đã lưu: {output_path}")
                except Exception as e:
                    print(f"Lỗi khi xử lý {filename}: {e}")

if __name__ == "__main__":
    parse_documents()
