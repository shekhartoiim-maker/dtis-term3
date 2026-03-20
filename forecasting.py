from prophet import Prophet

def forecast_demand(product_df):

    data = product_df[['date','demand']].copy()
    data.columns = ['ds','y']

    model = Prophet()
    model.fit(data)

    future = model.make_future_dataframe(periods=30)
    forecast = model.predict(future)

    return forecast