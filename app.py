import streamlit as st
import os
import langchain
from langchain.cache import InMemoryCache
from dotenv import load_dotenv
from config import DEPARTMENT_DB_ACCESS

# Load environment variables
load_dotenv()

# Initialize session state
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "persona_set" not in st.session_state:
    st.session_state.persona_set = False

# Import modularized components
from utils.layout_utils import set_page_layout, render_header, render_sidebar
from utils.auth_utils import show_login, show_persona_form
from utils.query_utils import initialize_llm, handle_user_query
from utils.visualization_utils import generate_and_render_visualizations
from utils.follow_up_utils import handle_follow_up_questions
from utils.athena_utils import generate_athena_conn_string
from utils.prompt_utils import generate_questions_from_schema
from utils.query_utils import clear_user_query, update_text_input, clear_follow_up_question, update_follow_up_question

langchain.llm_cache = InMemoryCache()

# st.cache_data.clear()
# st.cache_resource.clear()

# Auth and persona logic
if not st.session_state.logged_in:
    show_login()
    st.stop()

if not st.session_state.persona_set:
    show_persona_form()
    st.stop()
    
role = st.session_state.persona['department']


# Get configuration from environment variables
glue_databucket_name = os.getenv("GLUE_DATABUCKET_NAME", "arc-genbi-poc-01")
glue_db_name = os.getenv("GLUE_DB_NAME", "arc-genbi-poc-db")
region = os.getenv("AWS_REGION", "us-east-1")
header_logo_path = os.getenv("HEADER_LOGO_PATH", "CTlogo.png")
sidebar_logo_path = os.getenv("SIDEBAR_LOGO_PATH", "CTLogo1.png")

# Set up Streamlit layout
set_page_layout()

# Render header and sidebar
render_header(header_logo_path)
# col_header, col_logout = st.columns([9,1])
# with col_header:
#     render_header(header_logo_path)
# with col_logout:
#     user = st.session_state.user_info.get("first_name", st.session_state.user_info.get("email", "User"))
#     if st.button(f"Logout ({user})"):
#         for key in list(st.session_state.keys()):
#             del st.session_state[key]
        
render_sidebar(sidebar_logo_path)

# Initialize LLM and database connection
llm, s_llm, schema, databases = initialize_llm()

if st.session_state.persona_set:
     dept = st.session_state.persona["department"].lower()
     # only keep DB names containing the department keyword
     filtered = [db for db in databases if db in DEPARTMENT_DB_ACCESS[dept]]
     if filtered:
         databases = filtered
         
if 'selected_database' not in st.session_state:
    st.session_state.selected_database = None

selected_database = st.sidebar.selectbox(
    "Select a Database", databases, key="selected_database",
    on_change=clear_user_query
)

if 'user_query' not in st.session_state:
    st.session_state.user_query = ''

if selected_database:
    # Generate sample questions for the selected database
    glue_db_name = selected_database
    db, _ = generate_athena_conn_string(region, glue_db_name, glue_databucket_name)
    print('glue_db_table_names',db.get_table_names())
    list_of_questions = generate_questions_from_schema(glue_db_name, db, llm)
    for i in list_of_questions:
        st.sidebar.button(i, on_click=update_text_input, args=[i])

# User input and query handling
user_query = st.text_input("Ask a question:", key="user_query", on_change=clear_follow_up_question)
if user_query:
    state, progress_bar = handle_user_query(user_query, llm, s_llm, schema, glue_db_name, db, region, glue_databucket_name)
    if state:
        generate_and_render_visualizations(user_query, state, llm, progress_bar)
        handle_follow_up_questions(state, progress_bar, update_follow_up_question)