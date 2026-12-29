"""Build a portable, two-page Power BI Project with an embedded import snapshot."""
import base64
import json
import zlib
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from config import DELIVERABLES_DIR, POWERBI_DIR, PROCESSED_DIR

PROJECT = POWERBI_DIR / "CX Operations"
REPORT = PROJECT / "CX.Report" / "definition"
MODEL = PROJECT / "CX.SemanticModel"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric/item"


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_project():
    tickets = pd.read_csv(PROCESSED_DIR / "tickets_enriched_summary.csv")
    facts = tickets.groupby(["ticket_date", "warehouse_name", "intent_category"], as_index=False).agg(
        Tickets=("ticket_id", "count"), Breaches=("sla_breached", "sum"),
        Score=("csat_score", "sum"), Responses=("csat_score", "count"),
        SupportCost=("total_support_cost_inr", "sum"))
    facts = facts.rename(columns={"ticket_date": "Day", "warehouse_name": "Warehouse", "intent_category": "Intent"})
    facts["Month"] = facts.Day.str.slice(0, 7)
    columns = [{"name": name, "dataType": "string" if facts[name].dtype == object else "int64",
                "sourceColumn": name} for name in facts]
    records = facts.values.tolist()
    encoded = base64.b64encode(zlib.compress(json.dumps(records, separators=(",", ":")).encode(), wbits=-15)).decode()
    chunks = [encoded[i:i+12000] for i in range(0, len(encoded), 12000)]
    source = "let\n    Payload = Text.Combine({" + ",\n".join(map(json.dumps, chunks)) + "}),\n"
    source += '    Rows = Json.Document(Binary.Decompress(Binary.FromText(Payload, BinaryEncoding.Base64), Compression.Deflate)),\n'
    source += '    Snapshot = Table.FromRows(Rows, {' + ', '.join(map(json.dumps, facts.columns)) + '})\nin\n    Snapshot'
    measures = [
        ("Ticket volume", "SUM(CX[Tickets])", "#,0"),
        ("SLA breach rate", "DIVIDE(SUM(CX[Breaches]), [Ticket volume])", "0.0%"),
        ("Average CSAT", "DIVIDE(SUM(CX[Score]), SUM(CX[Responses]))", "0.00"),
        ("Support cost INR", "SUM(CX[SupportCost])", "#,0"),
        ("Wrong or missing share", 'DIVIDE(CALCULATE([Ticket volume], KEEPFILTERS(CX[Intent] IN {"Wrong Item Delivered", "Missing Item"})), [Ticket volume])', "0.0%"),
    ]
    table = {"name": "CX", "columns": columns, "measures": [
        {"name": name, "expression": expr, "formatString": fmt} for name, expr, fmt in measures],
        "partitions": [{"name": "CX", "mode": "import", "source": {"type": "m", "expression": source.splitlines()}}]}
    write_json(MODEL / "model.bim", {"compatibilityLevel": 1601, "model": {
        "culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3", "tables": [table]}})
    write_json(MODEL / "definition.pbism", {"version": "1.0", "settings": {}})
    write_json(PROJECT / "CX.pbip", {"version": "1.0", "artifacts": [{"report": {"path": "CX.Report"}}], "settings": {"enableAutoRecovery": True}})
    write_json(REPORT.parent / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": "../CX.SemanticModel"}}})
    write_json(REPORT / "version.json", {"$schema": f"{SCHEMAS}/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write_json(REPORT / "report.json", {"$schema": f"{SCHEMAS}/report/definition/report/2.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.59", "type": "SharedResources"}}})
    pages = {"Executive": "Executive CX Overview", "Warehouse": "Warehouse Investigation"}
    write_json(REPORT / "pages/pages.json", {"$schema": f"{SCHEMAS}/report/definition/pagesMetadata/1.0.0/schema.json",
               "pageOrder": list(pages), "activePageName": "Executive"})
    for page, title in pages.items():
        write_json(REPORT / "pages" / page / "page.json", {"$schema": f"{SCHEMAS}/report/definition/page/2.0.0/schema.json",
                   "name": page, "displayName": title, "displayOption": "FitToPage", "width": 1280, "height": 720})
        visual(page, "MonthFilter", "slicer", "Reporting month", (22, 12, 320, 145), {"Values": ("Column", "Month")})
    visual("Executive", "TicketCard", "card", "Support tickets", (360, 12, 280, 145), {"Values": ("Measure", "Ticket volume")})
    visual("Executive", "SLACard", "card", "SLA breach rate", (655, 12, 280, 145), {"Values": ("Measure", "SLA breach rate")})
    visual("Executive", "CSATCard", "card", "Average CSAT", (950, 12, 300, 145), {"Values": ("Measure", "Average CSAT")})
    visual("Executive", "MonthlyTrend", "lineChart", "Support demand by month", (22, 178, 560, 510),
           {"Category": ("Column", "Month"), "Y": ("Measure", "Ticket volume")})
    visual("Executive", "CostByIntent", "barChart", "Support cost by contact reason (INR)", (605, 178, 645, 510),
           {"Category": ("Column", "Intent"), "Y": ("Measure", "Support cost INR")})
    visual("Warehouse", "WarehouseFilter", "slicer", "Warehouse", (360, 12, 445, 145), {"Values": ("Column", "Warehouse")})
    visual("Warehouse", "IssueShare", "card", "Wrong or missing share of contacts", (825, 12, 425, 145), {"Values": ("Measure", "Wrong or missing share")})
    visual("Warehouse", "IssueTrend", "lineChart", "Wrong or missing share by day", (22, 178, 585, 510),
           {"Category": ("Column", "Day"), "Y": ("Measure", "Wrong or missing share")})
    visual("Warehouse", "ComplaintMix", "barChart", "Contact mix in selected warehouses", (625, 178, 625, 510),
           {"Category": ("Column", "Intent"), "Y": ("Measure", "Ticket volume")})


    DELIVERABLES_DIR.mkdir(parents=True, exist_ok=True)
    with ZipFile(DELIVERABLES_DIR / "cx_powerbi_project.zip", "w", ZIP_DEFLATED) as archive:
        paths = [PROJECT / "CX.pbip", REPORT.parent / "definition.pbir", MODEL / "model.bim",
                 MODEL / "definition.pbism", *sorted(REPORT.rglob("*.json"))]
        for path in paths:
            archive.write(path, path.relative_to(PROJECT))


def visual(page, name, kind, title, rect, bindings):
    states = {}
    for role, (field_type, field) in bindings.items():
        definition = {field_type: {"Expression": {"SourceRef": {"Entity": "CX"}}, "Property": field}}
        states[role] = {"projections": [{"field": definition, "queryRef": "CX." + field}]}
    def literal(value):
        return {"expr": {"Literal": {"Value": value}}}
    x, y, width, height = rect
    data = {"$schema": f"{SCHEMAS}/report/definition/visualContainer/2.1.0/schema.json",
            "name": name, "position": {"x": x, "y": y, "width": width, "height": height, "z": x + y},
            "visual": {"visualType": kind, "query": {"queryState": states},
                       "visualContainerObjects": {"title": [{"properties": {
                           "show": literal("true"), "text": literal("'" + title + "'")}}]}}}
    write_json(REPORT / "pages" / page / "visuals" / name / "visual.json", data)


if __name__ == "__main__":
    build_project()

