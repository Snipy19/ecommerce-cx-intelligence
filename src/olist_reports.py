"""Publish downloadable Olist Excel and Power BI reports using aggregate inputs."""
import json
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.chart import LineChart, Reference
from import_olist import ROOT


def build():
    data = ROOT / "web/data"
    breakdowns = json.loads((data / "olist-breakdowns.json").read_text())
    monthly = pd.DataFrame(json.loads((data / "olist-monthly.json").read_text())["months"])
    out = ROOT / "web/reports"
    out.mkdir(exist_ok=True)
    with pd.ExcelWriter(out / "olist-operations.xlsx", engine="openpyxl") as writer:
        for name, frame in [("Monthly", monthly), *[(k.title(),pd.DataFrame(v)) for k,v in breakdowns.items() if isinstance(v,list)]]:
            frame.to_excel(writer,sheet_name=name,index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes = "B2"
            sheet.auto_filter.ref = sheet.dimensions
            for cell in sheet[1]:
                cell.fill = PatternFill("solid",fgColor="165C56")
                cell.font = Font(color="FFFFFF",bold=True)
                sheet.column_dimensions[cell.column_letter].width = max(18, len(cell.value)+4)
        sheet = writer.sheets["Monthly"]
        sheet["L1"] = "Late delivery rate"
        for row in range(2,len(monthly)+2):
            sheet[f"L{row}"] = f'=IF(D{row}=0,"",E{row}/D{row})'
            sheet[f"L{row}"].number_format = "0.0%"
        chart=LineChart()
        chart.title="Orders by purchase month"
        chart.add_data(Reference(sheet,min_col=2,min_row=1,max_row=len(monthly)+1),titles_from_data=True)
        chart.set_categories(Reference(sheet,min_col=1,min_row=2,max_row=len(monthly)+1))
        sheet.add_chart(chart,"N2")
        notes=writer.book.create_sheet("Source")
        for line in ["Olist Brazilian E-Commerce Public Dataset", "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
                     "Aggregated adaptation, CC BY-NC-SA 4.0. Currency BRL.", "Monthly dates refer to purchase. Segments use the full observation window."]:
            notes.append([line])
    # Reuse the validated project layout with historical columns and measures.
    template = ROOT / "powerbi/CX Operations"
    base = json.loads((template/"CX.SemanticModel/model.bim").read_text())
    table = base["model"]["tables"][0]
    fields = list(monthly.columns)
    table["columns"] = [{"name":k,"sourceColumn":k,"dataType":"string" if k=="month" else "double"} for k in fields]
    mrows = ["{"+", ".join(json.dumps(v) for v in row)+"}" for row in monthly.itertuples(index=False,name=None)]
    types = ", ".join(field + (" = text" if field=="month" else " = number") for field in fields)
    table["partitions"][0]["source"]["expression"] = [
        "#table(type table [" + types + "], {", ",\n".join(mrows), "})"
    ]
    measures = {"Order count":("SUM(CX[orders])","#,0"),"Late deliveries":("DIVIDE(SUM(CX[late]),SUM(CX[eligible]))","0.0%"),
                "Review average":("DIVIDE(SUM(CX[scores]),SUM(CX[responses]))","0.00"),"Merchandise BRL":("SUM(CX[merchandise])","#,0.00")}
    table["measures"]=[{"name":k,"expression":v,"formatString":fmt} for k,(v,fmt) in measures.items()]
    rename={"Month":"month","Ticket volume":"Order count","SLA breach rate":"Late deliveries","Average CSAT":"Review average","Intent":"month","Support cost INR":"Merchandise BRL",
            "Support tickets":"Order count","SLA breach rate":"Late deliveries","Support demand by month":"Orders by purchase month","Support cost by contact reason (INR)":"Merchandise value by month (BRL)"}
    with ZipFile(out/"olist-powerbi.zip","w",ZIP_DEFLATED) as archive:
        for path in sorted(template.rglob("*")):
            if not path.is_file() or "Warehouse" in path.parts or ".pbi" in path.parts:
                continue
            doc=json.loads(path.read_text(encoding="utf8"))
            if path.name=="model.bim":
                doc=base
            elif path.name=="pages.json":
                doc["pageOrder"]=["Executive"]
            elif path.name=="page.json":
                doc["displayName"]="Olist marketplace operations"
            elif path.name=="visual.json":
                for state in doc["visual"]["query"]["queryState"].values():
                    for proj in state["projections"]:
                        prop=next(iter(proj["field"].values()))
                        prop["Property"]=rename[prop["Property"]]
                        proj["queryRef"]="CX."+prop["Property"]
                label=doc["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]
                title=label["Value"].strip("'")
                label["Value"]="'"+rename.get(title,title)+"'"
            archive.writestr(path.relative_to(template).as_posix(),json.dumps(doc,ensure_ascii=False))
        archive.writestr("SOURCE.txt","Derived from Olist Brazilian E-Commerce Public Dataset (Kaggle olistbr/brazilian-ecommerce). CC BY-NC-SA 4.0. Refresh in Power BI Desktop.")


if __name__=="__main__":
    build()
