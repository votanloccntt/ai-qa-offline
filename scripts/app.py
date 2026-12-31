import os
import sys
import json
import time
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as gg
import requests
import streamlit as st
from utils import format_duration, get_db_connection

sys.stdout.reconfigure(encoding='utf-8')

st.set_page_config(layout="wide")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "qa_defects.duckdb")
RAW_REPORTS_DIR = os.path.join(BASE_DIR, "data", "raw_reports")
SOP_DOCS_DIR = os.path.join(BASE_DIR, "data", "sop_docs")
MARKDOWN_OUT_DIR = os.path.join(BASE_DIR, "data", "markdown_out")
EXTRACTED_JSON_PATH = os.path.join(BASE_DIR, "data", "extracted_json", "latest_batch.json")
OLLAMA_URL = "http://127.0.0.1:11434/api"
LLM_MODEL = "qwen3:4b-q4_K_M"
EMBED_MODEL = "bge-m3:567m"
OLLAMA_TIMEOUT = 300

def init_db_tables():
    conn = get_db_connection(DB_PATH)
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

# Khởi tạo session state
if "uploaded_reports" not in st.session_state:
    st.session_state.uploaded_reports = []
if "uploaded_sops" not in st.session_state:
    st.session_state.uploaded_sops = []
if "reports_processed" not in st.session_state:
    st.session_state.reports_processed = False
if "sops_indexed" not in st.session_state:
    st.session_state.sops_indexed = False
if "is_processing_reports" not in st.session_state:
    st.session_state.is_processing_reports = False
if "is_processing_sops" not in st.session_state:
    st.session_state.is_processing_sops = False
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

# Sidebar Navigation
st.sidebar.title("Hướng dẫn quy trình")
step = st.sidebar.radio(
    "Chọn bước thực hiện:",
    ["1. Tải lên & Xử lý (Setup)", "2. Phân tích & Báo cáo (Analysis)", "3. Trợ lý AI (QA/SOP)"],
    index=0
)

# ==========================================
# STEP 1: TẢI LÊN & TIẾN TRÌNH XỬ LÝ
# ==========================================
if step == "1. Tải lên & Xử lý (Setup)":
    st.header("Bước 1: Tải lên dữ liệu")
    st.info("Bắt đầu bằng cách tải lên các biên bản lỗi hoặc tài liệu SOP để hệ thống xử lý.")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📤 Biên bản lỗi (Reports)")
        st.caption("(.jpg, .png, .tif, PDF scan, .docx, .xlsx)")
        uploaded_reports = st.file_uploader(
            "Chọn file biên bản lỗi",
            type=["jpg", "jpeg", "png", "tif", "tiff", "pdf", "docx", "xlsx", "csv"],
            accept_multiple_files=True,
            key="reports_uploader"
        )
        if uploaded_reports and st.button("Lưu & Xử lý biên bản"):
            os.makedirs(RAW_REPORTS_DIR, exist_ok=True)
            for file in uploaded_reports:
                save_path = os.path.join(RAW_REPORTS_DIR, file.name)
                with open(save_path, "wb") as f:
                    f.write(file.getbuffer())
            st.session_state.uploaded_reports = uploaded_reports
            st.session_state.is_processing_reports = True
            st.rerun()

        if st.session_state.is_processing_reports:
            progress_container = st.container()
            with progress_container:
                st.info("🔄 Đang xử lý tài liệu... Vui lòng không refresh trang")
                st.markdown("---")
                overall_progress = st.progress(0)
                status_text = st.empty()
                time_display = st.empty()

                start_time = time.time()

                def update_progress(current, total, message):
                    overall_progress.progress(min(current / max(total, 1), 1.0))
                    status_text.text(f"{message}")

                import parse_docs
                parse_docs.parse_documents(progress_callback=update_progress)

                overall_progress.progress(0.5)
                import ingest_ollama
                ingest_ollama.process_and_ingest(progress_callback=update_progress)

                total_time = time.time() - start_time
                overall_progress.progress(1.0)
                status_text.text("🎉 Hoàn tất xử lý biên bản lỗi!")
                time_display.markdown(f"**Tổng thời gian xử lý:** `{format_duration(total_time)}`")

            st.session_state.reports_processed = True
            st.session_state.is_processing_reports = False
            st.rerun()

    with col2:
        st.subheader("📖 Tài liệu quy trình (SOP)")
        st.caption("(.pdf, .docx, .xlsx)")
        uploaded_sops = st.file_uploader(
            "Chọn file quy trình / SOP / 8D",
            type=["pdf", "docx", "xlsx", "md"],
            accept_multiple_files=True,
            key="sops_uploader"
        )
        if uploaded_sops and st.button("Lưu & Đánh chỉ mục SOP"):
            os.makedirs(SOP_DOCS_DIR, exist_ok=True)
            for file in uploaded_sops:
                save_path = os.path.join(SOP_DOCS_DIR, file.name)
                with open(save_path, "wb") as f:
                    f.write(file.getbuffer())
            st.session_state.uploaded_sops = uploaded_sops
            st.session_state.is_processing_sops = True
            st.rerun()

        if st.session_state.is_processing_sops:
            progress_container = st.container()
            with progress_container:
                st.info("🔄 Đang đánh chỉ mục tài liệu SOP... Vui lòng không refresh trang")
                st.markdown("---")
                overall_progress = st.progress(0)
                status_text = st.empty()
                time_display = st.empty()

                start_time = time.time()

                def update_progress_sop(current, total, message):
                    overall_progress.progress(min(current / max(total, 1), 1.0))
                    status_text.text(message)

                import rag_sop
                rag_sop.index_docs(progress_callback=update_progress_sop)

                total_time = time.time() - start_time
                overall_progress.progress(1.0)
                status_text.text("🎉 Hoàn tất đánh chỉ mục SOP!")
                time_display.markdown(f"**Tổng thời gian xử lý:** `{format_duration(total_time)}`")

            st.session_state.sops_indexed = True
            st.session_state.is_processing_sops = False
            st.rerun()

