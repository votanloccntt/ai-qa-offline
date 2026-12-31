import os
import sys
import time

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

from utils import format_duration

def print_progress_bar(current, total, filename, elapsed, phase="Xử lý"):
    percent = (current / total) * 100 if total > 0 else 100
    bar_len = 30
    filled = int(bar_len * current / total) if total > 0 else bar_len
    bar = '█' * filled + '░' * (bar_len - filled)
    print(f"\r{phase}: |{bar}| {percent:.1f}% ({current}/{total}) - {filename} [{format_duration(elapsed)}]", end='', flush=True)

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

    start_time = time.time()
    print(f"\n=== Bắt đầu xử lý {total_files} file ===")

    for i, input_path in enumerate(files_to_process):
        filename = os.path.basename(input_path)
        file_start = time.time()
        print_progress_bar(i, total_files, filename, start_time, "Chuẩn bị")

        try:
            print_progress_bar(i, total_files, filename, start_time, "OCR đang chạy")
            result = converter.convert(input_path)
            md_output = result.document.export_to_markdown()

            output_path = os.path.join(output_dir, f"{os.path.splitext(filename)[0]}.md")
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(md_output)

            file_time = time.time() - file_start
            print(f"\n✓ Đã lưu: {os.path.basename(output_path)} [{format_duration(file_time)}]")
            print_progress_bar(i + 1, total_files, filename, start_time, "Hoàn thành")

            if progress_callback:
                progress_callback(i + 1, total_files, f"Đang xử lý: {filename}")

        except Exception as e:
            print(f"\n✗ Lỗi khi xử lý {filename}: {e}")

    total_time = time.time() - start_time
    print(f"\n=== Hoàn thành! Tổng thời gian: {format_duration(total_time)} ===")

if __name__ == "__main__":
    parse_documents()
