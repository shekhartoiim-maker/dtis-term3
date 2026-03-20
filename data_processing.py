import pandas as pd

def load_data(file):
    df = pd.read_excel(file)
    return df

def preprocess(df):
    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date')
    return df