import streamlit as st
import pickle
from utils.prompt_utils import generate_plotly_code_from_bedrock, debug_code, execute_plotly_code_v2

def generate_and_render_visualizations(user_query, state, llm, progress_bar):
    st.subheader("Visualizations")
    python_code = generate_plotly_code_from_bedrock(llm, state)
    print("First Generated Python Code: \n", python_code)
    progress_bar.progress(65)
    if "clipped" in state.keys():
        if state["clipped"]:
            with open("result_set_unclipped.pkl", "rb") as f:  # Adjusted path to one folder up
                print("Loaded Full Data into the state dictionary.")
                state['result'] = pickle.load(f)
    progress_bar.progress(70)
    try:
        st.write("Executing the generated Python code to render visualizations...")
        i = 70
        use_refined_prompt = False
        plotly_fig = execute_plotly_code_v2(user_query, python_code, state)
        while isinstance(plotly_fig, dict):
            print("Regenerating Plotly Code......")
            rectified_python_code = debug_code(python_code, plotly_fig, llm, user_query, use_refined_prompt=use_refined_prompt)
            print(f"Rectified Code: {rectified_python_code}")
            plotly_fig = execute_plotly_code_v2(user_query, rectified_python_code, state)
            i += 1
            if i > 71:
                use_refined_prompt = True
            progress_bar.progress(i)
            if i == 80:
                break
        progress_bar.progress(80)
        if isinstance(plotly_fig, list):
            print("Plotly_fig is a list: ", plotly_fig)
        if len(plotly_fig) != 0:
            for fig in plotly_fig:  # Check if a Plotly figure is returned
                st.plotly_chart(fig)  # Render the figure using Streamlit
        else:
            st.error("No Plotly figure was generated.")
    except Exception as e:
        st.error(f"Error while executing the Plotly code: {e}")
