import streamlit as st
import boto3
import os
from datetime import datetime
from langchain_community.tools.sql_database.tool import SQLDatabase
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

@st.cache_resource(show_spinner=False)
def generate_athena_conn_string(region=None, glue_db_name=None, glue_databucket_name=None):
    # Use environment variables if parameters not provided
    if region is None:
        region = os.getenv("AWS_REGION", "us-east-1")
    if glue_db_name is None:
        glue_db_name = os.getenv("GLUE_DB_NAME", "arc-genbi-poc-db")
    if glue_databucket_name is None:
        glue_databucket_name = os.getenv("GLUE_DATABUCKET_NAME", "arc-genbi-poc-01")
    
    connathena = f"athena.{region}.amazonaws.com"
    portathena = '443'
    schemaathena = glue_db_name
    random_string = datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
    s3stagingathena = f's3://{glue_databucket_name}/athenaresults/{random_string}'
    wkgrpathena = 'primary'
    connection_string = (
        f"awsathena+rest://@{connathena}:{portathena}/{schemaathena}"
        f"?s3_staging_dir={s3stagingathena}&work_group={wkgrpathena}"
    )
    db = SQLDatabase.from_uri(connection_string)
    return db, s3stagingathena

@st.cache_data(show_spinner=False, ttl=600)  # Cache invalidates every 10 minutes
def get_athena_databases(region_name=None):
    # Use environment variable if region not provided
    if region_name is None:
        region_name = os.getenv("AWS_REGION", "us-east-1")
    
    # Configure boto3 client with environment variables
    client = boto3.client(
        'athena', 
        region_name=region_name,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY")
    )
    
    try:
        # Send request to Athena to list databases
        response = client.list_databases(CatalogName='AwsDataCatalog')  # Default catalog name
        # Extract and return the list of database names
        databases = [db['Name'] for db in response['DatabaseList']]
        return databases
    except Exception as e:
        raise RuntimeError(f"Error fetching Athena databases: {e}")
    
def get_athena_tables(database_name="arc-genbi-poc-db", region_name=None):
    # Use environment variable if region not provided
    if region_name is None:
        region_name = os.getenv("AWS_REGION", "us-east-1")
    
    # Configure boto3 client with environment variables
    client = boto3.client(
        'athena', 
        region_name=region_name,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY")
    )
    
    try:
        # Send request to Athena to list tables in the specified database
        response = client.list_table_metadata(
            CatalogName='AwsDataCatalog',
            DatabaseName=database_name
        )
        # Extract and return the list of table names
        tables = [table['Name'] for table in response['TableMetadataList']]
        return tables
    except Exception as e:
        raise RuntimeError(f"Error fetching tables from Athena database '{database_name}': {e}")