elif step == "2. Phân tích & Báo cáo (Analysis)":
    st.header("📊 Phân tích Pareto & Bảng Rà Soát Đỏ")

    conn = get_db_connection(DB_PATH)
    df_all = conn.execute("SELECT * FROM defect_records").df()
    conn.close()

    if df_all.empty:
        st.warning("Cơ sở dữ liệu DuckDB hiện chưa có bản ghi nào. Vui lòng tải file và chạy xử lý ở Bước 1.")
    else:
        # 1. Bảng rà soát đỏ (can_kiem_tra = True)
        st.subheader("🚨 Bảng rà soát đỏ (Cần kiểm tra lại dữ liệu)")
        df_review = df_all[df_all["can_kiem_tra"] == True]
        if not df_review.empty:
            st.error(f"Phát hiện {len(df_review)} bản ghi cần rà soát đặc biệt:")
            st.dataframe(df_review, use_container_width=True)
        else:
            st.success("Tất cả bản ghi hợp lệ! Không có bản ghi nào cần rà soát đặc biệt.")

        st.markdown("---")

        # 2. Biểu đồ Pareto (can_kiem_tra = False)
        st.subheader("📈 Biểu đồ Pareto Lỗi Sản Xuất")
        df_pareto_base = df_all[df_all["can_kiem_tra"] == False]

        if df_pareto_base.empty:
            st.info("Chưa có dữ liệu lỗi hợp lệ để vẽ biểu đồ Pareto.")
        else:
            pareto_df = df_pareto_base.groupby("ten_loi")["so_luong_loi"].sum().reset_index()
            pareto_df = pareto_df.sort_values(by="so_luong_loi", ascending=False)
            pareto_df["tong_luy_ke"] = pareto_df["so_luong_loi"].cumsum()
            total_defects = pareto_df["so_luong_loi"].sum()
            pareto_df["ty_le_luy_ke"] = (pareto_df["tong_luy_ke"] / total_defects) * 100

            fig = px.bar(
                pareto_df,
                x="ten_loi",
                y="so_luong_loi",
                text="so_luong_loi",
                labels={"ten_loi": "Tên lỗi", "so_luong_loi": "Số lượng lỗi"},
                title="Biểu đồ Pareto Phân Tích Nguyên Nhân Lỗi"
            )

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

            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

        # 3. Thống kê & Xuất Excel
        st.subheader("📋 Toàn bộ dữ liệu trong DuckDB & Xuất Excel")
        st.dataframe(df_all, use_container_width=True)

        excel_path = os.path.join(BASE_DIR, "data", "qa_defects_export.xlsx")
        df_all.to_excel(excel_path, index=False)
        with open(excel_path, "rb") as f:
            st.download_button(
                label="📥 Tải xuống báo cáo Excel (.xlsx)",
                data=f,
                file_name="qa_defects_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

elif step == "3. Trợ lý AI (QA/SOP)":
    st.header("💬 Trợ lý AI Hỏi Đáp Dữ Liệu & Quy Trình SOP")

    # Custom CSS to adjust padding and gap for bottom container
    st.markdown("""
        <style>
            div[data-testid="stBottomBlockContainer"] {
                padding-top: 2px !important;
                padding-bottom: 32px !important;
            }
            div[data-testid="stBottom"] div[data-testid="stVerticalBlock"] {
                gap: 2px !important;
            }
            div[data-testid="stBottom"] [data-testid="stElementContainer"] {
                margin: 0px !important;
                padding: 0px !important;
            }
        </style>
    """, unsafe_allow_html=True)

    # Hiển thị lịch sử chat
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if "sql" in msg and msg["sql"]:
                st.info(f"**SQL Generated:** `{msg['sql']}`")
            if "df" in msg and msg["df"] is not None:
                st.dataframe(msg["df"], use_container_width=True)
            if "sources" in msg and msg["sources"]:
                with st.expander("Trích dẫn nguồn SOP tham khảo"):
                    for r in msg["sources"]:
                        st.markdown(f"**Nguồn:** `{r[1]}` | **Mục:** `{r[2]}` | **Độ khớp:** `{round(r[3]*100, 1)}%`")
                        st.text(r[0])

    with st.bottom:
        # Chọn chế độ truy vấn dạng pills gọn gàng ngay trên khung chat
        chat_mode_option = st.pills(
            "Chế độ truy vấn",
            ["📖 Trích dẫn Quy trình SOP / 8D (RAG)", "📊 Thống kê số liệu lỗi (SQL)"],
            default="📖 Trích dẫn Quy trình SOP / 8D (RAG)",
            label_visibility="collapsed",
            key="chat_mode_pills"
        )
        chat_type = "Chế độ 1" if "SOP" in chat_mode_option else "Chế độ 2"

        # Khung nhập liệu câu hỏi bằng st.chat_input
        user_query = st.chat_input("Nhập câu hỏi của bạn (Ví dụ: Quy trình xử lý lỗi xước bề mặt như thế nào?)...")
    if user_query:
        # Thêm câu hỏi người dùng vào chat
        st.session_state.chat_messages.append({"role": "user", "content": user_query})

        if "Chế độ 1" in chat_type:
            with st.chat_message("assistant"):
                with st.spinner("Đang tìm kiếm trong tri thức SOP & trả lời qua Ollama..."):
                    try:
                        conn = get_db_connection(DB_PATH)
                        res_embed = requests.post(f"{OLLAMA_URL}/embeddings", json={
                            "model": EMBED_MODEL,
                            "prompt": user_query
                        }, timeout=OLLAMA_TIMEOUT).json()
                        q_vector = res_embed.get("embedding")

                        if q_vector:
                            search_res = conn.execute("""
                                SELECT content, source_file, section_title, list_cosine_similarity(embedding, ?::DOUBLE[]) as score
                                FROM sop_chunks
                                ORDER BY score DESC
                                LIMIT 3
                            """, [q_vector]).fetchall()

                            if not search_res or search_res[0][3] < 0.25:
                                answer = "⚠️ Không tìm thấy quy trình SOP / 8D nào liên quan trong dữ liệu hệ thống."
                                st.warning(answer)
                                st.session_state.chat_messages.append({"role": "assistant", "content": answer})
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
                                }, timeout=OLLAMA_TIMEOUT).json()

                                answer = response.get("response", "Không có phản hồi")
                                st.markdown(answer)
                                with st.expander("Trích dẫn nguồn SOP tham khảo"):
                                    for r in search_res:
                                        st.markdown(f"**Nguồn:** `{r[1]}` | **Mục:** `{r[2]}` | **Độ khớp:** `{round(r[3]*100, 1)}%`")
                                        st.text(r[0])
                                st.session_state.chat_messages.append({
                                    "role": "assistant",
                                    "content": answer,
                                    "sources": search_res
                                })
                        else:
                            answer = "Lỗi: Không lấy được embedding từ Ollama."
                            st.error(answer)
                            st.session_state.chat_messages.append({"role": "assistant", "content": answer})
                        conn.close()
                    except Exception as e:
                        err_msg = f"Lỗi kết nối Ollama: {e}"
                        st.error(err_msg)
                        st.session_state.chat_messages.append({"role": "assistant", "content": err_msg})
        else:
            with st.chat_message("assistant"):
                with st.spinner("Đang truy vấn thống kê dữ liệu SQL..."):
                    try:
                        conn = get_db_connection(DB_PATH)
                        prompt_sql = f"""Bạn là chuyên gia DuckDB SQL. Bảng `defect_records` có các cột và kiểu dữ liệu sau:
- ngay DATE
- ca VARCHAR (ví dụ: 'Ca 1', 'Ca 2', 'Ca 3')
- chuyen VARCHAR
- ma_lo VARCHAR
- ma_loi VARCHAR
- ten_loi VARCHAR
- so_luong_loi INTEGER
- tong_kiem_tra INTEGER
- nghi_ngo_nguyen_nhan VARCHAR
- nguon_ghi_chu VARCHAR
- can_kiem_tra BOOLEAN

QUY TẮC QUAN TRỌNG: Các cột kiểu VARCHAR (ca, chuyen, ma_lo, ma_loi, ten_loi, ...) PHẢI so sánh với chuỗi có nháy đơn, ví dụ WHERE ca = 'Ca 2' (KHÔNG được viết WHERE ca = 2). Không tự ý ép kiểu.
Hãy chuyển câu hỏi sau thành 1 câu SQL DuckDB hợp lệ (CHỈ TRẢ VỀ SQL, KHÔNG CÓ GIẢI THÍCH):
Câu hỏi: {user_query}"""

                        def clean_sql(sql):
                            sql = sql.strip()
                            if "```sql" in sql:
                                sql = sql.split("```sql")[1].split("```")[0].strip()
                            elif "```" in sql:
                                sql = sql.split("```")[1].split("```")[0].strip()
                            return sql

                        generated_sql = clean_sql(requests.post(f"{OLLAMA_URL}/generate", json={
                            "model": LLM_MODEL,
                            "prompt": prompt_sql,
                            "stream": False
                        }, timeout=OLLAMA_TIMEOUT).json().get("response", ""))

                        def run_sql(sql):
                            return conn.execute(sql).df()

                        try:
                            df_res = run_sql(generated_sql)
                        except Exception as first_err:
                            retry_prompt = prompt_sql + f"\n\nCâu SQL trước bị lỗi DuckDB: {first_err}\nHãy SỬA LẠI câu SQL cho đúng và chỉ trả về SQL."
                            generated_sql = clean_sql(requests.post(f"{OLLAMA_URL}/generate", json={
                                "model": LLM_MODEL,
                                "prompt": retry_prompt,
                                "stream": False
                            }, timeout=OLLAMA_TIMEOUT).json().get("response", ""))
                            df_res = run_sql(generated_sql)

                        st.info(f"**SQL Generated:** `{generated_sql}`")
                        st.dataframe(df_res, use_container_width=True)
                        conn.close()

                        st.session_state.chat_messages.append({
                            "role": "assistant",
                            "content": "Kết quả truy vấn SQL:",
                            "sql": generated_sql,
                            "df": df_res
                        })
                    except Exception as e:
                        err_msg = f"Không thể thực thi truy vấn SQL: {e}"
                        st.error(err_msg)
                        st.session_state.chat_messages.append({"role": "assistant", "content": err_msg})
