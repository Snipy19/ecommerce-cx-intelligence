"""Build two compact, independent Olist aggregates for browser cross-filtering."""
import argparse
import json
from zipfile import ZipFile

import pandas as pd

from import_olist import ROOT


def pack(frame, dimensions, measure):
    grouped = frame.groupby(dimensions, dropna=False)[measure].agg(["size", "sum"]).reset_index()
    labels = {}
    for name in dimensions:
        codes, levels = pd.factorize(grouped[name], sort=True)
        if (codes < 0).any():
            raise ValueError(f"Unmapped dimension {name}")
        labels[name] = levels.tolist()
        grouped[name] = codes
    return {"labels": labels, "rows": grouped.to_numpy(dtype=int).tolist()}


def build(archive):
    with ZipFile(archive) as z:
        def read(name, columns):
            return pd.read_csv(z.open(f"olist_{name}_dataset.csv"), usecols=columns.split())

        orders = read("orders", "order_id customer_id order_status order_purchase_timestamp order_delivered_customer_date order_estimated_delivery_date")
        customers = read("customers", "customer_id customer_unique_id customer_state")
        items = read("order_items", "order_id seller_id product_id price")
        sellers = read("sellers", "seller_id seller_city")
        products = read("products", "product_id product_category_name")
        names = pd.read_csv(z.open("product_category_name_translation.csv"))
        payments = read("order_payments", "order_id payment_type payment_value")
        reviews = read("order_reviews", "order_id review_score")

    orders = orders.merge(customers, validate="one_to_one")
    orders["month"] = orders.order_purchase_timestamp.str[:7]
    products = products.merge(names, how="left", validate="many_to_one")
    items = items.merge(products, how="left", validate="many_to_one")
    items["category"] = items.product_category_name_english.fillna(items.product_category_name).fillna("Unknown")
    items = items.merge(sellers, validate="many_to_one")
    items["seller_city"] = (items.seller_city.str.normalize("NFKD").str.encode("ascii", "ignore")
                            .str.decode("ascii").str.lower().str.split().str.join(" "))
    items = items.merge(orders[["order_id", "month", "customer_state"]], validate="many_to_one")
    items["cents"] = (items.price * 100).round().astype(int)
    totals = items.groupby("seller_id").cents.sum().sort_values(ascending=False, kind="stable")
    items["seller"] = items.seller_id.map({s: f"Seller {i:04d}" for i, s in enumerate(totals.index, 1)})
    if len(items) != 112650 or items.cents.sum() != 1359164370:
        raise ValueError("Item reconciliation failed")

    orders["cents"] = orders.order_id.map(payments.groupby("order_id").payment_value.sum()).fillna(0).mul(100).round().astype(int)
    methods = payments.groupby("order_id").payment_type.agg(["first", "nunique"])
    orders["payment"] = orders.order_id.map(methods["first"].where(methods["nunique"].eq(1), "Multiple")).fillna("Missing")
    orders["rating"] = orders.order_id.map(reviews.groupby("order_id").review_score.min().astype(str)).fillna("Missing")
    delivered = orders.order_status.eq("delivered")
    counts = orders[delivered].groupby("customer_unique_id").size()
    orders["buyer"] = orders.customer_unique_id.map(counts).fillna(0).clip(upper=2).map(
        {0: "No delivered orders", 1: "One delivered order", 2: "Repeat buyer"})
    arrival = orders.order_delivered_customer_date.str[:10]
    promise = orders.order_estimated_delivery_date.str[:10]
    orders["delivery"] = "Unassessed"
    eligible = delivered & arrival.notna() & promise.notna()
    orders.loc[eligible, "delivery"] = "On time"
    orders.loc[eligible & arrival.fillna("").gt(promise.fillna("")), "delivery"] = "Late"
    if len(orders) != 99441 or orders.cents.sum() != 1600887212:
        raise ValueError("Order reconciliation failed")

    return {
        "items": pack(items, ["month", "customer_state", "seller_city", "category", "seller"], "cents"),
        "orders": pack(orders, ["month", "payment", "order_status", "delivery", "rating", "buyer"], "cents"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    for key, data in build(parser.parse_args().archive).items():
        path = ROOT / f"web/data/olist-{key}-mix.json"
        path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        print(path.name, len(data["rows"]), path.stat().st_size)
