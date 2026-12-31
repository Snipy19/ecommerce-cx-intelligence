"""Create aggregate historical breakdowns. Identifiers and free text stay local."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from import_olist import ROOT


def records(frame):
    return json.loads(frame.reset_index().to_json(orient="records", double_precision=4))


def build(archive):
    with ZipFile(archive) as z:
        def read(name, cols):
            return pd.read_csv(z.open(f"olist_{name}_dataset.csv"), usecols=cols.split())
        orders = read("orders", "order_id customer_id order_status order_purchase_timestamp order_delivered_customer_date order_estimated_delivery_date")
        buyers = read("customers", "customer_id customer_unique_id customer_state")
        payments = read("order_payments", "order_id payment_type payment_value")
        items = read("order_items", "order_id seller_id product_id price")
        products = read("products", "product_id product_category_name")
        reviews = read("order_reviews", "order_id review_score review_comment_message")
        translations = pd.read_csv(z.open("product_category_name_translation.csv"))
    orders = orders.merge(buyers, validate="one_to_one", how="left")
    if orders.customer_unique_id.isna().any():
        raise ValueError("Missing customer mapping")
    for fact in (payments, items, reviews):
        if not fact.order_id.isin(orders.order_id).all():
            raise ValueError("Orphan order reference")
    orders["date"] = pd.to_datetime(orders.order_purchase_timestamp)
    orders["month"] = orders.date.dt.strftime("%Y-%m")
    delivered = pd.to_datetime(orders.order_delivered_customer_date)
    promise = pd.to_datetime(orders.order_estimated_delivery_date)
    eligible = orders.order_status.eq("delivered") & delivered.notna() & promise.notna()
    orders["late"] = delivered.dt.normalize().gt(promise.dt.normalize()).where(eligible)
    orders["duration"] = ((delivered - orders.date).dt.total_seconds()/86400).where(eligible)
    orders["paid"] = orders.order_id.map(payments.groupby("order_id").payment_value.sum()).fillna(0)
    geo = orders.groupby(["month","customer_state"]).agg(orders=("order_id","size"),eligible=("late","count"),late=("late","sum"),payments=("paid","sum"))
    successful = orders[orders.order_status.eq("delivered")].copy()
    successful["cohort"] = successful.groupby("customer_unique_id").month.transform("min")
    cohort = successful.groupby(["cohort","month"]).customer_unique_id.nunique().rename("active").reset_index()
    cohort["acquired"] = cohort.cohort.map(cohort[cohort.month.eq(cohort.cohort)].set_index("cohort").active)
    people = successful.groupby("customer_unique_id").agg(last=("date","max"),frequency=("order_id","size"),monetary=("paid","sum"))
    people["recency"] = (orders.date.max()-people["last"]).dt.days
    people["segment"] = "Occasional"
    people.loc[people.recency.le(60),"segment"] = "Recent"
    people.loc[people.recency.gt(180),"segment"] = "Inactive"
    people.loc[people.frequency.gt(1) & people.monetary.ge(people.monetary.quantile(.75)),"segment"] = "High-value repeat"
    groups = people.groupby("segment").agg(customers=("frequency","size"),orders=("frequency","sum"),paid=("monetary","sum"),median_recency_days=("recency","median"))
    item = items.merge(products,validate="many_to_one", how="left").merge(translations,validate="many_to_one",how="left")
    item["category"] = item.product_category_name_english.fillna(item.product_category_name).fillna("Unknown")
    item = item.merge(orders[["order_id","month"]],validate="many_to_one")
    sellers = item.groupby(["month","seller_id"]).price.sum().reset_index()
    sellers["rank"] = sellers.groupby("month").price.rank(method="first",ascending=False)
    sellers["band"] = sellers["rank"].map(lambda r: "Top 10 sellers" if r<=10 else "Other sellers")
    ratings = reviews.merge(orders[["order_id","month","late"]],validate="many_to_one")
    ratings["outcome"] = ratings.late.map({True:"Late",False:"On time"}).fillna("Unassessed")
    cleaned = ratings.review_comment_message.fillna("").str.lower().str.normalize("NFKD").str.encode("ascii","ignore").str.decode("ascii")
    themes = []
    for label, pattern in {"Delivery":"entreg|atras|prazo","Product":"produto|qualidade","Packaging":"embalagem|embalad","Service":"atendimento|suporte"}.items():
        hits = ratings[cleaned.str.contains(pattern)]
        for month, g in hits.groupby("month"):
            themes.append(dict(month=month,theme=label,mentions=len(g),low_ratings=int(g.review_score.le(2).sum())))
    duration = orders.groupby("month").duration.agg(["mean","median",lambda x:x.quantile(.9)])
    duration.columns=["mean_days","median_days","p90_days"]
    return dict(geography=records(geo),cohorts=cohort.to_dict("records"),segments=records(groups),
                categories=records(item.groupby(["month","category"]).price.agg(["sum","size"])),
                sellers=records(sellers.groupby(["month","band"]).price.sum().rename("merchandise")),
                payments=records(payments.merge(orders[["order_id","month"]],validate="many_to_one").groupby(["month","payment_type"]).payment_value.sum().rename("amount")),
                ratings=records(ratings.groupby(["month","outcome","review_score"]).size().rename("reviews")),
                themes=themes,duration=records(duration),
                quality={"orders":len(orders),"distinct_orders":orders.order_id.nunique(),"missing_delivery_dates":int(delivered.isna().sum()),
                         "negative_transit_intervals":int((delivered<orders.date).sum()),"source_review_rows":len(reviews),"written_reviews":int(cleaned.ne("").sum()),
                         "repeat_delivered_buyers":int(people.frequency.gt(1).sum()),"delivered_buyers":len(people)})


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    data=build(parser.parse_args().archive)
    (ROOT/"web/data/olist-breakdowns.json").write_text(json.dumps(data,separators=(",",":"),allow_nan=False))
    print(data["quality"])
