# app.py
import os
import time
import base64
import pickle
import re

import streamlit as st
from PIL import Image

from config import AWS_REGION, GLUE_BUCKET
from utils.cost import init_db
from utils.logging_config import logger
from services.athena import create_athena_db
from services.sql_chain import run_query_chain
from services.plotly import generate_plotly_code, execute_plotly_code
from services.llm import get_llm_clients
from services.sql_prompt import build_sql_prompt
from services.plotly import PLOTLY_SCHEMA
from langchain.cache import InMemoryCache

# Enable LangChain in-memory cache
import langchain
langchain.llm_cache = InMemoryCache()

# ----------------------------------------------------------------------
# Streamlit configuration
# ----------------------------------------------------------------------
st.set_page_config(
    page_title="Conversational BI Analytics",
    page_icon=":bar_chart:",
    layout="wide"
)

# Initialize the cost DB
init_db()

# ----------------------------------------------------------------------
# Load and embed logo
# ----------------------------------------------------------------------
logo_path = "CTlogo.png"
if os.path.exists(logo_path):
    img = Image.open(logo_path)
    img.save("logo_temp.png")
    with open("logo_temp.png", "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    st.markdown(f"""
    <style>
      .title {{ font-size:40px; font-weight:bold; color:navy;
                background:#f5f5dc; padding:20px; border-radius:8px;
                display:flex; align-items:center; margin-bottom:20px; }}
      .logo {{ width:50px; margin-right:20px; }}
    </style>
    <div class="title">
      <img src="data:image/png;base64,{b64}" class="logo" />
      Conversational BI Analytics
    </div>""", unsafe_allow_html=True)
else:
    st.title("Conversational BI Analytics")

st.write("Welcome! Ask a question and we'll generate SQL, summaries, and plots.")

# ----------------------------------------------------------------------
# Sidebar: database selection & sample questions
# ----------------------------------------------------------------------
from services.sql_chain import generate_questions_from_schema, get_athena_databases

st.sidebar.header("Select Database")
databases = get_athena_databases()
st.session_state.setdefault("selected_database", None)

selected_db = st.sidebar.selectbox(
    "Database", databases,
    key="selected_database",
    on_change=lambda: st.session_state.update(user_query="")
)

if selected_db:
    st.sidebar.subheader("Suggested Questions")
    # build a short-lived connection just to fetch table metadata
    db_obj, _ = st.cache_data(create_athena_db)(AWS_REGION, selected_db, GLUE_BUCKET)
    samples = generate_questions_from_schema(selected_db, db_obj, None)
    for q in samples:
        st.sidebar.button(q, on_click=lambda txt=q: st.session_state.update(user_query=txt))

# ----------------------------------------------------------------------
# Main input
# ----------------------------------------------------------------------
st.session_state.setdefault("user_query", "")
user_query = st.text_input(
    "Ask a question:", key="user_query",
    on_change=lambda: st.session_state.update(yes_button="", follow_up_question="")
)

if user_query:
    progress = st.progress(0)
    progress.progress(10)

    # 1. Run the end-to-end SQL+summary chain
    with st.spinner("Generating SQL & summary..."):
        state = run_query_chain(user_query)

    progress.progress(60)

    # 2. Interpret result into Python data structure
    raw = state["result"]
    if raw == "No Records":
        st.success("Query succeeded but returned no rows.")
        data = []
    else:
        try:
            data = eval(raw)
        except Exception:
            # fallback if numpy.nan or datetime-int errors
            raw2 = raw.replace("nan", "None")
            data = eval(raw2)
    state["result"] = data

    # 3. Display executive summary and SQL
    st.subheader("Executive Summary")
    st.write(state["answer"])

    st.subheader("Generated SQL")
    st.code(state["query"], language="sql")
    progress.progress(70)

    # 4. Generate & execute Plotly code
    with st.spinner("Building visualizations..."):
        plot_code = generate_plotly_code(state)
        figs = execute_plotly_code(plot_code, state)

    progress.progress(90)
    st.subheader("Visualizations")
    if isinstance(figs, list) and figs:
        for fig in figs:
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.error("No Plotly figures generated.")

    # 5. Follow-up question UI
    st.write("Do you have a follow-up question?")
    col1, col2 = st.columns(2)
    yes = col2.button("Yes", key="yes_button")
    if yes:
        st.session_state["follow_up_question"] = st.text_area(
            "Enter your follow-up question:", key="follow_up_question"
        )
        if st.session_state["follow_up_question"]:
            # simply rerun the entire pipeline with follow-up prompt
            st.experimental_rerun()

    progress.progress(100)
    


