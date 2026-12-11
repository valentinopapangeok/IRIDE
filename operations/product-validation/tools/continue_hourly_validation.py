#!/usr/bin/env python3
"""Resume November reference acquisition and validation for products 03/04/06.

Run the bounded operational `main.py --run` first to inventory and cache the
production deliveries. This worker never downloads production again. Solar
retrieval waits synchronously for CDS jobs; precipitation polls saved extraction
IDs; cloud scans are downloaded under per-run and per-UTC-day budgets. Verified
local data are reused on every cycle.
"""
import argparse
import json
from pathlib import Path
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PRODUCTS = ('S5-02-03', 'S5-02-04', 'S5-02-06')
NOVEMBER_START = '2026-11-01'
DECEMBER_START = '2026-12-01'


def cached_delivery(item, workdir):
    folder = workdir / 'cache/s5' / item['product'] / item['delivery_id'] / item['revision']
    path = folder / 'download_receipt.json'
    if not path.is_file():
        return None
    receipt = json.loads(path.read_text(encoding='utf-8'))
    if receipt.get('status') != 'DOWNLOADED' or receipt.get('revision') != item['revision']:
        return None
    primary = next((asset for asset in receipt.get('assets', [])
                    if asset.get('key') == item['primary_key'] and asset.get('status') == 'DOWNLOADED'), None)
    if not primary or not Path(primary['local_path']).is_file():
        return None
    from s5validation.models import Delivery
    return Delivery(item['product'], item['delivery_id'], item['revision'],
                    primary['local_path'], item['acquired_at'])


