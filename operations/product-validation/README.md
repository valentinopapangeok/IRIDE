# Operational Validation — IRIDE

Manually launched scientific validation for IRIDE S5-02 products. The pipeline downloads production deliveries and reference data, applies quality filters, collocates observations, calculates metrics, and keeps a local SQLite registry with reproducible evidence and HTML reports.

**Implemented:** production downloads for all eleven products; Landsat 8/9 thermal comparisons for **01 LST, 02 SST, 10 downscaled LST and 11 downscaled SST**. **05 Snow Cover** has Sentinel-2 SCL download/QA/native-cell comparisons; **09 AOD** has public AERONET download and the approved 27.5 km circular daily comparison at 550 nm. **06 Cloud** uses hourly MSG comparison and reports completed processing separately from the F1 KPI. **07 CH₄ and 08 CO₂** use the monthly GOSAT reference method; both months are pending NIES reference data, with an October 08 production-download error recorded separately. **04 Precipitation** uses the official date KPI based on the gauge-uncertainty lower-bound pixel and tile rule; raw 20% rRMSE remains reported separately. See the [Cloud](docs/CLOUD.md), [GOSAT](docs/GOSAT.md), [Precipitation](docs/PRECIPITATION.md), and [October/November results](docs/OCTOBER_NOVEMBER_2026_KPI_RESULTS.md).

**03 Solar Radiation** defaults to the user-adopted ERA5 direct-normal comparison with clear-cell screening (FDIR/CDIR >=0.8 and at least 25% sub-AOI cell support). CDS downloads and cached receipts cover both FDIR and clear-sky CDIR; see [ERA5 method and geometry limitation](docs/SOLAR_ERA5.md). CAMS BNI remains an optional supplementary cross-check.

The official post-thematic positional processing-geometry KPI is integrated for
all eleven products. Products 10 and 11 use all same-day mandatory Sentinel-3
SL_2_LST/SL_2_WST native geolocation points against their 300 m downscaled
output-cell footprints; Landsat remains thematic reference data.


Completed official comparisons use **PROCESSED**; KPI reports separately show PASS, FAIL or UNEVALUATED. In the latest consolidated November report, all scored products except 07/08 meet their monthly target. October’s saved successful reports are split across workdirs; the documented available results are in [October/November results](docs/OCTOBER_NOVEMBER_2026_KPI_RESULTS.md). Operational KPI dates and geographic distribution are reported separately from legacy reference-sample accounting; see [KPI counting](docs/KPI_COUNTING.md). The shipped campaign is **1 October–31 December 2026**. Thermal rRMSE uses the absolute mean paired reference temperature **in Celsius**; this convention is explicit and scale dependent.

## Quick start

Python **3.11 or 3.12** is tested. From a terminal:

```bash
git clone https://github.com/valentinopapangeok/operational-validation-IRIDE.git
cd operational-validation-IRIDE
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[scientific,dev]'
python tools/doctor.py
python -m unittest discover -s tests -v
python tools/smoke_test.py
iride-validate --status
iride-validate --report --open-report
```

The synthetic smoke test runs the actual thermal and solar adapters, collocation, metrics, plots and registry **without credentials or network access**. Its generated report is `validation/smoke/report/validation_report.html`; these are explicitly synthetic measurements.

Windows and MinIO installation instructions are in [Installation](docs/INSTALLATION.md). The repository includes the exact land and marine AOI geometries and extracted validation-plan requirements. No private production data, caches, local absolute paths or real credentials are needed to clone and run the tests.

## PyCharm: connect VPN and press Run

After installing dependencies and MinIO `mc`, place the supplied private credential files in `credentials/`, connect the VPN, and run root **`main.py` with no arguments**. It discovers every campaign delivery, downloads inputs for implemented adapters, refreshes needed references, validates, and rebuilds the report. Paths are resolved from the repository, independent of the IDE working directory. See [PyCharm guide](docs/PYCHARM.md).

```bash
python main.py
# Installed equivalent:
iride-validate --run
```

For a bounded autonomous run, the canonical inputs are an inclusive date range
and one or more products:

```bash
iride-validate --run --start-date 2026-10-01 --end-date 2026-10-31 --products S5-02-03 S5-02-05
```

The run discovers and downloads only those products in that date window, then
executes thematic validation followed by each enabled post-thematic positional
stage. The legacy singular `--product` and timestamp filters remain supported.

Product 04 uses the integrated targeted regional-gauge adapter and the approved official uncertainty lower-bound date KPI; missing reference extracts remain pending. Cloud and monthly GOSAT comparisons are integrated. Solar, snow and AOD run automatically; AOD uses the approved 27.5 km circular method at 550 nm. An operationally successful run does not imply accepted validation samples.

## Run against production

Install MinIO **`mc`**, connect to the approved IRIDE network/VPN, and obtain read-only production access. Create the external credential file described in [Credentials](docs/CREDENTIALS.md); drop the privately supplied files into `credentials/bucket.env` and `credentials/downloaders.env` (automatically discovered, ignored by Git). Alternatively reuse an existing `iride-prod` MinIO alias.

