import streamlit as st
import time
import plotly.graph_objects as go
import plotly.express as px
import json
import re
import os
import base64
import langchain
import traceback
import pickle
import pandas as pd
import numpy as np

# Import the necessary methods and classes from your main code
from sql_rag_utils import generate_athena_conn_string, structured_llm, generate_prompt, run_llm_chain, generate_plotly_code_from_bedrock, generate_questions_from_schema, get_athena_databases, debug_code, execute_plotly_code_v2
from PIL import Image
from langchain.cache import InMemoryCache
from datetime import datetime
from collections import defaultdict

langchain.llm_cache = InMemoryCache()

# Streamlit Layout
st.set_page_config(page_title="Conversational BI Analytics", page_icon=":bar_chart:", layout="wide")

glue_databucket_name = 'arc-genbi-poc'
glue_db_name = 'arc-genbi-poc-db'
region = os.getenv("AWS_REGION")
# Initialize the LLM and Database connection
schema = {
    "name": "QueryOutput",
    "description": "A syntactically valid query along with a list of related questions revealing more insights for the question asked.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "related_questions": {"type": "string"}
        },
        "required": ["query", "related_questions"]
    }
}
# Initialize LLM for text-to-SQL conversion
llm, s_llm = structured_llm(schema)
databases = get_athena_databases()

# Load your local logo image and convert to base64 format to embed in HTML
logo_path = "CTlogo.png"  # Replace this with your actual logo path
image = Image.open(logo_path)
image.save("logo_temp.png")

# Convert the image to base64 to embed directly in the HTML
with open("logo_temp.png", "rb") as image_file:
    encoded_logo = base64.b64encode(image_file.read()).decode()

# The above method will embed the logo as a base64 string directly in the HTML
st.markdown(f"""
    <style>
        body {{
            margin-top: 0;  /* Remove any default margin above the page */
        }}
        .title {{
            font-size: 40px;  /* Adjusted title size */
            font-weight: bold;
            color: navy;  /* Navy blue text color */
            background-color: #f5f5dc;  /* Creamish white background color */
            text-align: left;
            padding: 20px 20px;
            border-radius: 8px;
            display: flex;
            align-items: center;  /* Align logo and title */
            margin: 0;  /* Remove default margin */
            margin-bottom: 20px;  /* Adjusted margin below title */
        }}

        .logo {{
            width: 50px;  /* Adjust logo size */
            margin-right: 20px;  /* Space between logo and title */
        }}
    </style>
    <div class="title">
        <img src="data:image/png;base64,{encoded_logo}" class="logo" />
        Conversational BI Analytics
    </div>
""", unsafe_allow_html=True)

st.write("Welcome to the Conversational BI Analytics application. Ask your question, and we will generate SQL queries, summaries, and plots!")

# Sidebar: Database Selection & Sugessted Queries
st.sidebar.image("ArcadiaLogo.png", width=200, use_container_width=False)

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

if 'selected_database' not in st.session_state:
    st.session_state.selected_database = None

selected_database = st.sidebar.selectbox(
    "Select a Database",  # Label for the dropdown
    databases,
    key="selected_database",
    on_change=clear_user_query
)

if 'user_query' not in st.session_state:
    st.session_state.user_query = ''

if selected_database is not None:
    with st.spinner("Generating Sample Questions for the Selected Database........"):
        glue_db_name = selected_database
        db, _ = generate_athena_conn_string(region, glue_db_name, glue_databucket_name)
        list_of_questions = generate_questions_from_schema(glue_db_name, db, llm)
        for i in list_of_questions:
            st.sidebar.button(i, on_click=update_text_input, args=[i])
            
