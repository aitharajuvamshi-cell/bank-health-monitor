# US Bank Health Monitor: the complete guide

This guide explains the whole project: where the data came from, every field and term, each step of the work, the ten business questions and their answers, the early-warning model, the Power BI report, and the automation. Numbers are from the run with data through 2026 Q2.

How to use it: read sections 1 to 6 first. They are what you need to talk about the project. Sections 7 to 12 go deeper. Section 13 is a glossary of every term. Sections 14 to 16 prepare you for interviews.

## 1. The 30-second version (say this out loud)

"I wanted to work with real bank data, so I used the FDIC's public API, which has the quarterly Call Report for every insured bank in the US. I pulled 78 quarters, 2007 to 2026, about 487,000 bank-quarter records, and joined them to the FDIC's list of bank failures. I cleaned it in Python, answered ten business questions, and built two dashboards, one on the web and one in Power BI. The most interesting part was an early-warning screen. I trained it only on the 2008-2011 crisis and tested it on the years after. It flagged about 90% of the banks that later failed, around ten months ahead. Then I showed where it fails. It rated Silicon Valley Bank as low risk in 2022, because SVB's loans were fine. Its problem was uninsured deposits and losses on its bond portfolio, which a credit-based screen never looks at."

## 2. The project in numbers

| Item | Number |
|---|---|
| Quarters of data | 78 (2007 Q1 to 2026 Q2) |
| Bank-quarter rows pulled | 487,729 |
| Rows after cleaning | 486,405 |
| Different banks seen | 9,132 |
| Fields pulled per bank-quarter | 49 |
| Columns after cleaning (with derived measures) | 90 |
| Bank failures in the FDIC list (since 1934) | 4,117 records |
| Failures since 2007 | 552 (551 matched to a Call Report) |
| Banks in the Power BI and web bank explorer | 354 (every bank ever $10bn+, plus every Arizona bank) |
| Business questions answered | 10 |
| Power BI report | 9 tables, 35 measures, 6 pages, 46 visuals |

## 3. Where everything is

| File or folder | What it does | What to remember |
|---|---|---|
| `src/01_fetch_fdic.py` | Downloads 78 quarters of Call Report data and the failures table from `api.fdic.gov` | Public API, no key. One request per quarter, CSV format. Skips quarters already on disk. |
| `src/02_clean.py` | Combines the files into one table, cleans it, builds 20 derived measures | Every cleaning rule writes a count to `output/data_quality.json` |
| `src/03_analysis.py` | Answers Q1-Q5, Q9, Q10 | Writes `output/findings_analysis.json` |
| `src/04_early_warning.py` | Builds and tests the failure screens (Q6-Q8) | Writes `output/findings_model.json`; named watchlist goes to `output/local_only/` (never published) |
| `src/05_build_dashboard.py` | Builds the web dashboard `docs/index.html` from the JSON | No number is typed into the page by hand |
| `src/07_write_report.py` | Builds `docs/REPORT.md` from the JSON | Same rule |
| `src/08_export_powerbi.py` | Exports 9 clean tables for Power BI to `powerbi/data/` | Checks its numbers against the model results before saving |
| `powerbi/build_pbip.py` | Writes the Power BI project: data model, measures, 6 pages | Text files, so GitHub shows every change |
| `powerbi/BankHealthMonitor.pbip` | Double-click to open the report in Power BI Desktop | Reads the CSVs from GitHub |
| `src/make_synthetic.py` | Makes a fake copy of the data with the same columns | For safe sharing and testing |
| `src/06_claude_memo.py` | Asks Claude to draft a memo from summary numbers only | Never sends row-level data; off by default |
| `run_all.py` | Runs every step in order | `--no-fetch` skips the download |
| `.github/workflows/quarterly-refresh.yml` | Re-runs everything each quarter on GitHub | Commits the new dashboard, report and Power BI data |

## 4. The data

### 4.1 Where it comes from

**Source:** the FDIC BankFind Suite API, `https://api.fdic.gov/banks`. It is public and needs no key. Two endpoints were used:

- `/financials`: the Call Report for every bank for one quarter. One request per quarter (filter `REPDTE:YYYYMMDD`, up to 10,000 rows, CSV format). A quarter has 4,300 to 8,700 rows depending on the year.
- `/failures`: every FDIC bank failure since 1934.

A third request downloads the FDIC's field dictionary, so each field code has an official title.

**What a Call Report is:** every FDIC-insured bank files one each quarter with its regulator: balance sheet, income, loan quality and capital. Each bank has a permanent ID, the **certificate number (CERT)**. JPMorgan Chase Bank is CERT 628.

**Units:** the FDIC reports dollars in thousands. A value of 4,091,315,000 means $4.09 trillion. Ratio fields are already in percent (1.59 means 1.59%).

**Bank, not holding company:** the data is for the bank charter (JPMorgan Chase Bank, N.A.), not the parent company (JPMorgan Chase & Co.). Numbers will not match an earnings release exactly. Say this before anyone asks.

### 4.2 The 49 Call Report fields

