# October and November 2026 KPI results

`PROCESSED` means the configured comparison completed. A monthly KPI PASS is
reported separately and is based on the product’s configured target. The tables
below do not imply overall contractual acceptance.

## November: consolidated campaign report

The saved `validation/report/kpi_monthly_summary.json` shows the monthly date
target met for every scored product except 07 and 08.

| Product | Qualifying dates / target | Monthly KPI |
| --- | ---: | --- |
| S5-02-01 | 11 / 5 | PASS |
| S5-02-02 | 30 / 5 | PASS |
| S5-02-03 | 16 / 5 | PASS |
| S5-02-04 | 19 / 5 | PASS |
| S5-02-05 | 5 / 5 | PASS |
| S5-02-06 | 29 / 5 | PASS |
| S5-02-07 | 0 / 1 | PENDING_REFERENCE |
| S5-02-08 | 0 / 1 | PENDING_REFERENCE |
| S5-02-09 | 10 / 5 | PASS |
| S5-02-10 | 14 / 5 | PASS |
| S5-02-11 | 29 / 5 | PASS |

For 03, the operative comparison is ERA5 FDIR converted to direct normal with
clear-cell selection from FDIR/CDIR, at least 25% clear-cell support per sub-AOI,
and the unchanged 20% rRMSE threshold. For 04, date decisions use the official
gauge-uncertainty lower-bound pixel/tile method; raw rainy-hour rRMSE remains a
separate reported metric. Completed 06 comparisons are PROCESSED; F1 pass/fail
is shown in the KPI report.

## October: saved successful runs

October outputs are in separate workdirs rather than one consolidated campaign
report. The latest saved workdirs show:

| Product | Qualifying dates / target | Evidence |
| --- | ---: | --- |
| S5-02-01 | 19 / 5 | `validation/uat-validation/report/kpi_monthly_summary.json` |
| S5-02-03 | 27 / 5 | `validation/era5-clear-cell-operative-2026-10/report/kpi_monthly_summary.json`; operative clear-cell v4 |
| S5-02-04 | 18 / 5 | `validation/october-2026-full/report/kpi_monthly_summary.json`; official uncertainty lower-bound KPI |
| S5-02-09 | 18 / 5 | `validation/uat-validation/report/kpi_monthly_summary.json` |

The local October archive has no final monthly KPI summary for 02, 05, 06, 10
or 11. Those products are not marked PASS or FAIL here. Product 07 is
PENDING_REFERENCE. Product 08 has no GOSAT reference, and its October registry
row also records an incomplete production-asset download; that delivery error
is not recast as a reference-only outcome.

## Reference availability

The configured 07/08 reference is monthly NIES GOSAT. No October or November
2026 reference is cached, so those months remain unscored and do not count as
KPI failures. The NASA ACOS GOSAT Level-2 experiment is not used as a replacement
reference for these months.
