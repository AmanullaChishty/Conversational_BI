import json
import re, ast
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import boto3, os, time, botocore
import langchain
import streamlit as st
import traceback
import random
import pickle
import sqlite3

from langchain_aws import ChatBedrock
from datetime import datetime
from collections import defaultdict
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.tools.sql_database.tool import QuerySQLDatabaseTool
from langchain.cache import InMemoryCache
from anthropic import Anthropic

langchain.llm_cache = InMemoryCache()

def calculate_cost(input_, output_, usage_metadata=None, schema=None):
    def create_dict(msg):
        return {
        "model":"claude-3-5-sonnet-20240620",
        "messages":[
            {"role": "user", 
             "content": msg}
        ]
        }
    base_model_id = "anthropic.claude-3-5-sonnet-20240620-v1:0"
    if usage_metadata is None:
        params_input = create_dict(input_)
        params_output = create_dict(output_)
        if schema is not None:
            params_input.update( 
                {
                    "tools":[
                        schema
                    ]
                }
            )
        #return params_input
        client = Anthropic(
            api_key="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"
        )
        input_token_count = client.messages.count_tokens(**params_input)
        prompt_tokens = input_token_count.input_tokens
        output_token_count = client.messages.count_tokens(**params_output)
        output_tokens = output_token_count.input_tokens
        total_tokens = prompt_tokens + output_tokens
    else:
        prompt_tokens = usage_metadata['input_tokens']
        output_tokens = usage_metadata['output_tokens']
        total_tokens = usage_metadata['total_tokens']
    MODEL_COST_PER_1K_INPUT_TOKENS = {
        "anthropic.claude-instant-v1": 0.0008,
        "anthropic.claude-v2": 0.008,
        "anthropic.claude-v2:1": 0.008,
        "anthropic.claude-3-sonnet-20240229-v1:0": 0.003,
        "anthropic.claude-3-5-sonnet-20240620-v1:0": 0.003,
        "anthropic.claude-3-5-sonnet-20241022-v2:0": 0.003,
        "anthropic.claude-3-haiku-20240307-v1:0": 0.00025,
        "anthropic.claude-3-opus-20240229-v1:0": 0.015,
        "anthropic.claude-3-5-haiku-20241022-v1:0": 0.0008,
    }

    MODEL_COST_PER_1K_OUTPUT_TOKENS = {
        "anthropic.claude-instant-v1": 0.0024,
        "anthropic.claude-v2": 0.024,
        "anthropic.claude-v2:1": 0.024,
        "anthropic.claude-3-sonnet-20240229-v1:0": 0.015,
        "anthropic.claude-3-5-sonnet-20240620-v1:0": 0.015,
        "anthropic.claude-3-5-sonnet-20241022-v2:0": 0.015,
        "anthropic.claude-3-haiku-20240307-v1:0": 0.00125,
        "anthropic.claude-3-opus-20240229-v1:0": 0.075,
        "anthropic.claude-3-5-haiku-20241022-v1:0": 0.004,
    }
    cost = (
        (prompt_tokens / 1000) * MODEL_COST_PER_1K_INPUT_TOKENS[base_model_id] +
        (output_tokens / 1000) * MODEL_COST_PER_1K_OUTPUT_TOKENS[base_model_id]
    )
    return {
        "input_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "cost": cost    
    }