| Field | FDIC title | Plain meaning | Unit |
|---|---|---|---|
| `CERT` | FDIC Certificate # | Permanent bank ID | ID |
| `NAME` | Institution name | Bank name | text |
| `STALP` | State | State of the head office | text |
| `CITY` | City | City of the head office | text |
| `BKCLASS` | Institution class | Charter type (national bank, state bank, savings bank and so on) | code |
| `SPECGRP` | Asset concentration hierarchy | The FDIC's label for what the bank mostly does (for example credit card, commercial, mortgage) | code |
| `CB` | Community bank | 1 if the FDIC counts it as a community bank | flag |
| `NAMEHCR` | Bank holding company | Name of the top parent company | text |
| `REPDTE` | Report date | The quarter-end date of the filing | date |
| `ASSET` | Total assets | Everything the bank owns: loans, bonds, cash | $000 |
| `DEP` | Total deposits | Money customers keep at the bank | $000 |
| `COREDEP` | Core deposits | Stable deposits, excluding large time deposits and brokered deposits | $000 |
| `BRO` | Brokered deposits | Deposits gathered through brokers, which leave fast | $000 |
| `DEPUNINS` | Estimated uninsured deposits | Deposits above the $250,000 FDIC limit | $000 |
| `DEPINS` | Estimated insured deposits | Deposits the FDIC guarantees | $000 |
| `OFFDOM` | Number of domestic offices | Branches in the US | count |
| `NETINC` | Net income | Profit, year to date | $000 |
| `ROA` | Return on assets | Profit as % of assets, annualized | % |
| `ROAQ` | Quarterly return on assets | Same, for the quarter alone | % |
| `ROE` | Return on equity | Profit as % of shareholders' capital | % |
| `NIMY` | Net interest margin | Interest earned minus interest paid, as % of earning assets | % |
| `EEFFR` | Efficiency ratio | Costs as % of revenue. Lower is better | % |
| `EQ` | Equity capital | Shareholders' capital | $000 |
| `EQV` | Equity capital / assets | Capital as % of assets | % |
| `RBC1AAJ` | Leverage ratio | Tier 1 capital as % of average assets (the "Tier 1 leverage ratio") | % |
| `RBC1RWAJ` | Tier 1 risk-based capital ratio | Tier 1 capital as % of risk-weighted assets | % |
| `RBCT1J` | Tier 1 capital | Core capital in dollars | $000 |
| `LNLSGR` | Total loans and leases | All loans before reserves | $000 |
| `LNLSNET` | Net loans and leases | Loans minus the loan loss reserve | $000 |
| `NCLNLS` | Noncurrent loans | Loans 90+ days late or no longer earning interest | $000 |
| `NCLNLSR` | Noncurrent loans / loans | The same as % of loans | % |
| `NTLNLSR` | Net charge-offs / loans | Loans written off, minus recoveries, as % of loans (year to date, annualized) | % |
| `NTLNLSQR` | Net charge-offs / loans, quarterly | The same, for the quarter alone | % |
| `LNATRESR` | Loan loss reserve / loans | Money set aside for expected losses, as % of loans | % |
| `NPERFV` | Nonperforming assets / assets | Bad loans plus repossessed property, as % of assets | % |
| `LNLSDEPR` | Net loans / deposits | How much of the deposit base is lent out | % |
| `LNCRCD` | Credit card loans | Card balances outstanding | $000 |
| `NTCRCDQ` | Card net charge-offs, quarter | Card balances written off in the quarter, minus recoveries | $000 |
| `NTCRCDR` | Card net charge-off ratio | The FDIC's own card charge-off ratio (pulled for reference) | % |
| `P3CRCDR` | Card 30-89 days past due ratio | Card balances 30-89 days late, **divided by total assets** (see section 11) | % |
| `P9CRCDR` | Card 90+ days past due ratio | Card balances 90+ days late, divided by total assets | % |
| `LNRECONS` | Construction and land loans | Loans to build or develop property | $000 |
| `LNRENRES` | Nonfarm nonresidential real estate loans | Commercial property loans (offices, shops, hotels) | $000 |
| `LNRENROW` | Owner-occupied nonresidential | The part of `LNRENRES` where the borrower uses the building | $000 |
| `LNREMULT` | Multifamily loans | Loans on apartment buildings | $000 |
| `SCHA` | Held-to-maturity securities, cost | What the bank paid for bonds it plans to keep | $000 |
| `SCHF` | Held-to-maturity securities, fair value | What those bonds are worth today | $000 |
| `SCAA` | Available-for-sale securities, cost | What the bank paid for bonds it may sell | $000 |
| `SCAF` | Available-for-sale securities, fair value | What those bonds are worth today | $000 |

### 4.3 The failures table

| Field | Meaning |
|---|---|
| `CERT` | The failed bank's certificate number (blank for 485 old records, which are dropped) |
| `NAME`, `CITY`, `PSTALP` | Bank name, city, state |
| `FAILDATE` | Date the bank was closed |
| `QBFASSET`, `QBFDEP` | Assets and deposits at failure ($000) |
| `COST` | The FDIC's estimated loss to the Deposit Insurance Fund ($000). Recent years are still estimates |
| `RESTYPE` | FAILURE or ASSISTANCE. The 593 assistance deals (the bank was helped, not closed) are excluded |
| `RESTYPE1`, `BIDNAME` | How the failure was handled and which bank took it over |

### 4.4 Derived measures (built in `02_clean.py`)