#st.write(st.session_state)
# User Input: Text Input
user_query = st.text_input("Ask a question:", key="user_query", on_change=clear_follow_up_question)
#st.write(user_query)
# When the user submits a question
if user_query not in [None, ""]:
    with st.spinner("Generating SQL query and executing analysis..."):
        # Generate prompt and run the LLM chain
        # db, _ = generate_athena_conn_string(region, glue_db_name, glue_databucket_name)
        progress_bar = st.progress(0)
        test_prompt = generate_prompt(user_query, db)
        progress_bar.progress(10)
        state = run_llm_chain(user_query, test_prompt, llm, s_llm, region, glue_db_name, glue_databucket_name, schema)#, progress_bar)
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
            # Generate and display visualizations
            st.subheader("Visualizations")
            python_code = generate_plotly_code_from_bedrock(llm, state)
            print("First Generated Python Code: \n", python_code)
            #python_code = re.sub(r'```python\n?', '', python_code)  # Removes the opening triple backticks and "python" keyword
            #plotly_code = re.sub(r'```', '', python_code)
            #print(plotly_code)
            #try:
            #    with open("plotly_fig_code.py", "w") as file:
            #        file.write(str(plotly_code))
            #except Exception as e:
             #   print(str(e))
            progress_bar.progress(65)
            # Execute Plotly code to generate the plots
            if "clipped" in state.keys():
                if state["clipped"]:
                    with open("result_set_unclipped.pkl", "rb") as f:
                        print("Loaded Full Data into the state dictionary.")
                        state['result'] = pickle.load(f)
            progress_bar.progress(70)
            try:
                st.write("Executing the generated Python code to render visualizations...")
                #with open("state.pkl", "wb") as f:
                #    pickle.dump(state, f)
                #plotly_fig, local_vars = execute_plotly_code(python_code, state)  # Get the figure returned by the function
                i = 70
                use_refined_prompt = False
                #from plotly_fig_code import fig_list as plotly_fig
                plotly_fig = execute_plotly_code_v2(user_query, python_code, state)
                
                while isinstance(plotly_fig, dict):
                    print("Regenerating Plotly Code......")
                    rectified_python_code = debug_code(python_code, plotly_fig, llm, user_query, use_refined_prompt=use_refined_prompt)
                    print(f"Rectified Code: {rectified_python_code}")
                    plotly_fig = execute_plotly_code_v2(user_query, rectified_python_code, state)
                    i+=1
                    if i > 71:
                        use_refined_prompt = True
                    progress_bar.progress(i)
                    if i == 80:
                        break
                progress_bar.progress(80)
                if isinstance(plotly_fig, list):
                    print("Plotly_fig is a list: ", plotly_fig)
            
                if len(plotly_fig) != 0:
                    for fig in plotly_fig:# Check if a Plotly figure is returned
                        st.plotly_chart(fig)  # Render the figure using Streamlit
                else:
                    st.error("No Plotly figure was generated.")
            except Exception as e:
                st.error(f"Error while executing the Plotly code: {e}")

        # Display the executive summary
        st.subheader("Executive Summary")
        st.write(state["answer"])
        progress_bar.progress(90)
         # Display the generated SQL query
        st.subheader("Generated SQL Query")
        st.code(state['query'], language='sql')
        progress_bar.progress(100)
        # Create 3 columns
        statement, yes_column = st.columns([1,1])
        
        # Write question in the first column
        statement.write("Do you have a follow-up question?")
        
        # Create buttons in the second and third columns
        if 'yes_button' not in st.session_state:
            st.session_state.yes_button = ''
            
        yes = yes_column.button("Yes")

        if yes:
            st.session_state.yes_button = 'yes'
        print("st.session_state.yes_button: ", st.session_state.yes_button)
        
        if st.session_state.yes_button == 'yes':
            if 'follow_up_question' not in st.session_state:
                st.session_state.follow_up_question = ''
            follow_up_question = st.text_area("Enter your follow-up question:", key="follow_up_question")
            valid_list = None
            questions_string = state['related_questions']
            try:
                valid_list = eval(questions_string)
            except Exception as e:
                print(f"Not a valid list: {str(e)}")
            if valid_list is not None:
                questions = valid_list
            else:
                questions = questions_string.split('\n')
            # Remove numbers and periods from the start of each question using regex
            cleaned_questions = [re.sub(r'^\d+\.', '', question).strip() for question in questions]
            # Create columns to display questions side by side
            cols = st.columns(len(cleaned_questions))  # Create enough columns for each question
            for idx, question in enumerate(cleaned_questions):
                with cols[idx]:
                    select = st.button(question, on_click=update_follow_up_question, args=[question])
            st.markdown("""## Coming Soon - Next Scope of Work: ##
- **Scaling the solution to extract metadata using RAG Architecture** - Introduce Vector Databases & Metadata Retrievers
- **Enabling Chat Features for follow-up questions**
- **Enabling Download Option for PDF Reports**
- **Option to load & chat with CSV Data**
- **More Finetuning to the App with regards to the following**:
    - Text-to-SQL Generation Agent
    - Visualization Agent
    - Caching SQL & Plotly Code
    - Securing LLM Calls to restrict malicious code.
""")


                    
        
        # Update the chat history in the sidebar
        #st.session_state["chat_history"].append({
         #   "question": user_query,
          #  "sql_query": state['query'],
          #  "summary": state["answer"]
        #})

# Display the chat history of selected query (if clicked from sidebar)
#if "selected_chat" in st.session_state:
 #   selected_chat = st.session_state["selected_chat"]
  #  st.subheader(f"Previously asked question: {selected_chat['question']}")
   # st.subheader("SQL Query:")
    #st.code(selected_chat['sql_query'], language='sql')
    #st.subheader("Executive Summary:")
    #st.write(selected_chat["summary"])
    #st.session_state["selected_chat"] = None  # Reset the selected chat to prevent repeated selection
#"""
