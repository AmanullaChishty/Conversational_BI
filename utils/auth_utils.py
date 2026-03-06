import streamlit as st
from utils.auth_db_utils import AuthSystem

auth = AuthSystem()  # :contentReference[oaicite:0]{index=0}

def show_login():
    st.title("🔒 Login")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        success, user = auth.authenticate_user(email, password)
        if success:
            st.session_state.logged_in = True
            st.session_state.user_id = user["user_id"]
            st.session_state.user_info = user
             # pull their persona (if it exists)
            persona = auth.get_user_persona(user["user_id"])
            if persona:
                st.session_state.persona = persona
                st.session_state.persona_set = True
            else:
                st.session_state.persona_set = False

            st.success(f"Welcome back, {user.get('first_name','')}!")
            st.rerun()
        else:
            st.error("❌ Invalid email or password")

def show_persona_form():
    st.title("👤 Set Your Persona")
    # you can extend these to selects if you have fixed lists
    job_title  = st.text_input("Job Title")
    department = st.selectbox("Department", ["development", "marketing", "finance", "it"])
    if st.button("Save Persona"):
        persona = {"job_title": job_title, "department": department}
        ok = auth.save_user_persona(st.session_state.user_id, persona)
        if ok:
            st.session_state.persona = persona
            st.session_state.persona_set = True
            st.success("Persona saved!")
        else:
            st.error("Failed to save persona, please try again.")
        st.rerun() 
            