def update_cost_table(data, db_name="llm_costs.db"):
    conn = sqlite3.connect(db_name)
    c = conn.cursor()

    # The data is a dictionary, so unpack the values and format them
    c.execute('''
        INSERT OR REPLACE INTO cost_table (
            Load_Timestamp,
            user_query,
            Process,
            input_tokens,
            output_tokens,
            total_tokens,
            cost
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        data['Load_Timestamp'],
        data['user_query'],
        data['Process'],
        data['input_tokens'],
        data['output_tokens'],
        data['total_tokens'],
        data['cost']
    ))

    # Commit changes and close the connection
    conn.commit()
    conn.close()

@st.cache_resource(show_spinner=False)
def generate_athena_conn_string(region, glue_db_name, glue_databucket_name):
    connathena=f"athena.{region}.amazonaws.com" 
    portathena='443' 
    schemaathena=glue_db_name
    random_string = datetime.now().strftime("%Y-%m-%d-%h-%m-%s")
    s3stagingathena=f's3://{glue_databucket_name}/athenaresults/{random_string}'
    wkgrpathena='primary'
    connection_string = f"awsathena+rest://@{connathena}:{portathena}/{schemaathena}?s3_staging_dir={s3stagingathena}/&work_group={wkgrpathena}"
    db = SQLDatabase.from_uri(connection_string)
    return db, s3stagingathena
    
@st.cache_resource(show_spinner=False)
def structured_llm(schema):
    model_parameter = {"temperature": 0.0, "top_p": .5, "max_tokens_to_sample": 2000}
    modelId = "anthropic.claude-3-5-sonnet-20240620-v1:0"
    llm = ChatBedrock(
        model_id=modelId,
        model_kwargs=model_parameter,
        beta_use_converse_api=True
    )
    s_llm = llm.with_structured_output(schema)
    return llm, s_llm

@st.cache_data(show_spinner=False)
def generate_prompt(user_query, _db):
    
    global state 
    state = dict()
    state['question'] = user_query
    
    system_prompt = """You are an Amazon Athena query expert whose output is a valid sql query. You are given following Instructions for building the AWS Athena query.
    <Instructions>
    Read database schema inside the <database_schema></database_schema> tags which contains a list of table names and their metadata to do the following:
    1. Create a syntactically correct Amazon Athena query to answer the question.
    2. For tables with partitions, include the filters on the relevant partition columns.
    3. Include only relevant columns for the given question.
    4. Use only the column names that are listed in the schema description. 
    5. Qualify column names with the table name.
    6. Avoid joins to a table if there is no column is required from the table.
    7. Convert Strings to Date type while filtering on Date type columns
    8. Never query for all the columns from a specific table, only ask for a few relevant columns given the question.
    9. Never limit the records i.e. avoid using the LIMIT clause.
    10. Athena Date and Time Functions Best Practice:
            - Use date_diff() for Date Differences: date_diff(unit, date1, date2) returns the difference between two dates in the specified unit ('day', 'month', 'year', etc.).
                Example: `date_diff('day', CAST(m.dob AS DATE), CURRENT_DATE)`
            - Avoid Using YEAR Directly: Athena does not support DATEDIFF(YEAR, ...). Instead, use date_diff('day', ...) and divide by 365 for approximate years.
            - Calculating Age in Years: To calculate the difference in years (age), use: `CAST(date_diff('day', CAST(m.dob AS DATE), CURRENT_DATE) / 365 AS INT) AS age`
            - Handling Date Formats: Ensure proper casting when working with dates (CAST(date AS DATE)). Athena recognizes DATE as the date type format (YYYY-MM-DD).
            - Precision for Exact Year Difference: For more precise age calculation, you might want to account for months and days by calculating the difference in months or using date_add.
    11. Also note that in Athena backquoted identifiers are not supported use double quotes to quote identifiers. For example if you have a column reference like `size (kb)`, it should be referenced as "size (kb)".
    </Instructions>

    Only use the following tables:
    {table_info}
    """

    user_prompt = """Question: {user_query}"""

    template = ChatPromptTemplate([
        ("system", system_prompt),
        ("human", user_prompt)
    ])

    prompt = \
    template.invoke({
                "dialect": _db.dialect,
                "table_info": _db.get_table_info(),
                "user_query": user_query,
            })
    return prompt

def fix_sql_query(sql_query, error, s_llm, schema, user_query):
    query_fix_prompt = f"""
    Here's a SQL Query generated by you to run through AWS Athena Engine:
    {sql_query}
    
    But the query encountered the following error:
    
    {error}
    
    <Instructions>
    Please fix the query and return a query that even works with low quality data contained in the tables.
    If the issue is related to casting errors on date like columns and is most likely due to date not being stored in a proper format to allow proper casting into date type, still find the best workaround to frame a query that even works with the kind of dates show in the error. For example, here is one common casting error: 
    INVALID_CAST_ARGUMENT: Value cannot be cast to date: 20210307.
    Frame the query in such a way that even the dates shown in the error can be handled.
    </Instructions>
    """
    fixed_query = s_llm.invoke(query_fix_prompt)
    time_st = datetime.now().strftime('%y-%m-%d-%H-%M-%S')
    starter_dict = {
            "Load_Timestamp":time_st,
            "user_query": user_query,
            "Process": "fix_sql_code"
        }
    tokens_dict = calculate_cost(query_fix_prompt, fixed_query['query'], schema=schema)
    starter_dict.update(tokens_dict)
    update_cost_table(starter_dict)
    return fixed_query['query']
    
@st.cache_data(show_spinner=False)
def run_llm_chain(user_query, _prompt, _llm, _s_llm, region, glue_db_name, glue_databucket_name, schema): #, _progress_bar):
    # Limit execution of query inside llm execution scope
    if user_query is not None:
        print(">>Entering Chain...............................")
        def execute_query(state):
            """Execute SQL query."""
            execute_query_tool = QuerySQLDatabaseTool(db=db)
            return execute_query_tool.invoke(state["query"])
        # Limit generation of summary inside llm execution scope
        def generate_answer(state, too_long_exception=False, print_prompt=False):
            """Answer question using retrieved information as context."""
            prompt = (
                "Given the following user question, corresponding SQL query, "
                "and SQL result, answer the user question. It should look like an executive summary helping the reader understand the data trends and gain key insights."
                "\n\n"
                f'Question: {state["question"]}\n\n'
                f'SQL Query: {state["query"]}\n\n'
                f'SQL Result: {state["result"]}'    
            )
            prompt += "\n\nThe result set is clipped to show only first 100 records as it is too long." if too_long_exception else ""
            if print_prompt:
                print(prompt)
            response = _llm.invoke(prompt)
            time_st = datetime.now().strftime('%y-%m-%d-%H-%M-%S')
            starter_dict = {
                    "Load_Timestamp":time_st,
                    "user_query": user_query,
                    "Process": "generate_answer"
                }
            tokens_dict = calculate_cost(prompt, response.content, usage_metadata=response.usage_metadata)
            starter_dict.update(tokens_dict)
            update_cost_table(starter_dict)
            if print_prompt:
                print(response.content)
            return response.content
        print("User Query: ")
        print("===================\n", state["question"]) 
        # Invoke the structured LLM to generate SQL query
        start_time = time.time()
        generated_output_dict = _s_llm.invoke(_prompt)
        time_st = datetime.now().strftime('%y-%m-%d-%H-%M-%S')
        starter_dict = {
                "Load_Timestamp":time_st,
                "user_query": user_query,
                "Process": "generate_query"
            }
        tokens_dict = calculate_cost(_prompt.to_string(), " ".join([generated_output_dict['query'], generated_output_dict['related_questions']]), schema=schema)
        starter_dict.update(tokens_dict)
        update_cost_table(starter_dict)
        state['query'] = generated_output_dict['query']
        state['related_questions'] = generated_output_dict['related_questions']
        #_progress_bar.progress(20)
        end_time = time.time()
        print(f"\n\nGenerated SQL Query ({round(end_time - start_time, 2)}s): ")
        print("===================\n", state['query']) 
        with open("query.txt", "w") as f:
            f.write(state['query'])
        # Establish Connection with athena
        start_time = time.time()
        db, s3stagingathena = generate_athena_conn_string(region, glue_db_name, glue_databucket_name)
        #_progress_bar.progress(30)
        end_time = time.time()
        print(f"\n\nConnected to DB ({round(end_time - start_time, 2)}s)")
        # Execute Query
        start_time = time.time()
        state["result"] = execute_query(state)
        state['result'] = state['result'].replace('nan', 'np.nan')
        state['result'] = state['result'].replace("None", "0")
        if 'error' in state['result'].lower():
            print("Regenerating Query as Error Encountered in the first query.....\n")
            print(state['result'])
            error = state['result']
            state['query'] = fix_sql_query(state['query'], error, _s_llm, schema, user_query)
            print("Here's the fixed query:\n")
            print(state['query'])
            state["result"] = execute_query(state)
        if state["result"] == '':
            state["result"] = "No Records"
        print("State of the Result Set: ", state["result"])
        #_progress_bar.progress(40)
        end_time = time.time()
        print(f"\n\nQuery Execution Done ({round(end_time - start_time, 2)}s): ", 
              f"Query Results CSV saved to: {s3stagingathena}")
        start_time = time.time()
        try:
            state["answer"] = generate_answer(state)
            #_progress_bar.progress(50)
        except Exception as e:
            if 'too long' in str(e):
                #new_state = state.copy()
                with open('result_set_unclipped.pkl', 'wb') as f:
                    pickle.dump(eval(state['result']), f)
                clipped_result = eval(state['result'])[:100]
                random.shuffle(clipped_result)
                state['result'] = str(clipped_result)
                state["answer"] = generate_answer(state, too_long_exception=True, print_prompt=True)
                state['clipped'] = True
                #_progress_bar.progress(50)
            else:
                raise Exception
        end_time = time.time()
        print(f"\n\nExecutive Summary with Key Insights ({round(end_time - start_time, 2)}s):")
        print("=====================================\n", state['answer'])
        return state
    
@st.cache_data(show_spinner=False)
def generate_plotly_code_from_bedrock(_llm, upstream_data):
    prompt = f"""
    You are an assistant that only generates Python code for Plotly visualizations, without any extra explanations. Give only python code no explanation.

    You might use the following information to better generate the plots:
    
    Question: 
    {upstream_data['question']}
    
    SQL Query: 
    {upstream_data['query']}
    
    Result: 
    {upstream_data['result']}
    
    <Instructions>
    1. Please generate Python code using Plotly to create visualizations that best describe the above provided dataset details. 
    If you are too confused about what kind kind of charts to begin with, consider the following:
        a.) A **bar chart**. It may or maynot overlay **line charts** upon it.
        b.) A **scatter plot**.
    2. Add text annotations to highlight values from each bar in the bar chart to increase the readibility of the bar chart but don't do that if the values of the bar are very close.
    In cases where the bars have values close to each other, use a horizontal alignment of the bars uch that the text annotations at each bar is clearly visible.
    3. In addition to the above mentioned plot, please be creative about other kind of charts you could generate for the given scenario. Also, make the charts look visually appealing just like how one would see in a Power-BI or a AWS QuickSight App but avoid merging all generated figure objects into a subplot.
    4. Provide dropdowns and time buttons wherever possible, giving the end user more control over the generated charts.
    5. Please ensure to give only python code which can be directly executed by exec() function to generate plotly visualizations. Do not give any additional text for explaination, just the python code snippet for execution.
    6. Also make sure to name each Figure objects differently i.e. if the Figure object for bar chart is stored in `fig`, then the Figure object for scatter plot should be stored in a different variable called `fig2` or something else. The idea is to not use the same variable name `fig` again.
    7. This is a must- After all import statements at the beginning of the program, add the following code:
        ```
        import pickle
        with open('state.pkl', 'rb') as f:
            state = pickle.load(f)
        ```
    8. This is a must- Towards the end of the code, collect all Figure objects into a single list called `fig_list`. For instance if fig1, fig2 and fig3 are created then `fig_list = [fig1, fig2, fig3]`.
    9. If you are confused about the how to extract the data provided in the `Result` section above, please know that the data is stored as a key-value pair in a dictionary called `state` under a key called `result`.
    But please ensure that you are making direct references to `state['result']` wherever needed instead of assigning it to any variable. 
    10. Please ensure that you don't use the keyword `state` as a variable for defining an iterable in a for loop as the `keyword` state is a dictionary containing important data and we want it to persist throughout the program without changing its type and value.
    11. Please DON'T create animated bubble charts. No animation powered charts are required.
    12. If you generate a choropleth map, please add state labels to the map to for easy navigation through the map.
    </Instructions>
    """
    schema = {
            "name": "FixedPlotlyCode",
            "description": "A syntactically and logically valid Python Code which can be directly executed by exec() function with no additional text for explaination.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "code": {"type": "string"},
                },
                "required": ["code"]
            }
        }

    # Applying the output schema definition to LLM
    _, plotly_llm = structured_llm(schema)
    response = plotly_llm.invoke(prompt)
    time_st = datetime.now().strftime('%y-%m-%d-%H-%M-%S')
    starter_dict = {
            "Load_Timestamp":time_st,
            "user_query": upstream_data['question'],
            "Process": "generate_plotly_code"
        }
    tokens_dict = calculate_cost(prompt, response['code'], schema=schema)
    starter_dict.update(tokens_dict)
    update_cost_table(starter_dict)
    return response["code"]

def debug_code(plotly_code, error, _llm, user_query, use_refined_prompt=False):
    prompt = (
        "Given the Plotly Code and the corresponding error encountered while execution."
        "Please re-generate the full code after fixing all errors and give only python code which can be directly executed by exec() function.\n\n"
        "Plotly Code:\n"
        f'{plotly_code}'
        "\n\nError:\n"
        f"{error['error']}"
)
    prompt+="""\n\n<Instructions>
    1. Please ensure to give only python code which can be directly executed by exec() function to generate plotly visualizations. Do not give any additional text for explaination, just the python code snippet for execution.
    2. Also make sure to name each Figure objects differently i.e. if the Figure object for bar chart is stored in `fig`, then the Figure object for scatter plot should be stored in a different variable called `fig2` or something else. 
    The idea is to not use the same variable name `fig` again.
    3. If you are confused about the how to extract the data provided in the `Result` section above, please know that the data is stored as a key-value pair in a dictionary called `state` under a key called `result`.
    But please ensure that you are making direct references to `state['result']` wherever needed instead of assigning it to any variable. 
    4. Please ensure that you don't use the keyword `state` as a variable for defining an iterable in a for loop as the `keyword` state is a dictionary containing important data and we want it to persist throughout the program without changing its type and value.
    </Instructions>"""
    errror_help_prompt = f"""
        Following is the code used to execute plotly code generated by an LLM:
        ```
        #Executes the given Plotly code and returns any generated Plotly figure objects.
        def execute_plotly_code(python_code, state=None):
        
            # Clean the code to remove unnecessary markdown and replace 'null' with 'None'
            python_code = re.sub(r'```python\n?', '', python_code)  # Removes the opening triple backticks and "python" keyword
            plotly_code = re.sub(r'```', '', python_code)  # Removes the closing triple backticks
        
            try:
                print("Executing the Plotly code:")
                print(plotly_code)
                
                # Create a local dictionary to capture any objects created by the executed code
                local_vars = {{}}
        
                # Safely execute the code with 'state' passed in as part of the environment
                exec(plotly_code, {{'state': state, 'go': go, 'datetime':datetime}}, local_vars)
        
                # Check if there is a Plotly figure generated in the local_vars
                plotly_fig = []
                for var_name, var_value in local_vars.items():
                    # Check if the variable is a Plotly figure
                    if isinstance(var_value, go.Figure):
                        plotly_fig.append(var_value)
        
                print("Execution complete.")
                
                return plotly_fig, local_vars  # Return both the figures and local variables to help debug
        
            except SyntaxError as e:
                print(f"Syntax Error: {{e}}")
                print("Full Traceback Details: ", traceback.format_exc())
                return {{'error': f"{{traceback.format_exc()}}"}}, None
            except Exception as e:
                print(f"Error executing the code: {{e}}")
                print("Full Traceback Details: ", traceback.format_exc())
                return {{'error': f"{{traceback.format_exc()}}"}}, None
        ```
        
        Now following is the code generated by the LLM and returned as multiline python string,
        
        ```python
        {plotly_code}
        ```
        Finally, following is the code block incorporated as part of a script called app.py that calls the `execute_plotly_code` function:
        ```
        st.write("Executing the generated Python code to render visualizations...")
        plotly_fig, local_vars = execute_plotly_code(python_code, state)  # Get the figure returned by the function
        i = 60
        while isinstance(plotly_fig, dict):
            print("Regenerating Plotly Code......")
            rectified_python_code = debug_code(python_code, plotly_fig, llm)
            print(f"Rectified Code: {{rectified_python_code}}")
            plotly_fig, local_vars = execute_plotly_code(rectified_python_code, state)
            i+=1
            progress_bar.progress(i)
            if i == 80:
                break
        progress_bar.progress(80)
        ```
        The `execute_plotly_code` keeps returning the following traceback, hindering the execution of the plotly code:
        ```
        {error['error']}
        ```
        
        <Instructions>
        How can I fix the code such that I don't see this error anymore for the above generated code?
        Consider th following while generating the new code:
         1. Please ensure to give only python code which can be directly executed by exec() function to generate plotly visualizations. Do not give any additional text for explaination, just the python code snippet for execution.
         2. Also make sure to name each Figure objects differently i.e. if the Figure object for bar chart is stored in `fig`, then the Figure object for scatter plot should be stored in a different variable called `fig2` or something else. 
         The idea is to not use the same variable name `fig` again.
         3. If you are confused about the how to extract the data provided in the `Result` section above, please know that the data is stored as a key-value pair in a dictionary called `state` under a key called `result`.
         But please ensure that you are making direct references to `state['result']` wherever needed instead of assigning it to any variable. 
         4. Please ensure that you don't use the keyword `state` as a variable for defining an iterable in a for loop as the `keyword` state is a dictionary containing important data and we want it to persist throughout the program without changing its type and value.
        </Instructions>
        """
    schema = {
            "name": "FixedPlotlyCode",
            "description": "A syntactically and logically valid Python Code which can be directly executed by exec() function with no additional text for explaination.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "code": {"type": "string"},
                },
                "required": ["code"]
            }
        }

    # Applying the output schema definition to LLM
    _, plotly_llm = structured_llm(schema)
    if use_refined_prompt:
        prompt = errror_help_prompt
    response = plotly_llm.invoke(prompt)
    time_st = datetime.now().strftime('%y-%m-%d-%H-%M-%S')
    starter_dict = {
            "Load_Timestamp": time_st,
            "user_query": user_query,
            "Process": "debug_plotly_code"
        }
    tokens_dict = calculate_cost(prompt, response['code'], schema=schema)
    starter_dict.update(tokens_dict)
    update_cost_table(starter_dict)
    return response["code"]

@st.cache_data(show_spinner=False)
def execute_plotly_code_v2(user_query, python_code, state):
    if user_query is not None:
        python_code = re.sub(r'```python\n?', '', python_code)  # Removes the opening triple backticks and "python" keyword
        plotly_code = re.sub(r'```', '', python_code)
        print("Executing Plotly Code.................")
        print(plotly_code)
        with open("plotly_fig_code.py", "w") as file:
            file.write(str(plotly_code))
        time.sleep(1)
        with open("state.pkl", "wb") as f:
            pickle.dump(state, f)
        time.sleep(1)
        try:
            from plotly_fig_code import fig_list
            return fig_list
        except Exception as e:
            print(f"Error executing the code: {e}")
            print("Full Traceback Details: ", traceback.format_exc())
            return {'error': f"{traceback.format_exc()}"} 

def execute_plotly_code(python_code, state=None):
    """
    Executes the given Plotly code and returns any generated Plotly figure objects.
    """
    # Clean the code to remove unnecessary markdown and replace 'null' with 'None'
    python_code = re.sub(r'```python\n?', '', python_code)  # Removes the opening triple backticks and "python" keyword
    plotly_code = re.sub(r'```', '', python_code)  # Removes the closing triple backticks

    try:
        print("Executing the Plotly code:")
        print(plotly_code)
        
        # Create a local dictionary to capture any objects created by the executed code
        local_vars = {}

        # Safely execute the code with 'state' passed in as part of the environment
        exec(plotly_code, {'state': state, 'go': go, 'datetime':datetime, 'defaultdict': defaultdict}, local_vars)

        # Check if there is a Plotly figure generated in the local_vars
        plotly_fig = []
        for var_name, var_value in local_vars.items():
            # Check if the variable is a Plotly figure
            if isinstance(var_value, go.Figure):
                plotly_fig.append(var_value)

        print("Execution complete.")
        
        return plotly_fig, local_vars  # Return both the figures and local variables to help debug

    except SyntaxError as e:
        print(f"Syntax Error: {e}")
        print("Full Traceback Details: ", traceback.format_exc())
        return {'error': f"{traceback.format_exc()}"}, None
    except Exception as e:
        print(f"Error executing the code: {e}")
        print("Full Traceback Details: ", traceback.format_exc())
        return {'error': f"{traceback.format_exc()}"}, None 

@st.cache_data(show_spinner=False)
def generate_questions_from_schema(glue_db_name, _db, _llm):
    if glue_db_name is not None:
        questions_prompt = \
        f"""Given the following table/metadata info pertaining to a database:
        
        Kindly suggest some good analytical questions worth looking into, unleashing and uncovering hidden insights from the data contained in the database.
        Avoid mentioning any column names in the questions. 
        The questions could be such that they may or may not require complex joins if more than one table is present in the database, but the key focus is to be able come up with quality questions that help uncover great insights and reports from the datasets. 
        Please only return the list of questions as a valid Python list with no additional text (e.g., ["Question 1", "Question 2", "Question 3"]).
        
        ```
        {_db.get_table_info()}
        ```
        """
        ans = _llm.invoke(questions_prompt)
        time_st = datetime.now().strftime('%y-%m-%d-%H-%M-%S')
        starter_dict = {
                "Load_Timestamp":time_st,
                "user_query": glue_db_name,
                "Process": "generate_sample_questions"
            }
        tokens_dict = calculate_cost(questions_prompt, ans.content, usage_metadata=ans.usage_metadata)
        starter_dict.update(tokens_dict)
        update_cost_table(starter_dict)
        try:
            return ast.literal_eval(ans.content)
        except Exception as e:
            return f"Questions List Parse Error: {str(e)}"
        
@st.cache_data(show_spinner=False)
def get_athena_databases():
    client = boto3.client('athena', region_name='us-east-1')
    try:
        # Send request to Athena to list databases
        response = client.list_databases(
            CatalogName='AwsDataCatalog'  # Default catalog name
        )
        # Extract and return the list of database names
        databases = [db['Name'] for db in response['DatabaseList']]
        return databases
    except Exception as e:
        return f"Error fetching Athena databases: {e}"
        
if __name__ == "__main__":
    # Defining all variables for metadata db/table metadata extraction and db connection
    glue_databucket_name = 'arc-genbi-poc'
    glue_db_name='arc-genbi-poc-db'
    glue_crawler_name=glue_db_name+'-crawler'
    region=os.getenv("AWS_REGION")
    # Configuring output schema for formatting output response of the upstream LLM for text-2-sql conversion
    schema = {
                "name": "QueryOutput",
                "description": "A syntactically valid SQL Query",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                    },
                    "required": ["query"]
                }
            }

    # Applying the output schema definition to LLM
    llm, s_llm = structured_llm(schema)
    # Fire the user query
    user_query = "What proportion of positive test cases resulted in hospitliazations and eventually leading to death?"
    # Generate database object
    db, _ = generate_athena_conn_string(region, glue_db_name, glue_databucket_name)
    # Generate prompt with update table schema
    test_prompt = generate_prompt(user_query, db)
    # Run the LLM chain to generate the SQL query, execute the query and generate the execute the executive summary
    state = run_llm_chain(test_prompt, llm, s_llm)
    # Generate the Plotly code to visualize the genearted result set
    python_code = generate_plotly_code_from_bedrock(llm, state)
    # Genearte Plots
    execute_plotly_code(python_code)