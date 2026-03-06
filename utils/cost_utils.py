import sqlite3
from anthropic import Anthropic
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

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
            api_key=os.getenv("ANTHROPIC_API_KEY")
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
    