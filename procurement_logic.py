import math

# ---------- ORDER QUANTITY ----------
def calculate_order_quantity(forecast, current_stock):

    predicted_demand = forecast['yhat'][-30:].sum()

    required_qty = predicted_demand - current_stock

    if required_qty < 0:
        required_qty = 0

    return round(required_qty)


# ---------- EOQ (COST OPTIMIZATION) ----------
def calculate_eoq(demand, ordering_cost=500, holding_cost=5):

    if demand <= 0:
        return 0

    eoq = math.sqrt((2 * demand * ordering_cost) / holding_cost)

    return round(eoq)


# ---------- VENDOR SELECTION ----------
def select_best_vendor(row):

    vendors = ["alpha","beta","gamma","zeta","sigma"]

    best_vendor = None
    best_score = float('inf')

    for v in vendors:

        rate = row[f"{v}_rate"]
        delivery = row[f"{v}_delivery_time"]

        score = 0.6 * rate + 0.4 * delivery

        if score < best_score:
            best_score = score
            best_vendor = v.capitalize()

    return best_vendor, round(best_score, 2)