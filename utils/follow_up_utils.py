import streamlit as st
import re

def handle_follow_up_questions(state,progress_bar,update_follow_up_question):
    st.subheader("Executive Summary")
    st.write(state["answer"])
    progress_bar.progress(90)
    st.subheader("Generated SQL Query")
    st.code(state['query'], language='sql')
    progress_bar.progress(100)

    statement, yes_column = st.columns([1, 1])
    statement.write("Do you have a follow-up question?")
    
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
        cleaned_questions = [re.sub(r'^\d+\.', '', q).strip() for q in questions]
        cols = st.columns(len(cleaned_questions))
        for idx, question in enumerate(cleaned_questions):
            with cols[idx]:
                st.button(question, on_click=update_follow_up_question, args=[question])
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
