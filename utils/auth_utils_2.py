import streamlit as st

# --- Add Login and Persona Info ---
def show_login():
    st.sidebar.title("Login")
    username = st.sidebar.text_input("Username")
    password = st.sidebar.text_input("Password", type="password")
    login_btn = st.sidebar.button("Login")

    if login_btn:
        if username and password:  # Replace with actual credential check
            st.session_state.logged_in = True
            st.session_state.username = username
        else:
            st.sidebar.error("Please enter valid credentials")

def show_persona_form():
    st.sidebar.title("Persona Info")
    role = st.sidebar.selectbox("Your Role", ["Analyst", "Manager", "Data Scientist", "Executive"])
    # domain = st.sidebar.selectbox("Domain of Interest", ["Healthcare", "Finance", "Retail", "Other"])
    # st.session_state.persona = {"role": role, "domain": domain}
    st.session_state.persona = {"role": role}
    st.session_state.persona_set = True

# Initialize session state
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "persona_set" not in st.session_state:
    st.session_state.persona_set = False

