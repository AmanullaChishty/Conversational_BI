import streamlit as st
from utils.athena_utils import get_athena_databases
from utils.llm_utils import structured_llm, run_llm_chain
from utils.prompt_utils import generate_prompt

def clear_user_query():
    st.session_state.user_query = ""
    st.session_state.yes_button = ''

def update_follow_up_question(text):
    st.session_state.follow_up_question = text

def update_text_input(text):
    #st.write(f"User Query Before: {st.session_state.user_query}")
    st.session_state.user_query = text
    st.session_state.follow_up_question = ''
    #st.write(f"User Query After: {st.session_state.user_query}")

def clear_follow_up_question():
    st.session_state.yes_button = ''

def initialize_llm():
    schema = {
        "name": "QueryOutput",
        "description": "A syntactically valid query along with related questions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "related_questions": {"type": "string"}
            },
            "required": ["query", "related_questions"]
        }
    }
    llm, s_llm = structured_llm(schema)
    databases = get_athena_databases()
    return llm, s_llm, schema, databases


def handle_user_query(user_query, llm, s_llm, schema, glue_db_name, db, region, glue_databucket_name):
    with st.spinner("Generating SQL query and executing analysis..."):
        progress_bar = st.progress(0)
        test_prompt = generate_prompt(user_query, db)
        progress_bar.progress(10)
        state = run_llm_chain(user_query, test_prompt, llm, s_llm, region, glue_db_name, glue_databucket_name, schema)
        print(state['result'])
        if state['result'] == "No Records":
            st.success("Query executed successfully but no records were returned. Kindly check for data quality issues or manually verify the generated query.")
        else:
            try:
                state['result'] = eval(state['result'])
                print(state['result'])
                print(type(state['result']))
                progress_bar.progress(60)
            except Exception as e:
                if "nan' is not defined" in str(e):
                    print(state['result'])
                    print(type(state['result']))
                    import numpy as np
                    state['result'] = state['result'].replace('nan', 'np.nan')
                    state['result'] = eval(state['result'])
                    progress_bar.progress(60)
                elif "descriptor 'date' for 'datetime.datetime' objects doesn't apply to a 'int' object" in str(e):
                    import datetime
                    state['result'] = eval(state['result'])
        return state, progress_bar
