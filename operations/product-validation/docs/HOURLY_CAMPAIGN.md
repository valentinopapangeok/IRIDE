# Resumable hourly reference campaigns

Products 03, 04 and 06 can be acquired and validated in bounded, restartable
cycles. First run the operational inventory for the selected date range. Then
run `tools/continue_hourly_validation.py`; it reuses locally cached production,
polls existing precipitation extraction IDs, downloads missing references within
provider budgets, reprocesses cached deliveries and updates the normal report.

```bash
python main.py --run --start-date 2026-11-01 --end-date 2026-11-30 \
  --products S5-02-03 S5-02-04 S5-02-06 --preserve-remote-extracts
python tools/continue_hourly_validation.py --poll-seconds 60
```

The first command retains remote MeteoHub extracts while it inventories
production and performs the first bounded reference cycle. The helper also
retains remote extracts. The helper is specific to November 2026 and reads
`inventory/campaign_products.json` and the existing download receipts. It never
downloads production again.

## Provider pacing and resume behavior

- **03 Solar:** CDS ERA5 requests run sequentially, at most two per acquisition
  cycle across daily clear-sky CDIR and daily FDIR. Verified monthly CDIR files
  are reused. The CDS client call waits
  for a queued request to finish and download. Checkpointed cache indexes prevent
  duplicate requests; missing months and days remain pending for the next cycle.
- **04 Precipitation:** the existing MeteoHub continuation checks free account
  quota and hourly request allowance, polls saved request IDs without duplicate
  submissions, and stops on quota or ambiguous-submission states.
- **06 Cloud:** one connection downloads at most 96 scans and 2 GiB per UTC day
  through this worker. These are local safety budgets; EUMETSAT documents Data
  Store limits of 30 requests/second, 5 TB/day and 10 concurrent connections.
  Verified scans are checksummed and reused. HTTP 429 responses honor
  `Retry-After`; other transient failures use bounded backoff.

The run checkpoint is `inventory/hourly_validation_continuation.json`; solar and
cloud acquisition receipts and quota usage are in their existing `inventory/`
and `cache/reference/` folders. The worker waits between incomplete cycles and
can be stopped and restarted without losing verified work. `--once` performs a
single bounded cycle; `--max-cycles N` leaves a resumable checkpoint after N
cycles. A cycle reports acquisition state independently from thematic KPI
results. A processed delivery means the comparison ran; target outcomes remain
in the hourly report.

CDS serializes/queues requests according to current system and dataset limits;
its published per-user limits can change with system load. See the [CDS request
limits guide](https://confluence.ecmwf.int/pages/viewpage.action?pageId=272324940)
and [EUMETSAT Data Store FAQ](https://user.eumetsat.int/resources/user-guides/frequently-asked-questions-for-data-store)
for current provider limits.