```bash
# Read-only connectivity/inventory check; no asset downloads
iride-validate --inventory-only --product S5-02-02

# Latest production acquisition per product, followed by local validation
iride-validate --download-latest

# Search only: public Landsat catalogue, no production credentials needed
iride-validate --landsat-search --as-of 2026-10-09

# Download references and matching production dates; then compare
iride-validate --landsat --as-of 2026-10-09

# Modest initial reference-only trial; skip private production access
iride-validate --landsat --max-scenes 1 --skip-matching-deliveries

# Reuse local data and refresh comparisons without network downloads
iride-validate --product S5-02-02
```

`--product` restricts S5 downloads/comparisons; the Landsat reference search/cache is shared across thermal products. `--max-scenes` limits reference downloads, not the search or all matching S5 dates. No background scheduler is installed. Do not launch two processes against the same state directory.

## Guides

| Guide | Purpose |
|---|---|
| [Installation](docs/INSTALLATION.md) | Operating systems, Python environment, GIS libraries and MinIO |
| [Credentials](docs/CREDENTIALS.md) | Exact files/variables, precedence, network and permissions |
| [Runbook](docs/RUNBOOK.md) | Daily commands, outputs, retries, campaign changes and exit codes |
| [Configuration](docs/CONFIGURATION.md) | AOIs, manifest paths, scientific policies and reference settings |
| [Adding products](docs/ADDING_PRODUCTS.md) | Adapter contract, registration, evidence, metrics and tests |
| [Architecture](docs/ARCHITECTURE.md) | Registry states and integration contracts |
| [Snow methodology](docs/SNOW.md) | Sentinel-2 SCL mapping, QA and native-cell comparison |
| [AOD methodology](docs/AOD.md) | Wavelength, AERONET levels and station-day comparison |
| [Delivered support](docs/PRODUCT_SUPPORT.md) | Optional production QA/time/wavelength assets downloaded automatically |
| [Solar methodology](docs/SOLAR_CAMS.md) | Equivalent DNI/BNI cross-check and ADS access |
| [Landsat methodology](docs/LANDSAT.md) | Scaling, QA, spatial support, rRMSE and limitations |
| [Requirements](docs/REQUIREMENTS.md) | Imported workbook targets and sampling requirements |
| [Testing](docs/TESTING.md) | Offline checks, clean installs and optional integration tests |
| [Processing geometry](docs/POSITIONAL_GEOMETRY.md) | Separate post-report evidence on processing-induced grid displacement |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Installation, credentials, VPN, availability and scientific states |
| [Contributing](CONTRIBUTING.md) | Development workflow and review expectations |

## Repository layout

```text
s5validation/       installed Python package, CLI and scientific adapters
config/             portable campaign defaults and extracted workbook provenance
aoi/                exact versioned land/marine GeoJSON geometries
docs/               operator and contributor guides
examples/           credential template and adapter skeleton
tools/              offline doctor, synthetic smoke test, workbook importer
tests/              network-free scientific and lifecycle tests
validation/         ignored local manifest, cache, database, results and reports
```

The original validation workbook is not distributed. `config/validation_plan_source.json` preserves its filename, SHA-256, exact requirement text and merged-cell addresses. Runtime folders are checked/created on every launch. Raw data, populated environment files and runtime outputs stay outside Git. Software licensing has not been assigned; repository access does not grant rights to redistribute underlying data.

Reference inputs are retained and verified for reuse across runs. See [reference cache retention](docs/REFERENCE_CACHE.md) before moving or cleaning a cache.

## Persistent reference cache

Downloaded scientific reference snapshots, checksum receipts and comparison evidence are retained under the configured workdir. Verified usable inputs are reused on later launches. No automatic cleanup removes the local reference cache. AERONET now also reuses verified available observations without HTTP downloads; missing quality levels can still be checked for newly published data. Set `aeronet.refresh_cached_references: true` only for an intentional source refresh; older raw snapshots remain retained.

For long asynchronous product 04 campaigns, [continue the cached campaign](docs/PRECIPITATION.md#continue-a-multi-date-campaign) with `python tools/continue_precipitation.py`. Explicitly authorized MeteoHub server-file archiving can recycle provider quota after successful local verification; this never deletes local reference data.

Products 03, 04 and 06 also share a [bounded November hourly continuation](docs/HOURLY_CAMPAIGN.md) that awaits CDS requests, resumes precipitation jobs, and paces cloud scans under provider and local budgets.

Hourly products **03/04/06** report **passing hours / evaluated hours**, with individual UTC-hour scores in `report/hourly_scores.csv` and campaign/monthly counts in `hourly_summary.csv`. Earlier daily aggregations for those hourly products are superseded. Each hour remains independent; AOD retains its approved daily method.

Product 04 now screens cached products for rain near its automatically catalogued gauge locations before requesting references. Downloads are scoped by regional network/hour, retain deterministic product-dry controls and reuse all existing data. The comparison remains per-hour and at the containing product pixel; see [product-first requests](docs/PRECIPITATION.md#product-first-regional-requests--operative-default).
