"""Read dashboard snapshots, including exports from before additive KPI columns."""
import pandas as pd


def load_service_snapshots(directory):
    pulse = pd.read_csv(directory / "daily_cx_pulse.csv", parse_dates=["dt"])
    cohort = pd.read_csv(directory / "cohort_city_summary.csv")
    daily_metrics = {
        "breaches": ("sla_breached", "sum"),
        "repeats": ("repeat_contact_7d", "sum"),
        "csat_sum": ("csat_score", "sum"),
        "csat_count": ("csat_score", "count"),
        "resolution_sum": ("resolution_hrs", "sum"),
        "resolution_count": ("resolution_hrs", "count"),
    }
    missing = {key: spec for key, spec in daily_metrics.items() if key not in pulse}
    if missing or "repeats" not in cohort:
        keys = ["customer_segment", "city_tier", "payment_mode"]
        columns = {"ticket_date", "repeat_contact_7d", *keys, *(spec[0] for spec in missing.values())}
        tickets = pd.read_csv(directory / "tickets_enriched_summary.csv", usecols=list(columns),
                              parse_dates=["ticket_date"])
        if missing:
            totals = tickets.groupby("ticket_date").agg(**missing)
            pulse = pulse.join(totals, on="dt")
            pulse[list(missing)] = pulse[list(missing)].fillna(0)
        if "repeats" not in cohort:
            repeats = tickets.groupby(keys)["repeat_contact_7d"].sum().rename("repeats")
            cohort = cohort.join(repeats, on=keys)
    return pulse, cohort
