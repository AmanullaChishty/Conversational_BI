import streamlit as st
import base64
from PIL import Image

def set_page_layout():
    st.set_page_config(
        page_title="Conversational BI Analytics",
        page_icon=":bar_chart:",
        layout="wide"
    )

def render_header(logo_path):
    image = Image.open(logo_path)
    image.save("logo_temp.png")
    with open("logo_temp.png", "rb") as image_file:
        encoded_logo = base64.b64encode(image_file.read()).decode()
    st.markdown(f"""
        <style>
            .title {{
                font-size: 40px;
                font-weight: bold;
                color: navy;
                background-color: #f5f5dc;
                text-align: left;
                padding: 20px 20px;
                border-radius: 8px;
                display: flex;
                align-items: center;
                margin-bottom: 20px;
            }}
            .logo {{
                width: 50px;
                margin-right: 20px;
            }}
        </style>
        <div class="title">
            <img src="data:image/png;base64,{encoded_logo}" class="logo" />
            Conversational BI Analytics
        </div>
    """, unsafe_allow_html=True)
    st.write("Welcome to the Conversational BI Analytics application. Ask your question, and we will generate SQL queries, summaries, and plots!")
    

def render_sidebar(logo_path):
    # Get persona info from session state
    st.sidebar.image(logo_path, width=200,use_container_width=False)
    persona_info = st.session_state.get('persona', {})
    user_info = st.session_state.get('user_info', {})
    first_name = user_info.get('first_name', 'User')
    last_name = user_info.get('last_name', 'N/A')
    job_title = persona_info.get('job_title', 'N/A')
    department = persona_info.get('department', 'N/A')
    
    with st.sidebar.expander(f"👤 **{first_name} {last_name}**", expanded=False):
        st.write(f"**Job Title:** {job_title}")
        st.write(f"**Department:** {department}")
        if st.button("Logout",icon="🔚", key="sidebar_logout_btn",use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.session_state.logged_in = False
            st.session_state.persona_set = False
            st.success("Successfully logged out!")
            st.rerun()
    # st.sidebar.markdown("---")
    
    