def cloud_ready(hours, index, minimum_scans):
    from s5validation.references.msg_cloud import verified
    for hour in hours:
        records = index.get('hours', {}).get(hour, {}).get('scans', [])
        if sum(1 for record in records if verified(record)) < minimum_scans:
            return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'config/validation.json')
    parser.add_argument('--base-dir', type=Path, default=ROOT)
    parser.add_argument('--workdir', type=Path, default=ROOT / 'validation')
    parser.add_argument('--inventory-file', type=Path)
    parser.add_argument('--downloader-credentials-file', type=Path)
    parser.add_argument('--poll-seconds', type=int, default=60)
    parser.add_argument('--max-cycles', type=int, help='Stop after this many cycles; checkpoint remains resumable')
    parser.add_argument('--once', action='store_true', help='Perform one bounded acquisition and validation cycle')
    args = parser.parse_args(argv)
    if args.poll_seconds < 15:
        parser.error('poll-seconds must be at least 15')
    if args.max_cycles is not None and args.max_cycles < 1:
        parser.error('max-cycles must be positive')

    base = args.base_dir.expanduser().resolve()
    workdir = args.workdir.expanduser().resolve()
    config = json.loads(args.config.expanduser().read_text(encoding='utf-8'))
    if args.downloader_credentials_file:
        config.setdefault('references', {})['credentials_file'] = str(args.downloader_credentials_file.expanduser())
    config['delivery']['manifest'] = str(workdir / 'deliveries.json')
    # This worker preserves remote extracts. Quota recycling is independent of
    # local cache persistence and is not needed to resume the November campaign.
    config['precipitation']['archive_verified_remote_extracts'] = False
    config['precipitation']['delete_verified_remote_extracts'] = False

    from s5validation.bootstrap import initialize
    from s5validation.downloads import save_json
    from s5validation.models import Outcome
    from s5validation.pipeline import parse_time, run
    from s5validation.references.regional_gauges import refresh_regional_gauges, exclusive_lock
    from s5validation.registry import Registry
    from s5validation.report import generate
    from s5validation.references.era5_direct import refresh_era5_direct
    from s5validation.references.msg_cloud import refresh_msg_cloud
    from s5validation.credentials import downloader_credentials

    initialize(config, base, workdir)
    inventory = args.inventory_file or workdir / 'inventory/campaign_products.json'
    source = json.loads(inventory.read_text(encoding='utf-8'))
    items = [item for item in source['items'] if item['product'] in PRODUCTS
             and parse_time(config['campaign']['start']) <= parse_time(item['acquired_at']) < parse_time(config['campaign']['end'])
             and NOVEMBER_START <= item['acquired_at'][:10] < DECEMBER_START]
    if not items:
        raise ValueError('No November 2026 deliveries for products 03/04/06 in the campaign inventory')
    deliveries = [cached_delivery(item, workdir) for item in items]
    unavailable = sum(delivery is None for delivery in deliveries)
    queue = [delivery for delivery in deliveries if delivery is not None]
    if unavailable:
        raise ValueError(f'{unavailable} production deliveries lack verified local caches; rerun the bounded operational inventory')
    if not queue:
        raise ValueError('No local production delivery caches are available; run bounded main.py --run first')

    credentials = downloader_credentials(config, base)
    required = {'S5-02-03': ('CDS_KEY',),
                'S5-02-04': ('METEOHUB_BASE_URL', 'METEOHUB_USER', 'METEOHUB_PASSWORD'),
                'S5-02-06': ('EUMETSAT_CONSUMER_KEY', 'EUMETSAT_CONSUMER_SECRET')}
    missing = sorted({key for product in PRODUCTS for key in required[product] if not credentials.get(key)})
    if missing:
        progress = {'updated_at': datetime.now(timezone.utc).isoformat(), 'state': 'NEEDS_CREDENTIALS',
                    'month': '2026-11', 'products': list(PRODUCTS), 'missing_credential_names': missing,
                    'deliveries': len(items)}
        save_json(workdir / 'inventory/hourly_validation_continuation.json', progress)
        print(json.dumps(progress, sort_keys=True), flush=True)
        return 1

    identities = {(delivery.product, delivery.delivery_id, delivery.revision) for delivery in queue}
    hours = sorted({delivery.acquired_at[:13] + ':00:00+00:00' for delivery in queue if delivery.product == 'S5-02-06'})
    lock = workdir / 'inventory/hourly_validation_continuation.lock'
    with exclusive_lock(lock):
        registry = Registry(workdir / 'validation.db')
        completed_cycles = 0
        try:
            while True:
                cycle = {'updated_at': datetime.now(timezone.utc).isoformat(), 'state': 'RUNNING',
                         'cycle': completed_cycles + 1, 'products': list(PRODUCTS),
                         'month': '2026-11', 'deliveries': len(items), 'uncached_production': unavailable}
                refreshes = {}
                for product, refresher in (
                    ('S5-02-03', refresh_era5_direct),
                    ('S5-02-04', refresh_regional_gauges),
                    ('S5-02-06', refresh_msg_cloud),
                ):
                    subset = [delivery for delivery in queue if delivery.product == product]
                    if not subset:
                        refreshes[product] = {'status': 'NO_CACHED_DELIVERIES'}
                        continue
                    try:
                        refreshes[product] = refresher(config, base, workdir, subset) or {}
                        refreshes[product]['status'] = 'OK'
                    except BlockingIOError:
                        refreshes[product] = {'status': 'LOCKED', 'retry': True}
                    except Exception as exc:
                        refreshes[product] = {'status': 'RETRYING', 'error_type': type(exc).__name__}

                from s5validation.adapters import register
                register(config, base)
                cycle['validation'] = run(registry, config, base, workdir,
                                          products=list(PRODUCTS), identities=identities)
                report = generate(registry, config, workdir)
                state_path = workdir / 'inventory/hourly_validation_continuation.json'
                solar = refreshes.get('S5-02-03', {})
                precipitation = refreshes.get('S5-02-04', {})
                cloud = refreshes.get('S5-02-06', {})
                solar_done = solar.get('status') == 'OK' and not solar.get('pending_days')
                precipitation_done = precipitation.get('status') == 'OK' and precipitation.get('selection_complete', False)
                cloud_index_path = workdir / 'cache/reference/msg_cloud/index.json'
                cloud_index = json.loads(cloud_index_path.read_text(encoding='utf-8')) if cloud_index_path.exists() else {'hours': {}}
                cloud_done = cloud.get('status') == 'OK' and cloud_ready(hours, cloud_index, int(config['cloud']['minimum_scans']))
                cycle['complete'] = {'S5-02-03': solar_done, 'S5-02-04': precipitation_done,
                                     'S5-02-06': cloud_done}
                compact_refreshes = {}
                for product, result in refreshes.items():
                    result = dict(result)
                    if product == 'S5-02-06':
                        result['pending_scan_count'] = len(result.pop('pending_scans', []))
                        result['deferred_scan_count'] = len(result.pop('deferred_scans', []))
                        result['missing_scan_count'] = len(result.pop('missing_scans', []))
                    compact_refreshes[product] = result
                cycle['reference_refresh'] = compact_refreshes
                cycle['report'] = str(report)
                cycle['state'] = 'COMPLETE' if unavailable == 0 and all(cycle['complete'].values()) else 'WAITING'
                rows = registry.rows()
                cycle['delivery_states'] = {product: {} for product in PRODUCTS}
                for row in rows:
                    if row['product'] in PRODUCTS and NOVEMBER_START <= row['acquired_at'][:10] < DECEMBER_START:
                        states = cycle['delivery_states'][row['product']]
                        states[row['status']] = states.get(row['status'], 0) + 1
                save_json(state_path, cycle)
                print(json.dumps(cycle, sort_keys=True), flush=True)
                completed_cycles += 1
                if cycle['state'] == 'COMPLETE' or args.once or (args.max_cycles and completed_cycles >= args.max_cycles):
                    return 0 if cycle['state'] == 'COMPLETE' else 1
                time.sleep(args.poll_seconds)
        finally:
            registry.close()


if __name__ == '__main__':
    raise SystemExit(main())