| Measure | Formula | Why |
|---|---|---|
| Assets ($bn) | `ASSET` / 1,000,000 | Readable size |
| Uninsured share % | `DEPUNINS` / `DEP` x 100 | Uninsured depositors run first |
| Brokered share % | `BRO` / `DEP` x 100 | Fast-leaving funding |
| Core deposit share % | `COREDEP` / `DEP` x 100 | Stable funding |
| Unrealized securities loss | (`SCHA` - `SCHF`) + (`SCAA` - `SCAF`) | Bond losses not yet taken |
| Unrealized loss % of Tier 1 | unrealized loss / `RBCT1J` x 100 | Would selling the bonds wipe out capital? |
| Non-owner CRE | `LNRECONS` + `LNREMULT` + (`LNRENRES` - `LNRENROW`) | Commercial real estate as regulators define it |
| CRE % of Tier 1 | non-owner CRE / `RBCT1J` x 100 | Regulators look closer above 300% |
| Construction % of Tier 1 | `LNRECONS` / `RBCT1J` x 100 | Regulators look closer above 100% |
| Card charge-off rate % | `NTCRCDQ` x 4 / `LNCRCD` x 100 | Quarterly card losses, annualized |
| Card share of loans % | `LNCRCD` / `LNLSGR` x 100 | How much of the bank is a card lender |
| Asset, loan, deposit growth YoY % | change vs the same bank exactly 4 quarters earlier | Fast growth often comes before trouble |
| Deposit growth QoQ % | change vs the previous quarter | Shows deposit runs (Western Alliance 2023) |
| fails_within_1y | the bank failed 1 to 365 days after this report | The target the model predicts |

### 4.5 Data quality log (from `output/data_quality.json`)

| Check | Result | What I did |
|---|---|---|
| Duplicate bank-quarters | 0 | Nothing to remove |
| Rows with zero or negative assets | 0 | Nothing to remove |
| US branches of foreign banks | 1,324 rows | Dropped: they have no capital of their own, so capital ratios do not exist |
| Savings banks before 2012 with missing fields | 15,495 rows | Flagged as "unknown", not filled with zero |
| Failures records | 4,117 raw | 593 assistance deals and 485 records with no CERT removed; 3,036 clean; 552 since 2007 |
| Failures since 2007 matched to a Call Report | 551 of 552 | One could not be matched by CERT |
| Extreme ratios (tiny or new banks) | about 1% of rows per ratio | Capped at the 1st and 99th percentile for the model only. Example: ROA capped at -4.46% and 6.47% |
| Largest share of blanks | holding company name 21.6% | Many banks have no parent company; expected |

## 5. What I did, step by step

### Step 1: Get the data

`01_fetch_fdic.py` loops over 78 quarter-end dates, asks the API for all banks in that quarter, and saves each quarter as a CSV. Quarters already downloaded are skipped, so a refresh only pulls the new quarter. If the API is busy (it sometimes returns error 429), the script waits longer and tries again, up to six times.

What to say: "I picked 49 fields up front, grouped by what they measure: identity, size and funding, earnings, capital, loan quality, credit cards, commercial real estate, and securities."

### Step 2: Clean and prepare

1. **Combine** 78 files into one table: 487,729 rows.
2. **Drop US branches of foreign banks** (1,324 rows). State Bank of India's New York branch files a Call Report but has no capital of its own.
3. **Blank vs zero.** For dollar amounts a blank usually means the bank has none of that item, so blank becomes 0. But savings banks before 2012 filed a different form without some fields. For those 15,495 rows a blank means "unknown". Filling them with zero would have created huge fake bond gains.
4. **Derived measures** (section 4.4). Growth is only computed if the bank's previous record is exactly a year earlier, so a gap in a bank's history does not create a wrong number.
5. **Outliers.** For the model only, every ratio is capped at the 1st and 99th percentile. The raw value is kept for reporting.
6. **Join failures** by CERT and add the label: did this bank fail within 365 days of this report?

### Step 3: Answer the business questions

Each question became a small calculation in `03_analysis.py` or `04_early_warning.py`. Section 6 has all ten.

### Step 4: Build and test the early-warning screen

Section 7 explains it in detail.

### Step 5: The 2023 case study

Section 8.

### Step 6: Web dashboard and report

The web dashboard is one HTML file with the data embedded, drawn with plain SVG and JavaScript (no chart library). It works offline and on GitHub Pages: https://aitharajuvamshi-cell.github.io/bank-health-monitor/. Every chart cites the FDIC field codes it uses, has hover tooltips and a "show as table" option. The page and `REPORT.md` read every number from the JSON results, so a new quarter updates every number at once.

### Step 7: Power BI report

`08_export_powerbi.py` exports nine clean tables. `build_pbip.py` writes the Power BI project from them. Section 9 explains the model, every measure and every page.

### Step 8: Automation

GitHub Actions re-runs the whole pipeline on the 1st of March, June, September and December, and commits the refreshed web dashboard, report and Power BI data. Section 10 covers this and the Claude parts.

## 6. The ten business questions

**Q1. How much has US banking consolidated?**
Why it matters: fewer, bigger banks change competition and how much risk sits in a few names.
How: count banks per quarter; rank banks by assets each quarter and add up the top 10 and top 4; a bank "exits" if its last report is before the latest quarter, and it "failed" if its CERT is in the failures list.
Answer: 8,733 banks in 2007 Q1 became 4,296 (-50.8%). Of 4,836 exits, only 551 were failures; 4,285 were mostly mergers. The top 10 banks hold 54.1% of assets, up from 45.5% (top 4: 33.6% to 40.1%). New charters nearly stopped: 278 in 2007-2009, only 56 in all of 2011-2021.

