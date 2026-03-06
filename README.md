# Conversational_BI

## To Start the Conversational BI Analytics App** ##

**From Sagemaker Studio**:

- Login to AWS Account, Navigate to Sagmaker --> Domains --> User-Pofile
- Launch JupyterLab Space/Studio Classic App --> Choose any notebook instance
- Open System Terminal & Run the following commands step-by-step:
   - `git clone https://CT-Arc-DE@dev.azure.com/CT-Arc-DE/CT-Arc-DE/_git/CT-Arc-DE`
   - `cd CT-Arc-DE/Conversational-BI-Analytics`
   - `pip install -r requirements.txt`
   - Test Streamlit: `streamlit --version`
   - Now Launch the app: `streamlit run app.py`
   - Note the `{Port_Number}` followed by the `localhost` keyword.
- Copy the jupyter URL till `default` from above. An example URL is `https://0jwtuofpvzgrvct.studio.us-east-1.sagemaker.aws/jupyterlab/default/`
- Add `proxy/{Port_Number}/` to the above URL. For instance if the streamlit app gets launched at `https://localhost/8501/`, the app can be accessed from `https://0jwtuofpvzgrvct.studio.us-east-1.sagemaker.aws/jupyterlab/default/proxy/8501/` as per the example URL mentioned above.

**From Local Environment**:

- Configure AWS Credentials using `aws` cli.
- Start a Virtual Environment:
    - `python -m venv conv-bi-analytics`
    - Activate the environment: `cd conv-bi-analytics` --> `\Scripts\Activate`
- Clone the repository:
    - `git clone https://CT-Arc-DE@dev.azure.com/CT-Arc-DE/CT-Arc-DE/_git/CT-Arc-DE`
    - `cd CT-Arc-DE/Conversational-BI-Analytics`
- Setup Environment: `pip install -r requirements.txt`
- Test Streamlit: `streamlit --version`
- Run the app: `streamlit run app.py`
- Access app at `https://localhost/8501/`