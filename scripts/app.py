import os
import sys
import json
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as gg
import requests
import streamlit as st

# Cấu hình trang Streamlit
st.set_page_config(
    page_title="Hệ thống Báo cáo Lỗi Offline (QA/QC)",
    page_icon="🛡️",
    layout="wide"
)

# Đường dẫn dự án
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "qa_defects.duckdb")
RAW_REPORTS_DIR = os.path.join(BASE_DIR, "data", "raw_reports")
SOP_DOCS_DIR = os.path.join(BASE_DIR, "data", "sop_docs")
MARKDOWN_OUT_DIR = os.path.join(BASE_DIR, "data", "markdown_out")
EXTRACTED_JSON_PATH = os.path.join(BASE_DIR, "data", "extracted_json", "latest_batch.json")
OLLAMA_URL = "http://127.0.0.1:11434/api"
LLM_MODEL = "qwen3:4b-q4_K_M"
EMBED_MODEL = "bge-m3:567m"

def get_db_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return duckdb.connect(DB_PATH)

def init_db_tables():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS defect_records (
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
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sop_chunks (
            chunk_id INTEGER PRIMARY KEY,
            source_file VARCHAR,
            section_title VARCHAR,
            content TEXT,
            embedding DOUBLE[]
        )
    """)
    conn.commit()
    conn.close()

init_db_tables()

st.title("🛡️ Hệ thống Báo cáo Lỗi Offline (QA/QC Assistant)")
st.caption("Windows • 100% Python Local • Không Docker • Không Evidence • Ollama 127.0.0.1:11434")

tab1, tab2, tab3 = st.tabs([
    "📤 1. Tải lên & Tiến trình",
    "📊 2. Pareto & Cảnh báo",
    "💬 3. Hỏi đáp AI & SOP"
])

# ==========================================
# TAB 1: TẢI LÊN & TIẾN TRÌNH XỬ LÝ
# ==========================================
with tab1:
    st.header("Upload File & Theo Dõi Tiến Trình")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Biên bản lỗi cuối ca")
        st.caption("(.jpg, .png, .tif, PDF scan, .docx, .xlsx)")
        uploaded_reports = st.file_uploader(
            "Chọn file biên bản lỗi",
            type=["jpg", "jpeg", "png", "tif", "tiff", "pdf", "docx", "xlsx", "csv"],
            accept_multiple_files=True,
            key="reports_uploader"
        )
        if uploaded_reports and st.button("Lưu biên bản & Xử lý (Parse & Ingest)"):
            os.makedirs(RAW_REPORTS_DIR, exist_ok=True)
            saved_count = 0
            for file in uploaded_reports:
                save_path = os.path.join(RAW_REPORTS_DIR, file.name)
                with open(save_path, "wb") as f:
                    f.write(file.getbuffer())
                saved_count += 1
            st.success(f"Đã lưu {saved_count} file vào `data/raw_reports/`")

            # Progress tracking for processing
            progress_bar = st.progress(0)
            status_text = st.empty()
            status_bar = st.empty()

            def update_progress(current, total, message):
                progress_bar.progress(min(current / max(total, 1), 1.0))
                status_text.text(message)

            os.makedirs(RAW_REPORTS_DIR, exist_ok=True)
            status_text.text("📂 Đang lưu file biên bản...")

            import parse_docs
            parse_docs.parse_documents(progress_callback=update_progress)

            # Recreate progress for ingest step
            progress_bar.progress(0.5)
            status_text.text("🤖 Đang gọi ingest_ollama.py để chuẩn hóa JSON và nạp vào DuckDB...")
            import ingest_ollama
            ingest_ollama.process_and_ingest(progress_callback=update_progress)

            progress_bar.progress(1.0)
            status_text.text("🎉 Xử lý trích xuất & Nạp vào DuckDB thành công!")
            status_bar.empty()
            st.success("🎉 Hoàn tất toàn bộ quy trình xử lý biên bản lỗi!")

    with col2:
        st.subheader("Tài liệu SOP / 8D")
        st.caption("(.pdf, .docx, .xlsx)")
        uploaded_sops = st.file_uploader(
            "Chọn file quy trình / SOP / 8D",
            type=["pdf", "docx", "xlsx", "md"],
            accept_multiple_files=True,
            key="sops_uploader"
        )
        if uploaded_sops and st.button("Lưu SOP & Đánh chỉ mục Vector (Index RAG)"):
            os.makedirs(SOP_DOCS_DIR, exist_ok=True)
            saved_count = 0
            for file in uploaded_sops:
                save_path = os.path.join(SOP_DOCS_DIR, file.name)
                with open(save_path, "wb") as f:
                    f.write(file.getbuffer())
                saved_count += 1
            st.success(f"Đã lưu {saved_count} file vào `data/sop_docs/`")

            # Progress tracking for SOP processing
            progress_bar = st.progress(0)
            status_text = st.empty()

            def update_progress_sop(current, total, message):
                progress_bar.progress(min(current / max(total, 1), 1.0))
                status_text.text(message)

            os.makedirs(SOP_DOCS_DIR, exist_ok=True)
            status_text.text("🔍 Đang xử lý tài liệu SOP...")

            import rag_sop
            rag_sop.index_docs(progress_callback=update_progress_sop)

            progress_bar.progress(1.0)
            status_text.text("🎉 Đánh chỉ mục Vector Embedding thành công!")
            st.success("🎉 Hoàn tất đánh chỉ mục SOP!")

    st.markdown("---")
    st.subheader("Xem kết quả Markdown & Extracted JSON gần nhất")
    col_md, col_json = st.columns(2)

    with col_md:
        st.markdown("**File Markdown xuất ra (`data/markdown_out/`)**")
        if os.path.exists(MARKDOWN_OUT_DIR):
            md_files = [f for f in os.listdir(MARKDOWN_OUT_DIR) if f.endswith(".md")]
            if md_files:
                selected_md = st.selectbox("Chọn file Markdown xem trước", md_files)
                if selected_md:
                    with open(os.path.join(MARKDOWN_OUT_DIR, selected_md), "r", encoding="utf-8") as f:
                        st.code(f.read(), language="markdown")
            else:
                st.info("Chưa có file markdown nào.")

    with col_json:
        st.markdown("**File JSON đã chuẩn hóa (`data/extracted_json/latest_batch.json`)**")
        if os.path.exists(EXTRACTED_JSON_PATH):
            with open(EXTRACTED_JSON_PATH, "r", encoding="utf-8") as f:
                st.json(json.load(f))
        else:
            st.info("Chưa có dữ liệu JSON đã trích xuất.")

# ==========================================
# TAB 2: PARETO & CẢNH BÁO
# ==========================================
with tab2:
    st.header("📊 Phân tích Pareto & Bảng Rà Soát Đỏ")

    conn = get_db_connection()
    df_all = conn.execute("SELECT * FROM defect_records").df()
    conn.close()

    if df_all.empty:
        st.warning("Cơ sở dữ liệu DuckDB hiện chưa có bản ghi nào. Vui lòng tải file và chạy xử lý ở Tab 1.")
    else:
        # 1. Bảng rà soát đỏ (can_kiem_tra = True)
        st.subheader("🚨 Bảng rà soát đỏ (Cần kiểm tra lại dữ liệu: can_kiem_tra = True)")
        df_review = df_all[df_all["can_kiem_tra"] == True]
        if not df_review.empty:
            st.error(f"Phát hiện {len(df_review)} bản ghi cần rà soát đặc biệt:")
            st.dataframe(df_review, width='stretch')
        else:
            st.success("Tất cả bản ghi hợp lệ! Không có bản ghi nào cần rà soát đặc biệt.")

        st.markdown("---")

        # 2. Biểu đồ Pareto (can_kiem_tra = False)
        st.subheader("📈 Biểu đồ Pareto Lỗi Sản Xuất (can_kiem_tra = False)")
        df_pareto_base = df_all[df_all["can_kiem_tra"] == False]

        if df_pareto_base.empty:
            st.info("Chưa có dữ liệu lỗi hợp lệ để vẽ biểu đồ Pareto.")
        else:
            pareto_df = df_pareto_base.groupby("ten_loi")["so_luong_loi"].sum().reset_index()
            pareto_df = pareto_df.sort_values(by="so_luong_loi", ascending=False)
            pareto_df["tong_luy_ke"] = pareto_df["so_luong_loi"].cumsum()
            total_defects = pareto_df["so_luong_loi"].sum()
            pareto_df["ty_le_luy_ke"] = (pareto_df["tong_luy_ke"] / total_defects) * 100

            # Vẽ biểu đồ Pareto bằng Plotly (Cột đại diện số lượng, Đường đại diện tỷ lệ %)
            fig = px.bar(
                pareto_df,
                x="ten_loi",
                y="so_luong_loi",
                text="so_luong_loi",
                labels={"ten_loi": "Tên lỗi", "so_luong_loi": "Số lượng lỗi"},
                title="Biểu đồ Pareto Phân Tích Nguyên Nhân Lỗi"
            )

            # Thêm đường lũy kê %
            fig.add_trace(
                gg.Scatter(
                    x=pareto_df["ten_loi"],
                    y=pareto_df["ty_le_luy_ke"],
                    name="Tỷ lệ lũy kế (%)",
                    yaxis="y2",
                    mode="lines+markers",
                    line=dict(color="red", width=2)
                )
            )

            fig.update_layout(
                yaxis2=dict(
                    title="Tỷ lệ lũy kế (%)",
                    overlaying="y",
                    side="right",
                    range=[0, 105]
                ),
                legend=dict(x=0.8, y=1.1)
            )

            st.plotly_chart(fig, width='stretch')

        st.markdown("---")

        # 3. Thống kê & Xuất Excel
        st.subheader("📋 Toàn bộ dữ liệu trong DuckDB & Xuất Excel")
        st.dataframe(df_all, width='stretch')

        # Tạo file Excel để tải về
        excel_path = os.path.join(BASE_DIR, "data", "qa_defects_export.xlsx")
        df_all.to_excel(excel_path, index=False)
        with open(excel_path, "rb") as f:
            st.download_button(
                label="📥 Tải xuống báo cáo Excel (.xlsx)",
                data=f,
                file_name="qa_defects_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

# ==========================================
# TAB 3: HỎI ĐÁP AI & SOP (RAG)
# ==========================================
with tab3:
    st.header("💬 Trợ lý AI Hỏi Đáp Dữ Liệu & Quy Trình SOP")

    chat_type = st.radio(
        "Chọn chế độ truy vấn:",
        ["Chế độ 1: Trích dẫn Quy trình SOP / 8D (RAG)", "Chế độ 2: Thống kê số liệu lỗi (SQL)"],
        horizontal=True
    )

    user_query = st.text_input("Nhập câu hỏi của bạn:", placeholder="Ví dụ: Quy trình xử lý lỗi xước bề mặt như thế nào?")

    if user_query and st.button("Gửi câu hỏi"):
        if "Chế độ 1" in chat_type:
            with st.spinner("Đang tìm kiếm trong tri thức SOP & trả lời qua Qwen3..."):
                try:
                    conn = get_db_connection()
                    res_embed = requests.post(f"{OLLAMA_URL}/embeddings", json={
                        "model": EMBED_MODEL,
                        "prompt": user_query
                    }, timeout=60).json()
                    q_vector = res_embed.get("embedding")

                    if q_vector:
                        search_res = conn.execute("""
                            SELECT content, source_file, section_title, list_cosine_similarity(embedding, ?::DOUBLE[]) as score
                            FROM sop_chunks
                            ORDER BY score DESC
                            LIMIT 3
                        """, [q_vector]).fetchall()

                        if not search_res or search_res[0][3] < 0.25:
                            st.warning("⚠️ Không tìm thấy quy trình SOP / 8D nào liên quan trong dữ liệu hệ thống.")
                        else:
                            context = "\n---\n".join([r[0] for r in search_res])
                            prompt = f"""Bạn là trợ lý QA/QC offline. Dựa vào tài liệu SOP sau đây:
{context}

Trả lời câu hỏi: {user_query}
Yêu cầu: Trả lời ngắn gọn, chính xác bằng tiếng Việt. Trích dẫn đúng quy trình. Nếu không có thông tin, hãy trả lời 'Không tìm thấy thông tin trong SOP'."""

                            response = requests.post(f"{OLLAMA_URL}/generate", json={
                                "model": LLM_MODEL,
                                "prompt": prompt,
                                "stream": False
                            }, timeout=120).json()

                            st.success("### 🤖 Trả lời từ Trợ lý SOP AI:")
                            st.write(response.get("response"))

                            with st.expander("Trích dẫn nguồn SOP tham khảo"):
                                for r in search_res:
                                    st.markdown(f"**Nguồn:** `{r[1]}` | **Mục:** `{r[2]}` | **Độ khớp:** `{round(r[3]*100, 1)}%`")
                                    st.text(r[0])
                    conn.close()
                except Exception as e:
                    st.error(f"Lỗi kết nối Ollama: {e}")
        else:
            with st.spinner("Đang truy vấn thống kê dữ liệu SQL..."):
                try:
                    conn = get_db_connection()
                    prompt_sql = f"""Bạn là chuyên gia DuckDB SQL. Bảng `defect_records` có các cột: ngay, ca, chuyen, ma_lo, ma_loi, ten_loi, so_luong_loi, tong_kiem_tra, nghi_ngo_nguyên_nhan, nguon_ghi_chu, can_kiem_tra.
Hãy chuyển câu hỏi sau thành 1 câu SQL DuckDB hợp lệ (CHỈ TRẢ VỀ SQL, KHÔNG CÓ GIẢI THÍCH):
Câu hỏi: {user_query}"""

                    res_sql = requests.post(f"{OLLAMA_URL}/generate", json={
                        "model": LLM_MODEL,
                        "prompt": prompt_sql,
                        "stream": False
                    }, timeout=60).json()

                    generated_sql = res_sql.get("response", "").strip()
                    if "```sql" in generated_sql:
                        generated_sql = generated_sql.split("```sql")[1].split("```")[0].strip()
                    elif "```" in generated_sql:
                        generated_sql = generated_sql.split("```")[1].split("```")[0].strip()

                    st.info(f"**SQL Generated:** `{generated_sql}`")
                    df_res = conn.execute(generated_sql).df()
                    st.dataframe(df_res, width='stretch')
                    conn.close()
                except Exception as e:
                    st.error(f"Không thể thực thi truy vấn SQL: {e}")