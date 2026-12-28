# Keeping and reusing reference data

Reference inputs are retained under `<workdir>/cache/reference/`. Normal runs do not delete this directory. Keep it together with its JSON indexes, per-scene receipts and original reference files. The default workdir is the repository's `validation/` directory; use the same workdir for subsequent launches.

- **Landsat and Sentinel-2:** completed assets with the expected size and SHA-256 are reused. New scenes, changed source revisions, missing files or files failing verification require downloads. Catalogue searches and local checksum verification are not raster downloads. Each revision keeps its own directory.
- **CAMS solar:** verified station time series are reused; requests cover missing date ranges. Existing verified historical files are preserved.
- **AERONET:** public text responses are refreshed because recent observations can change and Level 2.0 can become available later. Responses are stored by content hash; unchanged content reuses the stored file. This refresh transfers small text responses, not the satellite raster cache.

For a large external-drive cache, keep the drive mounted. A local filesystem link from `validation/cache/reference` to an existing persistent reference directory lets the default PyCharm `main.py` run reuse that directory. Establish the link only when the default directory is empty; do not replace a populated directory or discard its receipts. Do not run two validation processes against the same cache/workdir concurrently.

The cache is private runtime data and is ignored by Git. Cloning the repository does not download historical caches automatically. Do not delete or clean the cache to rerun metrics: method signatures and evidence hashes distinguish recalculated results from existing inputs. If you relocate the cache to another machine, retain its files and receipts; some indexes contain absolute local paths and require a reviewed relocation rather than simply copying the index.

## Local campaign layout

Keep month or historical campaign workdirs together under one persistent local validation-data root. Each workdir retains its own `cache/`, `results/`, `inventory/`, `report/`, registry and delivery manifest. Use an explicit `--workdir` for a historical campaign; the default workdir remains the active campaign. Do not merge two workdirs' cache indexes or registries by copying files over one another.

For product 04, the approved official date KPI is the operative gauge-uncertainty lower-bound pixel and tile rule in [the method note](PRECIPITATION_UNCERTAINTY.md). Keep the hourly raw rRMSE and its support counts alongside it. The default configuration no longer names retired, absent `validation_app` evidence directories; an additional evidence workdir must be supplied explicitly for an intentional cross-workdir analysis.

When a workdir is moved, preserve a filesystem alias at its former absolute path until the saved indexes, receipts and reports are migrated with checksum verification. A directory link in the repository's ignored `validation/` tree can expose a historical workdir without duplicating tens of gigabytes of private reference data. Record the canonical paths, aliases and verification results in a local manifest inside that tree; keep workstation-specific paths out of Git.
