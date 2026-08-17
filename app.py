"""
Advanced RAG POC - Streamlit Interactive Web Application
Provides Text and Voice Query interface over SQL Server 2022 and Chroma Vector Store.
"""

import io
import time
import requests
# pyrefly: ignore [missing-import]
import streamlit as st
# pyrefly: ignore [missing-import]
from streamlit_mic_recorder import mic_recorder

# Configure Streamlit Page
st.set_page_config(
    page_title="Advanced RAG System",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Apply Custom CSS for Rich Modern Aesthetics
st.markdown("""
<style>
    /* Dark Theme & Custom Layout */
    .stApp {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        color: #f8fafc;
        font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    }

    /* Glassmorphism Card Containers */
    .rag-card {
        background: rgba(30, 41, 59, 0.7);
        backdrop-filter: blur(12px);
        border-radius: 14px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        padding: 1.5rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 8px 24px -4px rgba(0, 0, 0, 0.37);
    }

    .rag-header {
        background: linear-gradient(90deg, #38bdf8 0%, #818cf8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 2.4rem;
        margin-bottom: 0.2rem;
    }

    /* Badges */
    .badge-structured {
        background-color: #0284c7;
        color: #f0f9ff;
        padding: 0.35rem 0.85rem;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.85rem;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        display: inline-block;
    }

    .badge-semantic {
        background-color: #059669;
        color: #ecfdf5;
        padding: 0.35rem 0.85rem;
        border-radius: 20px;
        font-weight: 700;
        font-size: 0.85rem;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        display: inline-block;
    }

    /* Example Query Buttons */
    div.stButton > button {
        background-color: rgba(51, 65, 85, 0.8);
        color: #f8fafc;
        border: 1px solid rgba(255, 255, 255, 0.15);
        border-radius: 10px;
        transition: all 0.2s ease-in-out;
    }
    div.stButton > button:hover {
        background-color: #38bdf8;
        color: #0f172a;
        border-color: #38bdf8;
        transform: translateY(-2px);
    }

    /* Answer Container */
    .answer-box {
        background-color: rgba(15, 23, 42, 0.6);
        border-left: 4px solid #38bdf8;
        padding: 1.25rem;
        border-radius: 8px;
        font-size: 1.05rem;
        line-height: 1.7;
    }

    .metric-label {
        font-size: 0.8rem;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .metric-val {
        font-size: 1.4rem;
        font-weight: 700;
        color: #38bdf8;
    }
</style>
""", unsafe_allow_html=True)


# Sidebar Configuration & Health Check
with st.sidebar:
    st.image("https://img.icons8.com/isometric-line/100/38bdf8/brain.png", width=70)
    st.markdown("### Advanced RAG System")
    st.caption("Powered by SQL Server 2022, ChromaDB & Groq Hosted LLM")

    api_url = st.text_input("Backend API Base URL", value="http://localhost:8000", help="FastAPI backend host address")

    st.markdown("---")
    st.markdown("#### Backend System Health")
    
    # Check FastAPI Health Status
    try:
        health_resp = requests.get(f"{api_url}/health", timeout=3)
        if health_resp.status_code == 200:
            st.success("🟢 API Backend Connected")
            h_data = health_resp.json()
            st.caption(f"**Database:** {h_data.get('database')}")
            st.caption(f"**Vector Store:** {h_data.get('vector_store')}")
        else:
            st.warning("⚠️ API Backend Error")
    except Exception:
        st.error("🔴 API Backend Offline")
        st.caption("Start API backend with: `uvicorn main:app --reload`")

    st.markdown("---")
    st.markdown("#### Quick Architecture Note")
    st.info(
        "**Intent Routing:** Automatically routes quantitative aggregations/joins to SQL Server via LlamaIndex, "
        "and qualitative description queries to local Chroma vector store."
    )


# Main Header
st.markdown('<div class="rag-header">Advanced RAG Retrieval Engine</div>', unsafe_allow_html=True)
st.markdown("Query business metrics or qualitative catalog features using natural language text or voice recording.")

st.markdown("<br>", unsafe_allow_html=True)

# Input Section - Tabs
tab_text, tab_mic, tab_upload = st.tabs(["💬 Text Query", "🎙️ Live Microphone", "📁 Upload Audio File"])

query_to_execute = None
audio_bytes_to_execute = None
is_new_upload_trigger = False

# Tab 1: Text Query Input
with tab_text:
    st.markdown("##### Preset Examples")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("📊 Top-5 Most Expensive Products"):
            query_to_execute = "List the top 5 most expensive products by list price, showing product name, product number, and list price."
    with col2:
        if st.button("📑 Total Sales Revenue in 2013"):
            query_to_execute = "What is the total sales revenue (TotalDue) for all orders placed in the year 2013?"
    with col3:
        if st.button("🗂️ Total quantity of products currently in stock"):
            query_to_execute = "What is the total quantity of products currently in stock across all inventory locations?"

    text_input_val = st.text_input(
        "Enter your natural language query:",
        placeholder="e.g. List the top 5 most expensive products by list price",
        key="main_text_query"
    )

    if st.button("Submit Text Query", type="primary"):
        if text_input_val.strip():
            query_to_execute = text_input_val.strip()
        else:
            st.warning("Please enter a query string.")

# Tab 2: Live Microphone Recording
with tab_mic:
    st.markdown("##### Record Voice from Microphone")
    st.caption("Click the record button, speak your query, then stop to process.")
    
    audio_mic = mic_recorder(
        start_prompt="Start Recording 🔴",
        stop_prompt="Stop & Process ⏹️",
        key="mic_recorder_component"
    )

    if audio_mic and "bytes" in audio_mic and audio_mic["bytes"]:
        audio_bytes_to_execute = audio_mic["bytes"]
        st.audio(audio_bytes_to_execute, format="audio/wav")

# Tab 3: Upload Audio File
with tab_upload:
    st.markdown("##### Upload Pre-Recorded Audio File")
    uploaded_file = st.file_uploader(
        "Choose a WAV, MP3, or WEBM file:",
        type=["wav", "mp3", "webm", "m4a"],
        key="file_audio_uploader"
    )

    if uploaded_file is not None:
        file_audio_bytes = uploaded_file.read()
        st.audio(file_audio_bytes)
        if st.button("Process Uploaded Audio", type="primary"):
            audio_bytes_to_execute = file_audio_bytes
            is_new_upload_trigger = True


# Initialize Session State for preserving pipeline results across reruns (e.g. Table/JSON view toggle)
if "pipeline_result" not in st.session_state:
    st.session_state["pipeline_result"] = None
if "pipeline_error" not in st.session_state:
    st.session_state["pipeline_error"] = None
if "last_processed_mic_id" not in st.session_state:
    st.session_state["last_processed_mic_id"] = None

# Determine execution triggers
should_process_text = query_to_execute is not None

mic_audio_id = None
if audio_mic and isinstance(audio_mic, dict) and "bytes" in audio_mic and audio_mic["bytes"]:
    mic_audio_id = audio_mic.get("id") or hash(audio_mic["bytes"])

should_process_mic = (
    mic_audio_id is not None 
    and mic_audio_id != st.session_state["last_processed_mic_id"]
)

should_process_upload = is_new_upload_trigger and audio_bytes_to_execute is not None

# Execute Query if a new action was triggered
if should_process_text or should_process_mic or should_process_upload:
    with st.spinner("Processing through RAG Pipeline..."):
        res_data = None
        error_msg = None

        try:
            if should_process_mic:
                files = {"file": ("voice_query.wav", audio_mic["bytes"], "audio/wav")}
                r = requests.post(f"{api_url}/query_audio", files=files, timeout=90)
                if r.status_code == 200:
                    res_data = r.json()
                else:
                    error_msg = f"Server returned status {r.status_code}: {r.text}"
                st.session_state["last_processed_mic_id"] = mic_audio_id

            elif should_process_upload:
                files = {"file": ("uploaded_query.wav", audio_bytes_to_execute, "audio/wav")}
                r = requests.post(f"{api_url}/query_audio", files=files, timeout=90)
                if r.status_code == 200:
                    res_data = r.json()
                else:
                    error_msg = f"Server returned status {r.status_code}: {r.text}"

            elif should_process_text:
                r = requests.post(f"{api_url}/query", json={"query": query_to_execute}, timeout=90)
                if r.status_code == 200:
                    res_data = r.json()
                else:
                    error_msg = f"Server returned status {r.status_code}: {r.text}"
                if mic_audio_id is not None:
                    st.session_state["last_processed_mic_id"] = mic_audio_id

        except Exception as e:
            error_msg = f"Failed to connect to API backend: {e}"

        st.session_state["pipeline_result"] = res_data
        st.session_state["pipeline_error"] = error_msg

# Process Execution & Results Display
res_data = st.session_state["pipeline_result"]
error_msg = st.session_state["pipeline_error"]

if res_data or error_msg:
    st.markdown("---")
    st.markdown("### Pipeline Execution Results")

    if error_msg:
        st.error(error_msg)
    elif res_data:
        # Top Metrics Bar
        m_col1, m_col2, m_col3, m_col4 = st.columns(4)

        intent_val = res_data.get("intent", "UNKNOWN").upper()
        with m_col1:
            st.markdown('<div class="metric-label">Route Intent</div>', unsafe_allow_html=True)
            if intent_val == "STRUCTURED":
                st.markdown('<span class="badge-structured">SQL STRUCTURED</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="badge-semantic">VECTOR SEMANTIC</span>', unsafe_allow_html=True)

        with m_col2:
            st.markdown('<div class="metric-label">Execution Time</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="metric-val">{res_data.get("execution_time_ms", 0)} ms</div>', unsafe_allow_html=True)

        with m_col3:
            st.markdown('<div class="metric-label">Data Source</div>', unsafe_allow_html=True)
            ds_name = "SQL Server 2022" if intent_val == "STRUCTURED" else "ChromaDB Vector Store"
            st.markdown(f'<div class="metric-val" style="font-size: 1.1rem; color: #f8fafc;">{ds_name}</div>', unsafe_allow_html=True)

        with m_col4:
            st.markdown('<div class="metric-label">Retrieved Items</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="metric-val">{len(res_data.get("results", []))}</div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Transcribed Text (if audio mode)
        if "transcribed_text" in res_data:
            st.info(f"🎙️ **Transcribed Audio Text ({res_data.get('language', 'en')}):** \"{res_data['transcribed_text']}\"")

        # Synthesized Answer Card
        st.markdown("#### 💡 Synthesized Answer (Groq LLM)")
        st.markdown(f'<div class="answer-box">{res_data.get("answer", "")}</div>', unsafe_allow_html=True)

        # Generated SQL Query (if structured)
        if res_data.get("generated_sql"):
            with st.expander("🔍 View Generated T-SQL Query", expanded=True):
                st.code(res_data["generated_sql"], language="sql")

        # Raw Retrieved Records Table / JSON View
        if res_data.get("results"):
            with st.expander("📋 View Raw Retrieved Records & Metadata", expanded=False):
                results_list = res_data["results"]

                view_mode = st.radio(
                    "Select View Format:",
                    ["📊 Table View", "📄 JSON View"],
                    horizontal=True,
                    key="results_view_mode"
                )

                if view_mode == "📊 Table View":
                    try:
                        # For semantic search results, flatten metadata dictionary for cleaner table display
                        if intent_val != "STRUCTURED" and isinstance(results_list, list) and len(results_list) > 0 and isinstance(results_list[0], dict) and "document" in results_list[0]:
                            flat_rows = []
                            for item in results_list:
                                row = {
                                    "document": item.get("document", ""),
                                    "distance": round(item.get("distance", 0.0), 4)
                                }
                                meta = item.get("metadata", {})
                                if isinstance(meta, dict):
                                    row.update(meta)
                                flat_rows.append(row)
                            st.dataframe(flat_rows, use_container_width=True)
                        else:
                            st.dataframe(results_list, use_container_width=True)
                    except Exception:
                        st.json(results_list)
                else:
                    st.json(results_list)
