# Operational KPI counting

The user-defined reporting unit is a qualifying UTC date, not a pixel, station observation or date–sub-AOI duplicate. The policy is configured in `operational_kpi_policy` and the normal PyCharm `main.py` run generates date-level and monthly outputs automatically.

- Daily products, including hourly products: **five distinct qualifying dates per month**, fifteen per quarter. Across each month's dates, at least one qualifying contribution must come from each of North, Center and South. Dates may contribute to several regions but count once to the product total. Meeting the count without the geographic spread does not meet the monthly objective.
- Hourly products 03/04/06: at least **one evaluated passing hour** qualifies a date in the relevant sub-AOI. Each hour retains its own metric, paired support and threshold. No errors, percentages or confusion counts are pooled between hours to decide a date. No additional hourly quota is introduced here.
- Monthly products 07/08: **one qualifying month per month**, three per quarter, subject to the existing GOSAT coverage gate (at least 20% Italy coverage). Only available supported AOI can be assessed; geographic spread across all three sub-AOIs is not required.
- Daily thermal, snow and AOD regional accuracy uses all eligible pairs in the date/sub-AOI, including failures. Snow F1 remains undefined when both classes contain no snow. AOD passing-station subsets remain conditional diagnostics and do not replace all-eligible regional accuracy.

The primary monthly report counts the union of qualifying sub-AOI dates. Whole-AOI sampled scores are shown separately; reference support does not imply verification of every Italy pixel. Undefined, partial-coverage, QA-excluded, pending-reference and error results are not failures and do not qualify. Revisions and product versions are deduplicated before counting. Daily products count five different dates, not five observations of one date.

`report/kpi_dates.csv` and `report/kpi_dates.json` retain per-date/per-area outcomes and evaluated/passing hour counts. `report/kpi_monthly_summary.json` records qualifying dates, regional denominators, missing/undefined/partial support, count and distribution checks. Hourly and station detail remain available separately.

## Passing-result rankings

The report also writes `report/kpi_rankings.csv`. Within each product and month it assigns two independent ordinal rankings to passing date/sub-AOI results:

- `metric_rank`: the configured KPI metric, best first (`<=` metrics ascending; `>=` metrics descending).
- `pair_support_rank`: paired sample count, descending. The count is reported alongside its support unit and is not treated as an independent-product acquisition count.

No weighted composite blends metric value and sample count. For hourly products, a date/sub-AOI contributes its best passing hour by KPI value; ties use higher support count and then earlier UTC hour. Product 04 ranks the official adjusted lower passing-pixel fraction and records its evaluable rainy-pixel count, not the separate raw rRMSE. These ranks compare passing evidence and do not alter pass/fail status or monthly KPI counts.

## Minimum support gates

Daily regional comparisons require minimum matched-pair support before a date/sub-AOI can qualify:

- S5-02-01 LST and S5-02-10 LST Downscaled: at least **10 matched pixel pairs** per date and sub-AOI.
- S5-02-09 AOD: at least **3 station-day pairs** per date and sub-AOI. Each station contributes at most one station-day pair for that date.

Below the configured minimum, the regional score is marked `INSUFFICIENT_PAIRS` and does not qualify a date. The shared LST floor excludes one-pair results while allowing smaller, still multi-pixel matchups than the previous 30-pair floor. Product 04 retains its existing **50 evaluable rainy-pixel** minimum inside the official hourly uncertainty rule. These support gates do not change the products’ rRMSE thresholds or the monthly date-count target.

Thematic threshold success, adopted methodology, declared positional accuracy, legacy reference-sample bookkeeping and overall contractual acceptance are separate. Product 03's ERA5 reference-only conversion is explicitly adopted by the user on 21 October 2026. Its within-hour constant-DNI approximation and sensitivity evidence remain documented. Other products retain their existing processing/method status; report aggregation does not silently approve unresolved scientific assumptions. Quarterly reporting must show the three monthly results, without moving excess dates from one month into another.