**Q2. Where is credit card stress? Does delinquency warn early?**
Why it matters: card losses are the first place consumer stress shows up, and card issuers are on my target list.
How: industry rate = sum of every bank's quarterly card charge-offs x 4, divided by the sum of card balances (dollar-weighted, so big issuers count more). For the early warning, I correlated the one-year *change* in the 30-89 day delinquency rate with the one-year change in charge-offs 0 to 4 quarters later.
Answer: charge-offs are 3.95% (2026 Q2), back to the 2019 average of 3.83%, after a low of 1.56% in 2021 Q4 and a peak of 10.77% in 2010 Q2. Delinquency changes line up best with charge-off changes 2 quarters later (correlation 0.93). That fits how cards work: a card that is 30-89 days late today is charged off at 180 days.

**Q3. How do the big consumer and card banks compare?**
How: a scorecard of 10 measures (size, deposit growth, ROA, margin, efficiency, charge-offs, noncurrent loans, leverage, uninsured share, unrealized losses) for JPMorgan Chase, Bank of America, Wells Fargo, Citi, Capital One, U.S. Bank, American Express, Synchrony and Western Alliance, against the median of the 32 banks over $100bn.
Answer: card issuers stand apart: Synchrony has the highest card charge-off rate (5.32%, last four quarters) and American Express the lowest (2.36%). That gap is about customer mix, not who manages risk better.

**Q4. Did the Wells Fargo asset cap show up in the data?**
Why it matters: the Federal Reserve capped Wells Fargo's size in 2018 after the fake-accounts scandal.
How: index each bank's assets to 2017 Q4 = 100 and follow them to 2025 Q1, when the cap ended.
Answer: yes. Wells Fargo's bank assets moved -2.1% while JPMorgan Chase grew +70.2%, Bank of America +49.3% and Citi +27.2%. Caveat: the cap applied to the holding company; this is the bank charter.

**Q5. What did failed banks look like a year before failing?**
How: for each failed bank, the report 270 to 365 days before failure; compared with every bank that did not fail within three years, in the same quarters. Medians, because averages get pulled around by tiny banks.
Answer: noncurrent loans 9.44% vs 0.85%; ROA -2.24% vs 0.84%; Tier 1 leverage 5.42% vs 10.09%; 85% were losing money vs 11%; 78% had construction loans above 100% of capital vs 13%.

**Q6. Can public data warn a year ahead?**
Answer: trained on 2007-2011, tested on 2012-2025: 105 of 117 failed banks were flagged at least once in their last year, a median 293 days ahead. A simple six-check rule gets most of the way (section 7).

**Q7. Why did the 2023 failures slip through?**
Answer: the credit screen ranked Silicon Valley Bank safer than 77% of big banks. Its risk was funding: 86.4% of deposits uninsured and bond losses worth 104.1% of Tier 1 capital (section 8).

**Q8. What does the screen say today?**
Answer: 86 banks flagged in 2026 Q2, together 0.44% of system assets ($117bn), median size $374m, largest $42.8bn. 44% of them are losing money. None of the 159 banks over $10bn meets both 2023-style funding cut-offs today. The names are kept off every public page (section 12).

**Q9. What have failures cost the deposit insurance fund?**
How: sum the FDIC's estimated cost per failure.
Answer: about $107bn since 2007. 2009-2011: $47.9bn across 389 failures. 2023 alone: $34.3bn from just a few very large banks. Small failed banks lost more per dollar (22.6% of assets vs 7.1% for large ones). 12 failures show a cost of 0, including Signature Bank, so the 2023 figure is a floor.

**Q10. Local view: Arizona**
Answer: Arizona went from 53 banks to 13, with 15 failures since 2007. Phoenix-based Western Alliance lost 11.3% of its deposits in the March 2023 quarter ($53.9bn to $47.9bn), then cut its uninsured share from 55% to 28.6% by the end of 2023. Deposits are now $82.3bn.

## 7. The early-warning screen in detail

**The question:** using only what is in the public filings, can we pick out banks that will fail within a year?

**Data shape:** one row per bank per quarter. The target is 1 if the bank failed within 365 days, else 0. Failure is rare: 0.125% of bank-quarters in the test period.

**Time-based split, not random.** If rows were shuffled randomly, the same bank's 2010 Q1 and 2010 Q2 reports could land on both sides, and the model would effectively see the answer. Training on 2007-2011 (163,108 rows) and testing on 2012 Q1 to 2025 Q2 (305,836 rows) means the model is judged on years it never saw.

**Label cut-off.** Reports from the last year are not scored, because we do not know yet whether those banks will fail within a year (cut-off date 2025-07-17).

**Three screens, simplest first:**

1. **Red-flag rule.** Count six warning signs: noncurrent loans above 3%, ROA below 0, Tier 1 leverage below 8%, brokered deposits above 10%, construction loans above 100% of capital, non-owner CRE above 300% of capital. Anyone could do this in Excel.
2. **Logistic regression** on 14 capped ratios. Inputs standardized so weights can be compared. `class_weight="balanced"` because failures are so rare. Missing values filled with the median plus a flag column.
3. **Gradient boosting.** A more flexible model; harder to explain.

**Results on the test years:**

| Screen | AUC | Caught at top 2% | Hit rate at top 2% |
|---|---|---|---|
| A. Red-flag rule | 0.943 | 83.0% | 5.2% |
| B. Logistic regression | 0.953 | 86.9% | 5.4% |
| C. Gradient boosting | 0.968 | 87.5% | 5.5% |
| D. Logistic, no capital ratios | 0.918 | 83.6% | |

**How to read them:**

