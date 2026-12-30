import os
import sys
# Bắt buộc đặt biến môi trường TRƯỚC KHI import DocumentConverter
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ.pop("DOCLING_ARTIFACTS_PATH", None)
os.environ.pop("DOCLING_MODEL_PATH", None)

from docling.document_converter import DocumentConverter

# Thiết lập encoding cho stdout để in tiếng Việt
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def get_files_to_process(input_dirs):
    files = []
    for s_dir in input_dirs:
        if not os.path.exists(s_dir):
            continue
        for filename in os.listdir(s_dir):
            if filename.endswith((".pdf", ".docx", ".xlsx", ".csv", ".jpg", ".jpeg", ".png", ".tif", ".tiff")):
                files.append(os.path.join(s_dir, filename))
    return files

def parse_documents(progress_callback=None):
    converter = DocumentConverter()
    input_dirs = [os.path.join(BASE_DIR, "data", "raw_reports"), os.path.join(BASE_DIR, "data", "sop_docs")]
    output_dir = os.path.join(BASE_DIR, "data", "markdown_out")
    os.makedirs(output_dir, exist_ok=True)

    files_to_process = get_files_to_process(input_dirs)
    total_files = len(files_to_process)

    for i, input_path in enumerate(files_to_process):
        filename = os.path.basename(input_path)
        print(f"Đang xử lý: {filename}...")
        if progress_callback:
            progress_callback(i + 1, total_files, f"Đang xử lý: {filename}")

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
