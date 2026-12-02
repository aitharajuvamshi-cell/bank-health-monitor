"""
Build the Power BI project (PBIP) for the US Bank Health Monitor.

Writes plain-text Power BI files that Power BI Desktop opens directly:
  BankHealthMonitor.pbip                 double-click this to open
  BankHealthMonitor.SemanticModel/       tables, relationships, DAX measures (TMDL)
  BankHealthMonitor.Report/              6 report pages (PBIR JSON)

Data source: the CSVs from src/08_export_powerbi.py.
  python powerbi/build_pbip.py               reads the CSVs from GitHub (works on any PC)
  python powerbi/build_pbip.py --local       reads powerbi/data on this PC

Every file is text, so Git shows exactly what changed in the report.
"""
import json
import shutil
import sys
import uuid
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
NAME = "BankHealthMonitor"
SM = HERE / f"{NAME}.SemanticModel"
RP = HERE / f"{NAME}.Report"
GITHUB_DATA = "https://raw.githubusercontent.com/aitharajuvamshi-cell/bank-health-monitor/main/powerbi/data"
LOCAL = "--local" in sys.argv
SOURCE = str(DATA) if LOCAL else GITHUB_DATA

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
V_REPORT, V_PAGE, V_VISUAL = "3.1.0", "2.0.0", "2.5.0"