- **AUC:** pick one failing and one healthy bank-quarter at random; AUC is the chance the model scores the failing one higher. 0.5 is a coin flip, 1.0 is perfect.
- **Caught at top 2%:** if examiners review the riskiest 2% of banks each quarter (about 110 banks), the share of all failures in that group.
- **Hit rate at top 2%:** of the flagged bank-quarters, the share that actually failed within a year. About 1 in 18. Low in absolute terms, but about 43 times better than random.

**Which inputs matter most** (logistic weights, standardized): Tier 1 leverage (-2.79, more capital means less risk), equity % of assets (-1.72), ROA (-0.65), noncurrent loans (+0.46), brokered deposits (+0.42), construction loans (+0.40).

**The point to make:** the simple rule caught 83%, the logistic model 87%, gradient boosting 88%. The extra complexity buys about 4 points. In a real team I would ship the rule first and use the model to rank within it.

**Check without capital ratios.** Regulators close a bank largely because its capital runs out, so "low capital predicts failure" is partly circular. Without the two capital ratios the model still caught 84% (AUC 0.918).

**Bank-level view.** 105 of 117 banks that failed in the test period were flagged at least once in their last year, a median of 293 days ahead. The cost: 11.2% of banks that never failed were also flagged at some point over 13 years.

## 8. The 2023 case study

I scored the 2022 Q4 filings, the last ones before the March 2023 runs, with the same model. Among 158 banks over $10bn:

| Bank | Credit-risk percentile | Uninsured deposits | Unrealized losses % of Tier 1 |
|---|---|---|---|
| Silicon Valley Bank | 23rd (safer than 77%) | 86.4% | 104.1% |
| Signature Bank | 70th | 89.7% | 32.0% |
| First Republic Bank | 59th | 67.7% | 29.9% |
| Western Alliance (survived) | 87th | 55.0% | 18.4% |
| Median bank over $10bn | | 41.9% | 23.7% |

SVB had 0.19% noncurrent loans and was profitable, so a credit screen saw nothing. Its uninsured share was in the top 1% and its bond losses were the highest of any big bank.

**Say this part carefully.** I designed the funding check after I knew who failed. That proves a blind spot in credit-only screens. It does not prove anyone could have predicted it. Of the 10 big banks with the highest uninsured share, 3 failed and 7 did not; most of the 7 were custody banks or US arms of foreign banks, whose depositors are institutions that do not run like tech start-ups.

## 9. The Power BI report

### 9.1 How to open it

1. Install Power BI Desktop (free, Windows).
2. Double-click `powerbi/BankHealthMonitor.pbip`.
3. Click **Refresh** when it says some tables have no data. The first time, Power BI may ask how to connect to the web address; choose **Anonymous** and **Connect**.

The data loads from this project's GitHub folder, so it does not depend on local files and picks up each quarterly refresh. To use the CSVs on your own PC instead, run `python powerbi/build_pbip.py --local`, or in Power BI go to Transform data > Edit parameters and set `DataSource` to your `powerbi\data` folder.

The format is PBIP (Power BI Project): instead of one binary .pbix file, the report is a folder of text files. The data model is in TMDL files and each page and visual is a JSON file. GitHub can show exactly what changed, and the report can be rebuilt from code. To get a single .pbix file, open the project and use File > Save as.

### 9.2 The data model (star schema)

| Table | One row per | Rows | Role |
|---|---|---|---|
| `Quarters` | quarter | 78 | Date table. Every chart's time axis |
| `IndustryQuarter` | quarter | 78 | Whole-system totals (banks, assets, card loans, charge-offs) |
| `Banks` | bank | 354 | Bank list: name, state, status, size band, peer flag |
| `BankQuarter` | bank per quarter | 19,196 | Reported facts for the 354 banks |
| `Failures` | failure | 552 | Every failure since 2007 with cost |
| `FailedBankWarning` | failed bank | 117 | Backtest result per failed bank |
| `ModelResults` | screen | 4 | The model comparison table |
| `FailureProfile` | measure | 9 | Failed vs survivor medians |
| `RedFlags` | red flag | 6 | How much each flag raises the failure rate |

Relationships (many-to-one, filtering from the "one" side):

- `IndustryQuarter[QuarterEnd]` to `Quarters[QuarterEnd]`
- `BankQuarter[QuarterEnd]` to `Quarters[QuarterEnd]`
- `BankQuarter[CERT]` to `Banks[CERT]`

So picking a bank in `Banks` filters `BankQuarter`, and every time chart uses the same `Quarters` axis.

### 9.3 Measures (DAX)

DAX is Power BI's formula language. A **measure** is a formula that is calculated for whatever is on the chart (one quarter, one bank, one year). The key ones:

| Measure | DAX (simplified) | Note |
|---|---|---|
| Card Charge-off Rate | `DIVIDE(SUM(CardChargeOffsQtrBn) * 4, SUM(CardLoansBn))` | Same dollar-weighted formula as the Python. `DIVIDE` returns blank instead of an error when dividing by zero |
| Top 10 Share | `DIVIDE(SUM(Top10AssetsBn), SUM(AssetsBn))` | |
| ... (Latest) | `VAR d = CALCULATE(MAX(Quarters[QuarterEnd]), ALL(Quarters)) RETURN CALCULATE([measure], Quarters[QuarterEnd] = d)` | Finds the latest quarter, then calculates the measure only for it. Used on the cards |
| Card Charge-off Rate (2019 Avg) | `CALCULATE(AVERAGEX(VALUES(Quarters[QuarterEnd]), [Card Charge-off Rate]), Quarters[Year] = 2019)` | Average of the four quarterly rates, matching the Python |
| Catch Rate | `DIVIDE([Flagged in Advance], [Failed Banks Tested])` | 105 / 117 = 89.7% |
| Median Days of Warning | `MEDIAN(FailedBankWarning[DaysOfWarning])` | 293 |
| ROA (%) and other bank measures | `IF(HASONEVALUE(Banks[CERT]), AVERAGE(BankQuarter[ROA]))` | Blank unless exactly one bank is selected, so ratios are never added up across banks |

