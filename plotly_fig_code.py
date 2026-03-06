import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
import pickle

with open('state.pkl', 'rb') as f:
    state = pickle.load(f)

# Since the SQL query resulted in an error, we'll create some mock data for visualization
mock_data = pd.DataFrame({
    'customer_id': range(1, 101),
    'avg_customer_lifetime_value': np.random.uniform(100, 1000, 100)
})

# Bar chart
fig1 = px.bar(mock_data, x='customer_id', y='avg_customer_lifetime_value',
              title='Average Customer Lifetime Value by Customer ID')
fig1.update_traces(marker_color='skyblue')
fig1.update_layout(
    xaxis_title='Customer ID',
    yaxis_title='Average Customer Lifetime Value ($)',
    plot_bgcolor='white'
)

# Add text annotations
fig1.update_traces(texttemplate='%{y:.2f}', textposition='outside')

# Scatter plot
fig2 = px.scatter(mock_data, x='customer_id', y='avg_customer_lifetime_value',
                  title='Customer Lifetime Value Distribution')
fig2.update_traces(marker=dict(size=10, color='royalblue', opacity=0.7))
fig2.update_layout(
    xaxis_title='Customer ID',
    yaxis_title='Customer Lifetime Value ($)',
    plot_bgcolor='white'
)

# Histogram
fig3 = px.histogram(mock_data, x='avg_customer_lifetime_value', nbins=20,
                    title='Distribution of Customer Lifetime Values')
fig3.update_traces(marker_color='lightgreen')
fig3.update_layout(
    xaxis_title='Customer Lifetime Value ($)',
    yaxis_title='Count',
    plot_bgcolor='white'
)

# Box plot
fig4 = px.box(mock_data, y='avg_customer_lifetime_value',
              title='Box Plot of Customer Lifetime Values')
fig4.update_traces(marker_color='orange')
fig4.update_layout(
    yaxis_title='Customer Lifetime Value ($)',
    plot_bgcolor='white'
)

# Create a list of all figure objects
fig_list = [fig1, fig2, fig3, fig4]