def gid(*parts):
    """Stable IDs, so rebuilding does not churn every file in Git."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "bank-health-monitor/" + "/".join(parts)))


def short(*parts):
    return gid(*parts).replace("-", "")[:20]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def wjson(path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# =========================================================== semantic model
# Column types come from the CSVs themselves.
DATE_COLS = {"QuarterEnd", "LastReported", "FailDate"}
INT_COLS = {"CERT", "FailYear", "DaysOfWarning", "Banks", "CardIssuers", "Year", "QuarterNumber",
            "QuarterIndex", "SizeRank", "SortOrder"}
TABLES = ["Quarters", "IndustryQuarter", "Banks", "BankQuarter", "Failures", "FailedBankWarning",
          "ModelResults", "FailureProfile", "RedFlags"]
SORT_BY = {("Banks", "BankName"): "SizeRank", ("ModelResults", "Screen"): "SortOrder",
           ("FailureProfile", "Measure"): "SortOrder"}
HIDDEN = {"SortOrder", "SizeRank", "QuarterIndex"}

LATEST_Q = "VAR d = CALCULATE ( MAX ( Quarters[QuarterEnd] ), ALL ( Quarters ) )"

# (table, name, DAX, format)
MEASURES = [
    # --- whole system, by quarter
    ("IndustryQuarter", "Banks Count", "SUM ( IndustryQuarter[Banks] )", "#,0"),
    ("IndustryQuarter", "Banks (Latest)",
     f"{LATEST_Q}\nRETURN CALCULATE ( SUM ( IndustryQuarter[Banks] ), Quarters[QuarterEnd] = d )", "#,0"),
    ("IndustryQuarter", "Total Assets ($tn)", "SUM ( IndustryQuarter[AssetsBn] ) / 1000", "#,0.0"),
    ("IndustryQuarter", "Top 10 Share", "DIVIDE ( SUM ( IndustryQuarter[Top10AssetsBn] ), SUM ( IndustryQuarter[AssetsBn] ) )", "0.0%"),
    ("IndustryQuarter", "Top 4 Share", "DIVIDE ( SUM ( IndustryQuarter[Top4AssetsBn] ), SUM ( IndustryQuarter[AssetsBn] ) )", "0.0%"),
    ("IndustryQuarter", "Top 10 Share (Latest)",
     f"{LATEST_Q}\nRETURN CALCULATE ( [Top 10 Share], Quarters[QuarterEnd] = d )", "0.0%"),
    ("IndustryQuarter", "Card Charge-off Rate",
     "DIVIDE ( SUM ( IndustryQuarter[CardChargeOffsQtrBn] ) * 4, SUM ( IndustryQuarter[CardLoansBn] ) )", "0.00%"),
    ("IndustryQuarter", "Card 30-89 Day Past Due Rate",
     "DIVIDE ( SUM ( IndustryQuarter[CardPastDue30to89Bn] ), SUM ( IndustryQuarter[CardLoansBn] ) )", "0.00%"),
    ("IndustryQuarter", "Card Charge-off Rate (Latest)",
     f"{LATEST_Q}\nRETURN CALCULATE ( [Card Charge-off Rate], Quarters[QuarterEnd] = d )", "0.00%"),
    ("IndustryQuarter", "Card Charge-off Rate (2019 Avg)",
     "CALCULATE ( AVERAGEX ( VALUES ( Quarters[QuarterEnd] ), [Card Charge-off Rate] ), Quarters[Year] = 2019 )", "0.00%"),
    ("IndustryQuarter", "Card 30-89 Day Past Due (Latest)",
     f"{LATEST_Q}\nRETURN CALCULATE ( [Card 30-89 Day Past Due Rate], Quarters[QuarterEnd] = d )", "0.00%"),
    ("IndustryQuarter", "Card Loans ($bn, Latest)",
     f"{LATEST_Q}\nRETURN CALCULATE ( SUM ( IndustryQuarter[CardLoansBn] ), Quarters[QuarterEnd] = d )", "#,0"),
    ("IndustryQuarter", "Noncurrent Loan Rate",
     "DIVIDE ( SUM ( IndustryQuarter[NoncurrentLoansBn] ), SUM ( IndustryQuarter[LoansBn] ) )", "0.00%"),
    # --- failures
    ("Failures", "Failures Count", "COUNTROWS ( Failures )", "#,0"),
    ("Failures", "Cost to Fund ($bn)", "SUM ( Failures[CostToFundBn] )", "#,0.0"),
    ("Failures", "Failed Bank Assets ($bn)", "SUM ( Failures[AssetsBn] )", "#,0.0"),
    # --- backtest
    ("FailedBankWarning", "Failed Banks Tested", "COUNTROWS ( FailedBankWarning )", "#,0"),
    ("FailedBankWarning", "Flagged in Advance",
     "CALCULATE ( COUNTROWS ( FailedBankWarning ), FailedBankWarning[FlaggedInAdvance] = \"Yes\" )", "#,0"),
    ("FailedBankWarning", "Catch Rate", "DIVIDE ( [Flagged in Advance], [Failed Banks Tested] )", "0.0%"),
    ("FailedBankWarning", "Median Days of Warning", "MEDIAN ( FailedBankWarning[DaysOfWarning] )", "#,0"),
    ("ModelResults", "Catch Rate at Top 2% (%)", "SUM ( ModelResults[CaptureTop2] )", "0.0"),
    ("ModelResults", "AUC Score", "SUM ( ModelResults[AUC] )", "0.000"),
    ("RedFlags", "Times More Likely to Fail", "SUM ( RedFlags[TimesMoreLikely] )", "#,0"),
    # --- one bank (blank unless exactly one bank is selected, so ratios never get summed)
    ("BankQuarter", "Assets ($bn)", "IF ( HASONEVALUE ( Banks[CERT] ), SUM ( BankQuarter[AssetsBn] ) )", "#,0.0"),
    ("BankQuarter", "ROA (%)", "IF ( HASONEVALUE ( Banks[CERT] ), AVERAGE ( BankQuarter[ROA] ) )", "0.00"),
    ("BankQuarter", "Noncurrent Loans (%)", "IF ( HASONEVALUE ( Banks[CERT] ), AVERAGE ( BankQuarter[NoncurrentLoansPct] ) )", "0.00"),
    ("BankQuarter", "Tier 1 Leverage (%)", "IF ( HASONEVALUE ( Banks[CERT] ), AVERAGE ( BankQuarter[Tier1Leverage] ) )", "0.00"),
    ("BankQuarter", "Uninsured Deposits (%)", "IF ( HASONEVALUE ( Banks[CERT] ), AVERAGE ( BankQuarter[UninsuredDepositPct] ) )", "0.0"),
    ("BankQuarter", "Unrealized Loss % of Tier 1", "IF ( HASONEVALUE ( Banks[CERT] ), AVERAGE ( BankQuarter[UnrealLossPctTier1] ) )", "0.0"),
    ("BankQuarter", "Card Charge-off Rate T4 (%)", "AVERAGE ( BankQuarter[CardChargeOffT4] )", "0.00"),
    ("BankQuarter", "Card Charge-off Rate T4 (Latest, %)",
     f"{LATEST_Q}\nRETURN CALCULATE ( AVERAGE ( BankQuarter[CardChargeOffT4] ), Quarters[QuarterEnd] = d )", "0.00"),
]
for label, m in [("Assets ($bn)", "Assets"), ("ROA (%)", "ROA"), ("Tier 1 Leverage (%)", "Tier1"),
                 ("Uninsured Deposits (%)", "Unins")]:
    MEASURES.append(("BankQuarter", f"{label.replace(' (', ', Latest (')}",
                     "VAR d = CALCULATE ( MAX ( BankQuarter[QuarterEnd] ), REMOVEFILTERS ( Quarters ) )\n"
                     f"RETURN CALCULATE ( [{label}], Quarters[QuarterEnd] = d )",
                     next(f for t, n, e, f in MEASURES if n == label)))

RELATIONSHIPS = [("IndustryQuarter", "QuarterEnd", "Quarters", "QuarterEnd"),
                 ("BankQuarter", "QuarterEnd", "Quarters", "QuarterEnd"),
                 ("BankQuarter", "CERT", "Banks", "CERT")]


def q(name):
    """TMDL needs quotes around names with spaces or symbols."""
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def col_types(table):
    df = pd.read_csv(DATA / f"{table}.csv", nrows=2000)
    out = []
    for c in df.columns:
        if c in DATE_COLS:
            out.append((c, "dateTime", "type date"))
        elif c in INT_COLS:
            out.append((c, "int64", "Int64.Type"))
        elif pd.api.types.is_numeric_dtype(df[c]):
            out.append((c, "double", "type number"))
        else:
            out.append((c, "string", "type text"))
    return out


def table_tmdl(table):
    cols = col_types(table)
    L = [f"table {table}", f"\tlineageTag: {gid('t', table)}", ""]
    for t, name, expr, fmt in MEASURES:
        if t != table:
            continue
        lines = expr.split("\n")
        if len(lines) == 1:
            L.append(f"\tmeasure {q(name)} = {expr}")
        else:
            L.append(f"\tmeasure {q(name)} =")
            L += [f"\t\t\t{x}" for x in lines]
        L += [f"\t\tformatString: {fmt}", f"\t\tlineageTag: {gid('m', table, name)}", ""]
    for c, dt, _ in cols:
        L.append(f"\tcolumn {q(c)}")
        L.append(f"\t\tdataType: {dt}")
        if dt == "dateTime":
            L.append("\t\tformatString: Short Date")
        elif dt == "int64":
            L.append("\t\tformatString: 0")
        elif dt == "double":
            L.append("\t\tformatString: #,0.00")
        if c in HIDDEN:
            L.append("\t\tisHidden")
        L.append(f"\t\tlineageTag: {gid('c', table, c)}")
        L.append("\t\tsummarizeBy: none")
        L.append(f"\t\tsourceColumn: {c}")
        if (table, c) in SORT_BY:
            L.append(f"\t\tsortByColumn: {SORT_BY[(table, c)]}")
        L.append("")
        if dt == "dateTime":
            L += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
    types = ", ".join(f'{{"{c}", {mt}}}' for c, _, mt in cols)
    m = [
        "let",
        f'    Raw = if Text.StartsWith(DataSource, "http") then Web.Contents(DataSource & "/{table}.csv") '
        f'else File.Contents(DataSource & "\\{table}.csv"),',
        "    Source = Csv.Document(Raw, [Delimiter = \",\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),",
        "    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        "    Blanks = Table.ReplaceValue(Headers, \"\", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),",
        f"    Typed = Table.TransformColumnTypes(Blanks, {{{types}}}, \"en-US\")",
        "in",
        "    Typed",
    ]
    L += [f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource ="]
    L += [f"\t\t\t\t{x}" for x in m]
    L += ["", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(L)


def build_model():
    if SM.exists():
        shutil.rmtree(SM)
    d = SM / "definition"
    wjson(SM / "definition.pbism", {"$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                    "version": "4.2", "settings": {}})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n\n")
    order = json.dumps(["DataSource"] + TABLES)
    write(d / "model.tmdl", "\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull",
        "", f"annotation PBI_QueryOrder = {order}", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "",
    ]))
    write(d / "expressions.tmdl", "\n".join([
        f'expression DataSource = "{SOURCE}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        f"\tlineageTag: {gid('e', 'DataSource')}", "", "\tannotation PBI_ResultType = Text", "",
    ]))
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {gid('r', ft, fc, tt, tc)}", f"\tfromColumn: {ft}.{fc}", f"\ttoColumn: {tt}.{tc}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))
    for t in TABLES:
        write(d / "tables" / f"{t}.tmdl", table_tmdl(t))


# =========================================================== report helpers
def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def F(kind, entity, prop):
    key = "Measure" if kind == "m" else "Column"
    return {key: {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(kind, entity, prop, label=None):
    p = {"field": F(kind, entity, prop), "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if label:
        p["displayName"] = label
    return p


def in_filter(entity, prop, values, name):
    return {"name": name, "field": F("c", entity, prop), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "s", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}}],
                           "Values": [[{"Literal": {"Value": "'" + v + "'"}}] for v in values]}}}]}}


def gte_filter(entity, prop, value, name):
    return {"name": name, "field": F("c", entity, prop), "type": "Advanced",
            "filter": {"Version": 2, "From": [{"Name": "s", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"Comparison": {
                           "ComparisonKind": 2,
                           "Left": {"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}},
                           "Right": {"Literal": {"Value": f"{value}L"}}}}}]}}


class Page:
    def __init__(self, key, tab, title, subtitle):
        self.key, self.tab, self.title, self.subtitle = key, tab, title, subtitle
        self.name = short("page", key)
        self.visuals = []
        self.text(24, 4, 1232, 72, [(title, 18, True, "#1F2A37"), (subtitle, 10, False, "#5B6675")], "header")

    def add(self, vtype, x, y, w, h, roles=None, title=None, objects=None, sort=None, filters=None, key=None):
        name = short("visual", self.key, key or f"{vtype}{len(self.visuals)}")
        visual = {"visualType": vtype}
        if roles:
            visual["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
            if sort:
                f, direction = sort
                visual["query"]["sortDefinition"] = {"sort": [{"field": f, "direction": direction}],
                                                     "isDefaultSort": False}
        if objects:
            visual["objects"] = objects
        vco = {"title": [{"properties": {"show": lit(bool(title)), **({"text": lit(title)} if title else {})}}]}
        if vtype in ("textbox",):
            vco = {"background": [{"properties": {"show": lit(False)}}]}
        visual["visualContainerObjects"] = vco
        visual["drillFilterOtherVisuals"] = True
        v = {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/{V_VISUAL}/schema.json",
             "name": name,
             "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "height": h, "width": w,
                          "tabOrder": len(self.visuals) * 1000},
             "visual": visual}
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)
        return v

    def text(self, x, y, w, h, paras, key=None):
        """paras: list of (text, size, bold, color)."""
        pars = []
        for text, size, bold, color in paras:
            style = {"fontSize": f"{size}pt", "color": color}
            if bold:
                style["fontWeight"] = "bold"
            pars.append({"textRuns": [{"value": text, "textStyle": style}]})
        return self.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": pars}}]}, key=key)

    def card(self, x, y, w, h, entity, measure, title, key=None):
        return self.add("card", x, y, w, h, roles={"Values": [proj("m", entity, measure)]}, title=title,
                        objects={"categoryLabels": [{"properties": {"show": lit(False)}}],
                                 "labels": [{"properties": {"fontSize": lit(26)}}]}, key=key)


def build_pages():
    P = []
    # Numbers quoted in text boxes come from the exported tables, never typed by hand.
    fw = pd.read_csv(DATA / "FailedBankWarning.csv")
    caught, tested = int((fw["FlaggedInAdvance"] == "Yes").sum()), len(fw)
    days = int(fw["DaysOfWarning"].median())
    cap = pd.read_csv(DATA / "ModelResults.csv")["CaptureTop2"].round().astype(int).tolist()
    prec = round(pd.read_csv(DATA / "ModelResults.csv")["PrecisionTop2"].iloc[1])
    n_banks = len(pd.read_csv(DATA / "Banks.csv"))
    IQ, BQ, B, FA, FW = "IndustryQuarter", "BankQuarter", "Banks", "Failures", "FailedBankWarning"
    qd = proj("c", "Quarters", "QuarterEnd", "Quarter")

    # 1 ---------------------------------------------------------------- Overview
    p = Page("overview", "Overview", "US Bank Health Monitor",
             "Every FDIC-insured bank, 2007 to the latest quarter. Source: FDIC Call Reports and failures list (public API).")
    for i, (e, m, t) in enumerate([(IQ, "Banks (Latest)", "Insured banks today"),
                                   (IQ, "Top 10 Share (Latest)", "Assets held by the 10 largest banks"),
                                   (IQ, "Card Charge-off Rate (Latest)", "Credit card charge-off rate (annualized)"),
                                   (FW, "Catch Rate", "Failed banks flagged in advance, since 2012")]):
        p.card(24 + i * 312, 78, 296, 110, e, m, t, key=f"card{i}")
    p.add("lineChart", 24, 202, 600, 250, {"Category": [qd], "Y": [proj("m", IQ, "Banks Count", "Banks")]},
          "Number of insured banks: down by half since 2007")
    p.add("clusteredColumnChart", 640, 202, 616, 250,
          {"Category": [proj("c", FA, "FailYear", "Year")], "Y": [proj("m", FA, "Failures Count", "Failures")]},
          "Bank failures per year")
    p.add("lineChart", 24, 466, 600, 240,
          {"Category": [qd], "Y": [proj("m", IQ, "Card Charge-off Rate"), proj("m", IQ, "Card 30-89 Day Past Due Rate")]},
          "Credit cards: charge-offs and early delinquency")
    p.text(640, 466, 616, 240, [
        ("What the data says", 13, True, "#1F2A37"),
        ("Only about 1 in 9 bank exits since 2007 was a failure. Most banks disappeared through mergers.", 10, False, "#333F4D"),
        ("Late card payments (30-89 days) move first, about 2 quarters ahead of card charge-offs.", 10, False, "#333F4D"),
        (f"A screen trained only on 2007-2011 flagged {caught} of {tested} later failures, a median {days} days ahead.", 10, False, "#333F4D"),
        ("The same screen missed Silicon Valley Bank: its risk was uninsured deposits and bond losses, not bad loans.", 10, False, "#333F4D"),
    ], key="findings")
    P.append(p)

    # 2 ---------------------------------------------------------------- Industry & failures
    p = Page("industry", "Industry", "Industry and failures",
             "Consolidation of US banking, and what bank failures cost the FDIC's deposit insurance fund.")
    p.add("lineChart", 24, 78, 600, 300,
          {"Category": [qd], "Y": [proj("m", IQ, "Top 10 Share"), proj("m", IQ, "Top 4 Share")]},
          "Share of all bank assets held by the largest banks")
    p.add("lineChart", 640, 78, 616, 300, {"Category": [qd], "Y": [proj("m", IQ, "Total Assets ($tn)")]},
          "Total assets of all insured banks ($ trillion)")
    p.add("clusteredColumnChart", 24, 392, 600, 314,
          {"Category": [proj("c", FA, "FailYear", "Year")], "Y": [proj("m", FA, "Cost to Fund ($bn)")]},
          "Estimated cost of failures to the insurance fund ($bn)")
    p.add("tableEx", 640, 392, 616, 314,
          {"Values": [proj("c", FA, "BankName", "Bank"), proj("c", FA, "State"), proj("c", FA, "FailDate", "Failed"),
                      proj("m", FA, "Failed Bank Assets ($bn)", "Assets $bn"), proj("m", FA, "Cost to Fund ($bn)", "Cost $bn")]},
          "Every failure since 2007, largest first",
          sort=(F("m", FA, "Failed Bank Assets ($bn)"), "Descending"))
    P.append(p)

    # 3 ---------------------------------------------------------------- Credit cards
    p = Page("cards", "Credit cards", "Credit cards",
             "Charge-off rate = card loans written off in the quarter x 4, divided by card loans. Trailing 4 quarters for issuers.")
    for i, (m, t) in enumerate([("Card Charge-off Rate (Latest)", "Charge-off rate, latest quarter"),
                                ("Card Charge-off Rate (2019 Avg)", "Charge-off rate, 2019 average"),
                                ("Card 30-89 Day Past Due (Latest)", "30-89 days past due, latest"),
                                ("Card Loans ($bn, Latest)", "Card loans outstanding ($bn)")]):
        p.card(24 + i * 312, 78, 296, 100, IQ, m, t, key=f"card{i}")
    p.add("lineChart", 24, 192, 1232, 250,
          {"Category": [qd], "Y": [proj("m", IQ, "Card Charge-off Rate"), proj("m", IQ, "Card 30-89 Day Past Due Rate")]},
          "Industry card charge-offs vs 30-89 day delinquency")
    peer = in_filter(B, "PeerBank", ["Yes"], "peerOnly")
    p.add("clusteredBarChart", 24, 456, 600, 250,
          {"Category": [proj("c", B, "BankName", "Bank")], "Y": [proj("m", BQ, "Card Charge-off Rate T4 (Latest, %)", "Charge-off rate %")]},
          "Card charge-off rate by issuer, last 4 quarters (%)",
          sort=(F("m", BQ, "Card Charge-off Rate T4 (Latest, %)"), "Descending"), filters=[peer])
    p.add("lineChart", 640, 456, 616, 250,
          {"Category": [qd], "Y": [proj("m", BQ, "Card Charge-off Rate T4 (%)", "Charge-off rate %")],
           "Series": [proj("c", B, "BankName", "Bank")]},
          "Issuer charge-off rates since 2015 (%)",
          filters=[in_filter(B, "PeerBank", ["Yes"], "peerOnly2"), gte_filter("Quarters", "Year", 2015, "since2015")])
    P.append(p)

    # 4 ---------------------------------------------------------------- Early warning
    p = Page("warning", "Early warning", "Early-warning screen",
             "Trained on 2007-2011 only, tested on 2012 Q1 to 2025 Q2. A bank is flagged when it is in the riskiest 2% that quarter.")
    for i, (m, t) in enumerate([("Catch Rate", "Failed banks flagged before failing"),
                                ("Median Days of Warning", "Median days of warning"),
                                ("Failed Banks Tested", "Failed banks in the test period"),
                                ("Flagged in Advance", "Flagged in advance")]):
        p.card(24 + i * 312, 78, 296, 100, FW, m, t, key=f"card{i}")
    p.add("clusteredBarChart", 24, 192, 600, 250,
          {"Category": [proj("c", "ModelResults", "Screen")], "Y": [proj("m", "ModelResults", "Catch Rate at Top 2% (%)", "Catch rate %")]},
          "Share of failures caught, riskiest 2% of banks each quarter (%)",
          sort=(F("c", "ModelResults", "Screen"), "Ascending"))
    p.add("clusteredBarChart", 640, 192, 616, 250,
          {"Category": [proj("c", "RedFlags", "RedFlag", "Red flag")], "Y": [proj("m", "RedFlags", "Times More Likely to Fail", "Times more likely")]},
          "How much each red flag raises the chance of failing within a year",
          sort=(F("m", "RedFlags", "Times More Likely to Fail"), "Descending"))
    p.add("tableEx", 24, 456, 600, 250,
          {"Values": [proj("c", "FailureProfile", "Measure"), proj("c", "FailureProfile", "FailedMedian", "Failed banks"),
                      proj("c", "FailureProfile", "SurvivorMedian", "Survivors")]},
          "A year before failing: median failed bank vs median survivor")
    p.text(640, 456, 616, 250, [
        ("How to read this page", 13, True, "#1F2A37"),
        ("Catch rate: of the banks that failed, the share flagged at least once in their last year.", 10, False, "#333F4D"),
        (f"The six-check rule (anyone can run it in Excel) catches {cap[0]}%. Logistic regression {cap[1]}%, gradient boosting {cap[2]}%.", 10, False, "#333F4D"),
        (f"Precision is low: about {prec} in 100 flagged banks fail within a year. A flag is a reason to look closer, not a prediction.", 10, False, "#333F4D"),
        (f"Without capital ratios the screen still catches {cap[3]}%, so it is not only reading the regulator's own capital rules.", 10, False, "#333F4D"),
    ], key="notes")
    P.append(p)

    # 5 ---------------------------------------------------------------- Backtest detail
    p = Page("backtest", "Backtest", "Backtest: every failed bank in the test period",
             "Each bank that failed in the test period, whether the screen flagged it in its last year, and how early.")
    p.add("columnChart", 24, 78, 1232, 250,
          {"Category": [proj("c", FW, "FailYear", "Year")], "Y": [proj("m", FW, "Failed Banks Tested", "Failed banks")],
           "Series": [proj("c", FW, "FlaggedInAdvance", "Flagged in advance")]},
          "Failed banks per year, flagged in advance or missed")
    p.add("tableEx", 24, 342, 900, 364,
          {"Values": [proj("c", FW, "BankName", "Bank"), proj("c", FW, "State"), proj("c", FW, "FailDate", "Failed"),
                      proj("c", FW, "AssetsBnBeforeFailure", "Assets $bn"), proj("c", FW, "FlaggedInAdvance", "Flagged"),
                      proj("c", FW, "DaysOfWarning", "Days of warning")]},
          "Failed banks in the test period",
          sort=(F("c", FW, "FailDate"), "Descending"))
    p.add("slicer", 940, 342, 316, 130, {"Values": [proj("c", FW, "FlaggedInAdvance", "Flagged in advance")]},
          "Flagged in advance?", objects={"data": [{"properties": {"mode": lit("Basic")}}]})
    p.text(940, 488, 316, 218, [
        ("Why some were missed", 13, True, "#1F2A37"),
        ("The 2023 failures (Silicon Valley Bank, Signature, First Republic) had clean loan books. Their risk was a deposit run, which a credit screen does not measure.", 10, False, "#333F4D"),
    ], key="missed")
    P.append(p)

    # 6 ---------------------------------------------------------------- Bank explorer
    p = Page("explorer", "Bank explorer", "Bank explorer",
             f"{n_banks} banks: every bank that ever held $10bn+ in assets, plus every Arizona bank. Pick one bank.")
    slicer = p.add("slicer", 24, 78, 400, 70, {"Values": [proj("c", B, "BankName", "Bank")]}, None,
                   objects={"data": [{"properties": {"mode": lit("Dropdown")}}],
                            "selection": [{"properties": {"singleSelect": lit(True)}}],
                            "general": [{"properties": {"filter": {"filter": {
                                "Version": 2, "From": [{"Name": "b", "Entity": B, "Type": 0}],
                                "Where": [{"Condition": {"In": {
                                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "b"}}, "Property": "BankName"}}],
                                    "Values": [[{"Literal": {"Value": "'Western Alliance (Phoenix)'"}}]]}}}]}}}}]},
                   key="bankpicker")
    for i, (m, t) in enumerate([("Assets, Latest ($bn)", "Assets ($bn)"), ("ROA, Latest (%)", "Return on assets (%)"),
                                ("Tier 1 Leverage, Latest (%)", "Tier 1 leverage (%)"),
                                ("Uninsured Deposits, Latest (%)", "Uninsured deposits (%)")]):
        p.card(440 + i * 206, 78, 196, 70, BQ, m, t, key=f"card{i}")
    p.add("lineChart", 24, 162, 600, 262, {"Category": [qd], "Y": [proj("m", BQ, "Assets ($bn)")]}, "Total assets ($bn)")
    p.add("lineChart", 640, 162, 616, 262,
          {"Category": [qd], "Y": [proj("m", BQ, "ROA (%)"), proj("m", BQ, "Noncurrent Loans (%)")]},
          "Profitability and bad loans (%)")
    p.add("lineChart", 24, 438, 600, 268,
          {"Category": [qd], "Y": [proj("m", BQ, "Uninsured Deposits (%)"), proj("m", BQ, "Tier 1 Leverage (%)")]},
          "Funding and capital (%)")
    p.add("lineChart", 640, 438, 616, 268,
          {"Category": [qd], "Y": [proj("m", BQ, "Unrealized Loss % of Tier 1")]},
          "Unrealized bond losses as % of Tier 1 capital")
    P.append(p)
    return P


THEME = {
    "name": "Bank Health",
    "dataColors": ["#2A6FDB", "#E07B39", "#2F9E77", "#8A5CD1", "#C94F7C", "#6B7A8F", "#D9A21B", "#3FA7C9",
                   "#9C6B30", "#4F8A3C"],
    "background": "#FFFFFF", "foreground": "#1F2A37", "tableAccent": "#2A6FDB",
    "good": "#2F9E77", "bad": "#D03B3B", "neutral": "#D9A21B",
}


def build_report(pages):
    if RP.exists():
        shutil.rmtree(RP)
    d = RP / "definition"
    wjson(RP / "definition.pbir", {"$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
                                   "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    ver = {"visual": V_VISUAL, "report": V_REPORT, "page": V_PAGE}
    wjson(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/{V_REPORT}/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": ver, "type": "SharedResources"},
            "customTheme": {"name": "BankHealthTheme.json", "reportVersionAtImport": ver, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "BankHealthTheme.json", "path": "BankHealthTheme.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    })
    wjson(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                               "version": "2.0.0"})
    wjson(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                       "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})
    for p in pages:
        wjson(d / "pages" / p.name / "page.json", {
            "$schema": f"{SCHEMA}/item/report/definition/page/{V_PAGE}/schema.json",
            "name": p.name, "displayName": p.tab,
            "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in p.visuals:
            wjson(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)
    res = RP / "StaticResources"
    base = HERE / "theme" / "CY24SU10.json"
    (res / "SharedResources" / "BaseThemes").mkdir(parents=True, exist_ok=True)
    shutil.copy(base, res / "SharedResources" / "BaseThemes" / "CY24SU10.json")
    wjson(res / "RegisteredResources" / "BankHealthTheme.json", THEME)


if __name__ == "__main__":
    build_model()
    pages = build_pages()
    build_report(pages)
    wjson(HERE / f"{NAME}.pbip", {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                  "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                  "settings": {"enableAutoRecovery": True}})
    n = sum(len(p.visuals) for p in pages)
    print(f"built {NAME}.pbip: {len(TABLES)} tables, {len(MEASURES)} measures, {len(pages)} pages, {n} visuals")
    print(f"data source: {SOURCE}")