There are 35 measures in total; the full list is in `powerbi/BankHealthMonitor.SemanticModel/definition/tables/`.

### 9.4 The six pages

**Overview:** four headline cards, bank count over time, failures per year, card charge-offs vs delinquency, key findings.

![Overview page](../powerbi/screenshots/1-overview.png)

**Industry:** top 10 and top 4 share of assets, total assets, cost of failures per year, and every failure since 2007 sorted by size.

![Industry page](../powerbi/screenshots/2-industry.png)

**Credit cards:** latest vs 2019 charge-off rate, the industry trend, and each big issuer's charge-off rate (last four quarters) as a ranking and over time since 2015.

![Credit cards page](../powerbi/screenshots/3-credit-cards.png)

**Early warning:** catch rate, days of warning, the four screens compared, how much each red flag raises the failure rate, and the failed-vs-survivor profile.

![Early warning page](../powerbi/screenshots/4-early-warning.png)

**Backtest:** every failed bank in the test period, flagged or missed per year, with a filter for flagged / missed.

![Backtest page](../powerbi/screenshots/5-backtest.png)

**Bank explorer:** pick any of the 354 banks (opens on Western Alliance) to see assets, profitability, bad loans, uninsured deposits, capital and bond losses over 19 years.

![Bank explorer page](../powerbi/screenshots/6-bank-explorer.png)

### 9.5 How the Power BI file was checked

- Every report file was checked against Microsoft's published file schemas (59 files, 0 errors).
- The report was opened and refreshed in Power BI Desktop with the CSVs on this PC (data through 2026 Q2), and all six pages were viewed. The headline numbers match the web dashboard: 4,296 banks, 54.1%, 3.95%, 3.83%, 89.7%, 293 days, 117 and 105.
- Numbers quoted in the report's text boxes are read from the exported tables, not typed.
- The export script stops with an error if its backtest numbers do not match the model results (117 banks, 105 flagged, median 293 days).
- One data fix came from this check: Western Alliance has almost no card loans, so its card charge-off rate swung from -9% to +45%. A bank's card rate is now only shown when it held at least $1bn of card loans.

## 10. Automation, and what Claude does and does not do

**Quarterly refresh:** `.github/workflows/quarterly-refresh.yml` runs on the 1st of March, June, September and December. It pulls any new FDIC quarter, re-runs every step, and commits the new web dashboard, report, Power BI CSVs and Power BI project files. The Power BI report reads those CSVs from GitHub, so it is up to date after one Refresh click.

**Claude memo (`06_claude_memo.py`):**

- Does: builds a short summary of the results (about 11,000 characters of totals, rates and medians), checks it is not row-level (size limit, blocked keys, no long lists), writes the exact prompt to `output/memo_prompt.md`, and only with `--send` asks Claude to draft a one-page memo.
- Does not: send any bank-quarter record, the named watchlist, or anything in `output/local_only/`. It does not run by default, because the call costs money and needs an API key. It has never been sent.

**Synthetic data (`make_synthetic.py`):** 2,000 fake rows with the same columns and realistic ranges. Each column is drawn on its own, so every relationship in the real data is broken. Safe to share; useless for findings.

**Schema-only prompting (`prompts/schema_only_prompt.md`):** give an AI tool the column list and fake rows, have it write the code, then run the code locally on the real data. Why it matters for a bank: real customer data cannot be pasted into an AI tool.

## 11. Problems I caught (good interview stories)

1. **The card delinquency field was divided by the wrong thing.** `P3CRCDR` is labelled as a card delinquency ratio, but it is divided by total assets, not card loans. I noticed because JPMorgan came out at 0.05%, which is not believable for a card book. Check: $1.92bn past due / $4,091bn total assets = 0.047%, exactly the ratio. After the fix JPMorgan is 0.89%, and the lead-lag result changed from "no lead" to a clear two-quarter lead. Lesson: check a field's denominator against a dollar amount before trusting it.
2. **Blank is not always zero.** Savings banks before 2012 used a form without some fields. Filling those with zero would have created fake unrealized gains.
3. **Foreign bank branches have no capital.** 17 rows a quarter with blank equity turned out to be US branches of foreign banks. Removed, with a count.
4. **A tiny card book gives a meaningless rate.** Western Alliance's card charge-off rate swung between -9% and +45% on a near-zero balance. Fixed with a $1bn minimum.
5. **Two numbers that did not match.** The backtest counted 117 failed banks; my first Power BI export counted 119. The difference was the label cut-off: two banks only appeared in quarters after it. The export now applies the same cut-off, and an automatic check stops it if the counts ever disagree.

## 12. Decisions you may be asked to defend

