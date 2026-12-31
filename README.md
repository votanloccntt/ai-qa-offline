# 🛡️ AI-Powered Offline QA/QC & SOP Assistant (QA-Offline)

<p align="center">
  <b>Hệ thống Trợ lý Thông minh Hỗ trợ Quản lý Chất lượng (QA/QC) & Tra cứu Quy trình SOP</b><br>
  <i>Chạy hoàn toàn Offline (Local AI) bảo mật tuyệt đối bằng Streamlit, DuckDB, và Ollama.</i>
</p>

---

## 🎬 Video Giới Thiệu Hệ Thống (Demo)

<p align="center">
  <img src="docs/videos/demo.gif" alt="Demo QA-Offline Assistant" width="100%" />
</p>

> 💡 *File video đầy đủ độ phân giải cao 1080p kèm âm thanh có sẵn tại: [docs/videos/tro_ly_qaqc_offline_full_1920x1080.mp4](docs/videos/tro_ly_qaqc_offline_full_1920x1080.mp4)*

---

## ✨ Tính Năng Nổi Bật

- 🔒 **100% Offline & Bảo Mật:** Không gửi dữ liệu ra ngoài Internet, chạy cục bộ trên phần cứng của nhà máy/doanh nghiệp.
- 📂 **Tự Động Bóc Tách Dữ Liệu:** Đọc và xử lý biên bản lỗi từ hình ảnh (`.jpg`, `.png`), tài liệu (`.pdf`, `.docx`, `.xlsx`) bằng mô hình cục bộ.
- 📊 **Phân Tích Pareto & Bảng Rà Soát Đỏ:** Tự động thống kê nguyên nhân lỗi, khoanh vùng bản ghi nghi vấn cần kiểm tra (`can_kiem_tra = True`) và vẽ biểu đồ Pareto chuẩn 80/20.
- 🤖 **Trợ Lý AI Đa Chế Độ (RAG & Text-to-SQL):**
  - **Chế độ 1 (RAG):** Tra cứu thông minh quy trình SOP / 8D, trích dẫn nguồn kèm độ khớp cosine similarity.
  - **Chế độ 2 (SQL):** Tự động chuyển đổi câu hỏi tiếng Việt thành câu lệnh DuckDB SQL, thực thi và trả về bảng dữ liệu trực quan.

---

## 📸 Giao Diện & Quy Trình Hoạt Động (Showcase)

### 1. Tải lên Dữ liệu & Xử lý (Setup)
Tải lên các biên bản lỗi sản xuất và tài liệu quy trình SOP / 8D. Hệ thống tự động bóc tách dữ liệu và index vector.
![Bước 1: Tải lên dữ liệu](docs/images/step1_setup.jpg)

### 2. Phân tích Pareto & Bảng Rà Soát Đỏ (Analysis)
Tự động thống kê, phát hiện các bản ghi nghi vấn cần kiểm tra (`can_kiem_tra = True`), vẽ biểu đồ Pareto trực quan và xuất báo cáo Excel (`.xlsx`).
![Phân tích Pareto và Bảng Rà Soát Đỏ](docs/images/step2_analysis_pareto.jpg)
![Bước 2: Phân tích & Báo cáo](docs/images/step2_analysis.jpg)

### 3. Trợ lý AI Hỏi Đáp Dữ Liệu & Quy Trình SOP (AI Assistant)
Giao diện chat thông minh tích hợp ngay khung nhập liệu (`st.bottom`) với 2 chế độ linh hoạt:
- **Chế độ 1 (RAG):** Trích dẫn quy trình SOP / 8D chính xác kèm độ khớp cosine similarity.
  ![Kết quả truy vấn RAG](docs/images/step3_rag_result.jpg)
- **Chế độ 2 (SQL):** Tự động chuyển câu hỏi tiếng Việt thành câu lệnh DuckDB SQL, thực thi và hiển thị bảng dữ liệu.
  ![Kết quả truy vấn SQL](docs/images/step3_sql_result.jpg)

---

## 🚀 Hướng Dẫn Cài Đặt & Chạy Ứng Dụng

1. **Clone repository và cài đặt môi trường:**
   ```powershell
   python -m venv venv
   ./venv/Scripts/Activate.ps1
   pip install -r requirements.txt
   ```

2. **Khởi động Ollama (Offline LLM & Embeddings):**
   Đảm bảo Ollama đang chạy trên máy với các model:
   - `qwen3:4b-q4_K_M` (hoặc model LLM tương đương)
   - `bge-m3:567m` (cho embedding vector)

3. **Khởi chạy ứng dụng Streamlit:**
   ```powershell
   streamlit run scripts/app.py
   ```

---

## 🛠️ Công Nghệ Sử Dụng
- **Frontend & UI:** Streamlit (`st.pills`, `st.bottom`, `st.chat_input`)
- **Database & Storage:** DuckDB (Lưu trữ và truy vấn cấu trúc hiệu năng cao)
- **Local AI & RAG:** Ollama (`qwen3:4b`, `bge-m3`), Vector Embeddings
- **Data Analysis & Viz:** Pandas, Plotly (Biểu đồ Pareto), OpenPyXL

---
🤖 Generated with [Claude Code](https://claude.com/claude-code)
