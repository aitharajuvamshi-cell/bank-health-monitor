"""
Step 8: Export clean tables for the Power BI report (powerbi/data/*.csv).

Star schema, so Power BI can slice everything by quarter and by bank:
  Quarters          one row per quarter (the date table)
  Banks             one row per bank in the explorer set (ever $10bn+ or Arizona)
  IndustryQuarter   one row per quarter, whole US banking system
  BankQuarter       one row per explorer bank per quarter (reported facts only)
  Failures          every FDIC bank failure since 2007
  FailedBankWarning failed banks in the test period: flagged in advance or not
  ModelResults      the three screens compared (from findings_model.json)
  FailureProfile    failed vs survivor medians a year before failure
  RedFlags          the six red-flag checks and how often banks with each failed

Same rule as the web dashboard: no model score is exported for any bank
that is still open. Only reported facts per named bank.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi" / "data"
OUT.mkdir(parents=True, exist_ok=True)

PEERS = {
    628: "JPMorgan Chase", 3510: "Bank of America", 3511: "Wells Fargo", 7213: "Citibank",
    4297: "Capital One", 6548: "U.S. Bank", 27471: "American Express", 27314: "Synchrony",
    5649: "Discover", 57512: "Western Alliance (Phoenix)",
}


def pretty_name(raw):
    """FDIC names are upper case; .title() mangles acronyms. Fix the common ones."""
    s = str(raw).replace("&", " & ").title()
    fixes = {"Na": "N.A.", "Nb": "N.B.", "Natl": "National", "Assn": "Association", "Usa": "USA",
             "Fsb": "FSB", "Bny": "BNY", "Hsbc": "HSBC", "Umb": "UMB", "Cibc": "CIBC", "Td": "TD",
             "Pnc": "PNC", "Tr": "Trust", "Co": "Co.", "Bmo": "BMO", "Ubs": "UBS", "Svb": "SVB",
             "Mufg": "MUFG", "Ny": "NY", "Us": "US"}
    words = [fixes.get(w, w) for w in s.split(" ")]
    s = " ".join(words).replace("Jpmorgan", "JPMorgan").replace("U S ", "U.S. ")
    return re.sub(r"\s+", " ", s).strip()


INT_COLS = {"CERT", "FailYear", "DaysOfWarning", "Banks", "CardIssuers", "Year", "QuarterNumber",
            "QuarterIndex", "SizeRank", "SortOrder"}


def save(df, name):
    df = df.copy()
    for c in df.columns:
        if c in INT_COLS:
            df[c] = pd.to_numeric(df[c]).round().astype("Int64")
    df.to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f", date_format="%Y-%m-%d")
    print(f"  {name:18s} {len(df):>7,} rows  {len(df.columns)} columns")


df = pd.read_pickle(ROOT / "data" / "processed" / "panel.pkl")
fail = pd.read_csv(ROOT / "data" / "processed" / "failures_clean.csv")
M = json.loads((ROOT / "output" / "findings_model.json").read_text())
A = json.loads((ROOT / "output" / "findings_analysis.json").read_text())
print("Power BI export:")

# ------------------------------------------------------------------ Quarters
q = (df[["quarter", "date"]].drop_duplicates().sort_values("date").reset_index(drop=True))
q["Year"] = q["date"].dt.year
q["QuarterNumber"] = q["date"].dt.quarter
q["QuarterIndex"] = range(1, len(q) + 1)
q = q.rename(columns={"quarter": "Quarter", "date": "QuarterEnd"})
save(q[["QuarterEnd", "Quarter", "Year", "QuarterNumber", "QuarterIndex"]], "Quarters")

# ------------------------------------------------------------------ IndustryQuarter
g = df.groupby("date")
ind = pd.DataFrame({
    "Banks": g["CERT"].nunique(),
    "AssetsBn": g["ASSET"].sum() / 1e6,
    "DepositsBn": g["DEP"].sum() / 1e6,
    "UninsuredDepositsBn": g["DEPUNINS"].sum() / 1e6,
    "LoansBn": g["LNLSGR"].sum() / 1e6,
    "NoncurrentLoansBn": g["NCLNLS"].sum() / 1e6,
})
top = df.sort_values("ASSET", ascending=False)
ind["Top10AssetsBn"] = top.groupby("date").head(10).groupby("date")["ASSET"].sum() / 1e6
ind["Top4AssetsBn"] = top.groupby("date").head(4).groupby("date")["ASSET"].sum() / 1e6

card = df[df["LNCRCD"] > 0].copy()
card["p3_amt"] = card["P3CRCDR"] / 100 * card["ASSET"]      # FDIC ratio is over total assets
cg = card.groupby("date")
ind["CardLoansBn"] = cg["LNCRCD"].sum() / 1e6
ind["CardChargeOffsQtrBn"] = cg["NTCRCDQ"].sum() / 1e6
ind["CardPastDue30to89Bn"] = cg["p3_amt"].sum() / 1e6
ind["CardIssuers"] = cg["CERT"].nunique()
ind = ind.reset_index().rename(columns={"date": "QuarterEnd"})
save(ind, "IndustryQuarter")

# ------------------------------------------------------------------ Banks + BankQuarter
max_assets = df.groupby("CERT")["assets_bn"].max()
keep = set(max_assets[max_assets >= 10].index) | set(df.loc[df["STALP"] == "AZ", "CERT"])
sub = df[df["CERT"].isin(keep)].sort_values(["CERT", "date"])
last = sub.groupby("CERT").tail(1).set_index("CERT")
latest_q = df["date"].max()


def size_band(a):
    return ("$1tn+" if a >= 1000 else "$100bn-1tn" if a >= 100 else "$10bn-100bn" if a >= 10
            else "$1bn-10bn" if a >= 1 else "Under $1bn")


banks = pd.DataFrame({
    "CERT": last.index.astype(int),
    "BankName": [PEERS.get(int(c), pretty_name(n)) for c, n in zip(last.index, last["NAME"])],
    "State": last["STALP"].values,
    "City": last["CITY"].astype(str).str.title().values,
    "Status": np.where(last["failed_ever"], "Failed",
                       np.where(last["date"] == latest_q, "Open", "Merged or closed")),
    "LastReported": last["date"].values,
    "LastAssetsBn": last["assets_bn"].values,
    "PeakAssetsBn": max_assets.loc[last.index].values,
    "SizeBand": [size_band(a) for a in last["assets_bn"]],
    "PeerBank": ["Yes" if int(c) in PEERS else "No" for c in last.index],
    "Arizona": np.where(last["STALP"] == "AZ", "Yes", "No"),
})
fd = fail.dropna(subset=["CERT"]).drop_duplicates("CERT").set_index("CERT")["faildate"]
banks["FailDate"] = banks["CERT"].map(fd)
banks.loc[banks["Status"] != "Failed", "FailDate"] = None
# Power BI sorts the bank picker by SizeRank, which needs one name per bank.
dup = banks["BankName"].duplicated(keep=False)
banks.loc[dup, "BankName"] = banks.loc[dup, "BankName"] + " (" + banks.loc[dup, "City"] + ", " + banks.loc[dup, "State"] + ")"
dup = banks["BankName"].duplicated(keep=False)
banks.loc[dup, "BankName"] = banks.loc[dup, "BankName"] + " #" + banks.loc[dup, "CERT"].astype(str)
assert banks["BankName"].is_unique
banks = banks.sort_values("PeakAssetsBn", ascending=False)
banks["SizeRank"] = range(1, len(banks) + 1)
save(banks, "Banks")

# Trailing four-quarter card charge-off rate, per bank
sub = sub.copy()
sub["card_nco_t4"] = (sub.groupby("CERT")["NTCRCDQ"].transform(lambda s: s.rolling(4, min_periods=4).sum())
                      / sub.groupby("CERT")["LNCRCD"].transform(lambda s: s.rolling(4, min_periods=4).mean()) * 100)
# Rates on a tiny card book are noise (Western Alliance swings from -9% to +45%), so
# only report a rate when the bank averaged at least $1bn of card loans over the 4 quarters.
avg_card = sub.groupby("CERT")["LNCRCD"].transform(lambda s: s.rolling(4, min_periods=4).mean())
sub.loc[(sub["LNCRCD"] <= 0) | (avg_card < 1e6), "card_nco_t4"] = np.nan
bq = pd.DataFrame({
    "CERT": sub["CERT"].astype(int),
    "QuarterEnd": sub["date"],
    "AssetsBn": sub["assets_bn"],
    "DepositsBn": sub["DEP"] / 1e6,
    "LoansBn": sub["LNLSGR"] / 1e6,
    "CardLoansBn": sub["LNCRCD"] / 1e6,
    "ROA": sub["ROA"],
    "NetInterestMargin": sub["NIMY"],
    "EfficiencyRatio": sub["EEFFR"],
    "Tier1Leverage": sub["RBC1AAJ"],
    "NoncurrentLoansPct": sub["NCLNLSR"],
    "NetChargeOffPct": sub["NTLNLSR"],
    "UninsuredDepositPct": sub["uninsured_share"],
    "UnrealLossPctTier1": sub["unreal_loss_to_t1"],
    "DepositGrowthYoY": sub["dep_growth_yoy"],
    "CardChargeOffT4": sub["card_nco_t4"],
})
num = bq.select_dtypes("number").columns
bq[num] = bq[num].replace([np.inf, -np.inf], np.nan)
save(bq, "BankQuarter")

# ------------------------------------------------------------------ Failures since 2007
f = fail[fail["RESTYPE"] == "FAILURE"].copy()
f["faildate"] = pd.to_datetime(f["faildate"])
f = f[f["faildate"] >= "2007-01-01"]
failures = pd.DataFrame({
    "CERT": f["CERT"],
    "BankName": f["NAME"].map(pretty_name),
    "City": f["CITY"].astype(str).str.title(),
    "State": f["PSTALP"],
    "FailDate": f["faildate"].dt.date,
    "FailYear": f["faildate"].dt.year,
    "AssetsBn": f["QBFASSET"] / 1e6,
    "DepositsBn": f["QBFDEP"] / 1e6,
    "CostToFundBn": f["COST"] / 1e6,
    "Acquirer": f["BIDNAME"].fillna("None (payout)").map(lambda s: s if s == "None (payout)" else pretty_name(s)),
    "ResolutionType": f["RESTYPE1"],
}).sort_values("FailDate")
save(failures, "Failures")

# ------------------------------------------------------------------ FailedBankWarning
# Rebuild the bank-level backtest result from the stored quarterly scores.
# A bank-quarter is flagged when it sits in the top 2% of that quarter's scores.
sh = pd.read_pickle(ROOT / "data" / "processed" / "score_history.pkl")
pos = df[df["fails_within_1y"]][["CERT", "quarter", "date", "fail_date", "NAME", "STALP", "assets_bn"]]
pos = pos.merge(sh, on=["CERT", "quarter"], how="inner")
pos = pos[pos["date"] <= pd.Timestamp(M["split"]["label_cutoff"])]   # same cut-off as the backtest
pos["flagged"] = pos["pct_rank"] >= 98
rows = []
for cert, gg in pos.groupby("CERT"):
    gg = gg.sort_values("date")
    fl = gg[gg["flagged"]]
    rows.append({
        "CERT": int(cert), "BankName": pretty_name(gg["NAME"].iloc[-1]), "State": gg["STALP"].iloc[-1],
        "FailDate": gg["fail_date"].iloc[0].date(), "FailYear": gg["fail_date"].iloc[0].year,
        "AssetsBnBeforeFailure": gg["assets_bn"].iloc[-1],
        "FlaggedInAdvance": "Yes" if len(fl) else "No",
        "DaysOfWarning": (gg["fail_date"].iloc[0] - fl["date"].min()).days if len(fl) else None,
        "HighestRiskPercentile": gg["pct_rank"].max(),
    })
fbw = pd.DataFrame(rows).sort_values("FailDate")
bl = M["bank_level"]
assert len(fbw) == bl["failed_banks_test"], (len(fbw), bl)
assert (fbw["FlaggedInAdvance"] == "Yes").sum() == bl["flagged_before_failure"]
assert int(fbw["DaysOfWarning"].median()) == bl["median_days_warning"]
save(fbw, "FailedBankWarning")

# ------------------------------------------------------------------ small result tables
mr = pd.DataFrame(M["model_results"]).rename(columns={
    "screen": "Screen", "auc": "AUC", "capture_top1": "CaptureTop1", "capture_top2": "CaptureTop2",
    "capture_top5": "CaptureTop5", "precision_top1": "PrecisionTop1", "precision_top2": "PrecisionTop2",
    "precision_top5": "PrecisionTop5"})
nc = M["no_capital_variant"]
mr = pd.concat([mr, pd.DataFrame([{"Screen": "D. Logistic, no capital ratios", "AUC": nc["auc"],
                                   "CaptureTop2": nc["capture_top2"], "PrecisionTop2": nc["precision_top2"]}])])
mr["SortOrder"] = range(1, len(mr) + 1)
save(mr, "ModelResults")

prof = pd.DataFrame(A["q5"]["profile"]).rename(columns={
    "metric": "FieldCode", "label": "Measure", "failed_median": "FailedMedian", "survivor_median": "SurvivorMedian"})
prof["SortOrder"] = range(1, len(prof) + 1)
save(prof, "FailureProfile")

rf = pd.DataFrame(M["flag_lift"]).rename(columns={
    "flag": "RedFlag", "share_of_bank_quarters": "PctOfBankQuarters",
    "fail_rate_if_on": "FailRateIfOn", "fail_rate_if_off": "FailRateIfOff"})
rf["TimesMoreLikely"] = rf["FailRateIfOn"] / rf["FailRateIfOff"]
save(rf, "RedFlags")
print(f"wrote {OUT}")