| Decision | Why |
|---|---|
| Time split, not random split | Prevents leakage between quarters of the same bank; matches how the screen would be used |
| Logistic regression as the main model | Every weight is readable; a regulator or model-risk team can review it |
| Report the simple rule next to the model | The model only adds about 4 points; hiding that would oversell it |
| Kept brokered deposits in the rule even though it did not work after 2012 | The result stays visible instead of quietly dropping a failed signal |
| Top 2% per quarter as the flag threshold | Roughly 110 banks a quarter, a realistic review workload |
| Named watchlist kept off every public page | A screen is not evidence. Publicly naming small banks as flagged could cause real harm |
| Medians, not means, in the failure profile | Thousands of tiny banks would drag averages around |
| Bank charter, not holding company | That is how Call Reports are filed; stated as a limit |
| Power BI measures return blank unless one bank is picked | Adding up ratios across banks gives a wrong number |
| Power BI reads CSVs from GitHub | No local file paths; stays current with the quarterly refresh |

## 13. Glossary

### Banking terms

| Term | Meaning |
|---|---|
| AFS (available-for-sale) | Bonds the bank may sell. Shown at market value on the balance sheet |
| Asset cap (Wells Fargo) | A 2018 Federal Reserve order that stopped Wells Fargo from growing its total assets until it fixed governance problems. Lifted in 2025 |
| Bank run | Many depositors pulling money at once because they fear the bank will fail |
| Brokered deposits | Deposits placed by brokers who move money to wherever rates are highest; they leave fast |
| Call Report | The quarterly financial filing every insured bank sends its regulator |
| CAMELS | The confidential rating examiners give banks (Capital, Asset quality, Management, Earnings, Liquidity, Sensitivity). Not public, so not in this data |
| CERT | The FDIC certificate number; a bank's permanent ID |
| Charge-off | Writing a loan off as uncollectible. Net charge-offs subtract money later recovered |
| Community bank | A smaller local bank, as defined by the FDIC |
| Core deposits | Stable deposits from ordinary customers |
| CRE (commercial real estate) | Loans on offices, shops, hotels, apartments and construction. "Non-owner" means the borrower rents the building out |
| Custody bank | A bank that holds assets for big institutions (for example State Street, BNY). Its deposits are mostly uninsured but behave differently |
| De novo bank | A newly chartered bank |
| Deposit Insurance Fund (DIF) | The FDIC fund that pays insured depositors when a bank fails |
| Delinquency (30-89 days past due) | A loan payment that is late but not yet written off. Moves before charge-offs |
| Efficiency ratio | Costs as a share of revenue. 54% means 54 cents of cost per dollar earned |
| FDIC | Federal Deposit Insurance Corporation. Insures deposits up to $250,000 and closes failed banks |
| HTM (held-to-maturity) | Bonds the bank plans to keep. Carried at cost, so their losses are hidden unless you compare cost with fair value |
| Holding company | The parent company that owns the bank (JPMorgan Chase & Co. owns JPMorgan Chase Bank, N.A.) |
| Insured deposits | Deposits up to $250,000 per depositor per bank, guaranteed by the FDIC |
| Loan loss reserve | Money set aside for loan losses the bank expects |
| Net interest margin (NIM) | What the bank earns on loans and bonds minus what it pays on deposits, as % of earning assets |
| Noncurrent loans | Loans 90+ days late or no longer earning interest |
| Nonperforming assets | Noncurrent loans plus property taken back from borrowers |
| ROA (return on assets) | Profit as % of assets. Below 0 means losing money |
| ROE (return on equity) | Profit as % of shareholders' capital |
| Tier 1 capital | The strongest form of capital: mainly shareholders' equity |
| Tier 1 leverage ratio | Tier 1 capital as % of assets. The cushion. Below 5% a bank is no longer "well capitalized" |
| Uninsured deposits | Deposits above the $250,000 limit. These depositors run first |
| Unrealized loss | A bond's cost minus its current value. It becomes a real loss if the bank must sell |

### Statistics and model terms

| Term | Meaning |
|---|---|
| AUC | The chance a model scores a random positive (failing) case above a random negative one. 0.5 = coin flip, 1.0 = perfect |
| Backtest | Testing a method on past data it was not built on |
| Base rate | How common the outcome is. Here 0.125% of bank-quarters |
| Capture (recall) | Of all failures, the share the screen flagged |
| Class imbalance | When one outcome is very rare. Handled with `class_weight="balanced"` |
| Correlation | How closely two series move together, from -1 to 1 |
| Feature | An input to the model (for example ROA) |
| Gradient boosting | A model that adds many small decision trees, each fixing the last one's errors |
| Hindsight bias | Designing a test after knowing the answer, which makes it look better than it would have been |
| Lead-lag | Whether one series moves before another. Delinquency leads charge-offs by about 2 quarters |
| Leakage | When test information sneaks into training. A random split would leak here |
| Logistic regression | A model that turns a weighted sum of inputs into a probability between 0 and 1 |
| Median | The middle value. Not pulled around by extremes, unlike the average |
| Percentile | The share of values below a number. 23rd percentile = riskier than only 23% |
| Precision (hit rate) | Of the flagged cases, the share that were real |
| Standardize | Rescale inputs so each has mean 0 and spread 1, so weights can be compared |
| Time-based split | Train on earlier years, test on later years |
| Winsorize (cap) | Replace extreme values with the 1st or 99th percentile |

### Data and tools

| Term | Meaning |
|---|---|
| API | A web address that returns data to a program instead of a web page |
| CSV | A plain text table, comma-separated |
| pandas / NumPy / scikit-learn | Python libraries for tables, maths and machine learning |
| JSON | A text format for structured data. The results files are JSON |
| Pipeline | Scripts that run in a fixed order, each feeding the next |
| Synthetic data | Fake data with the same shape as the real data |
| GitHub Actions | GitHub's scheduler that runs the pipeline every quarter |
| GitHub Pages | Free hosting of the web dashboard from the `docs` folder |
| Cron | A schedule format. `0 14 1 3,6,9,12 *` = 14:00 UTC on the 1st of March, June, September, December |
| SVG | A drawing format for charts in web pages |

### Power BI terms

| Term | Meaning |
|---|---|
| Power BI Desktop | Microsoft's free Windows app for building reports |
| PBIX | The single-file Power BI format |
| PBIP (Power BI Project) | The folder format: the same report saved as text files, good for GitHub |
| Semantic model | The tables, relationships and measures behind a report |
| TMDL | The text format PBIP uses for the semantic model |
| PBIR | The text format PBIP uses for report pages and visuals |
| Power Query (M) | The step that loads and types the data. Each table here loads one CSV |
| Parameter | A setting the queries use. `DataSource` holds the data folder or web address |
| Star schema | Fact tables (numbers per quarter or per bank-quarter) linked to dimension tables (quarters, banks) |
| Relationship | A link between two tables on a shared column, such as CERT |
| DAX | Power BI's formula language for measures |
| Measure | A formula calculated for whatever is on the chart |
| CALCULATE | The DAX function that changes the filter before calculating, for example "only the latest quarter" |
| Slicer | A picker on the page that filters the visuals |
| Card | A visual that shows one big number |
| Refresh | Re-loading the data from the source |

## 14. Questions you will likely get, with answers

**"Why did you pick this data?"** I wanted real bank data, not a Kaggle sample. Call Reports are what supervisors and bank analysts use, and they cover every bank, so I could compare the banks I am applying to.

**"What is AUC and why is it not enough here?"** The chance the model ranks a random failing bank above a random healthy one. With failures at 0.1%, AUC can look great while the flagged list is mostly false alarms, so I also report how many failures land in the top 2% and how many flagged banks actually failed.

**"Isn't low capital just a symptom of failing?"** Partly, which is why I re-ran without capital ratios. It still caught 84%.

**"How would you improve it?"** Add funding signals (uninsured share, unrealized losses, deposit outflows) as a separate liquidity screen, test it on a period after it was designed, and add market data such as stock prices for listed banks.

**"Your model missed SVB. Isn't that a failure?"** It is the most useful result. It shows exactly what a credit-only screen cannot see, and why liquidity and interest-rate risk need their own monitoring.

**"Why is Synchrony's charge-off rate so much higher than Amex's?"** Different customers and products. Synchrony is mostly store cards across a broader credit range; Amex lends mostly to high-spend, high-credit customers.

**"What did you do about missing data?"** Separated "has none" (filled with 0) from "not reported" (left blank and flagged), and counted each.

**"How is the Power BI model set up?"** A star schema: a quarters table and a banks table, with fact tables for the whole system per quarter and each bank per quarter. Measures are in DAX; the bank measures return blank unless one bank is picked, so ratios are never summed across banks.

**"Why did you use DIVIDE instead of the / sign?"** DIVIDE returns blank instead of an error when the bottom number is zero, for example a bank with no card loans.

**"How does the report stay current?"** GitHub re-runs the pipeline every quarter and commits fresh CSVs. The Power BI report reads them from GitHub, so one Refresh click brings it up to date.

**"How long would this take to refresh?"** About five minutes to pull a new quarter.

**"Did you write all of this yourself?"** See section 15.

## 15. How to describe the AI-assisted part honestly

The code, including the Power BI report, was written with Claude in one working session. Do not imply you hand-wrote it over weeks. A fair way to say it:

"I used Claude as a coding assistant. I chose the data source, the questions and how to frame the results, and I checked the outputs. Several of the most important catches came from checking numbers that looked wrong. I can walk you through every step of the method."

Only say the last sentence once it is true (section 16). For Power BI in particular: if a job lists Power BI, an interviewer may ask you to build something live. Practise building at least one page yourself (section 16).

## 16. Homework before you show this to anyone

- [ ] Read sections 1 to 6 until you can explain each part without looking.
- [ ] Read section 13 and explain each banking term in your own words.
- [ ] Open the web dashboard and click every tab. For each chart, say what it shows and the one-line answer.
- [ ] Re-do the delinquency check yourself: in Excel, take JPMorgan's 2026 Q2 row and divide past-due card dollars by total assets.
- [ ] Explain the time split and why a random split would cheat.
- [ ] Explain the SVB result, including the hindsight limit, in under a minute.
- [ ] Open the Power BI report, click Refresh, and click through all six pages.
- [ ] In Power BI, build one new page yourself from the same tables: a line chart of `Noncurrent Loan Rate` by quarter and a card with the latest value. Write the `(Latest)` measure yourself, using section 9.3 as a guide.
- [ ] Practise the 30-second version in section 1 until it sounds like you.

## 17. How to run it

```bash
pip install -r requirements.txt
python run_all.py              # full run, pulls data first (about 5 minutes)
python run_all.py --no-fetch   # rebuild from data already downloaded
python powerbi/build_pbip.py   # rebuild the Power BI project files (add --local to read CSVs from this PC)
python src/06_claude_memo.py --send   # optional: Claude drafts the memo (needs an API key)
```
