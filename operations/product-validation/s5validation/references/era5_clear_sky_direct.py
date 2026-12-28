"""Bounded monthly CDS retrieval of ERA5 clear-sky direct radiation."""
import calendar
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from ..downloads import digest, save_json
from ..solar_core import utc_timestamp
from .era5_direct import DATASET, make_client, unpack_download

VARIABLE = 'clear_sky_direct_solar_radiation_at_surface'


def request_for(month, bounds):
    year, number = map(int, month.split('-'))
    west, south, east, north = bounds
    return {'product_type': ['reanalysis'], 'variable': [VARIABLE], 'year': [f'{year:04d}'],
            'month': [f'{number:02d}'],
            'day': [f'{day:02d}' for day in range(1, calendar.monthrange(year, number)[1]+1)],
            'time': [f'{hour:02d}:00' for hour in range(24)],
            'data_format': 'netcdf', 'download_format': 'unarchived',
            'area': [north, west, south, east]}


def daily_request_for(day, bounds):
    request = request_for(day[:7], bounds)
    request['day'] = [day[8:10]]
    return request


def verified(record, request):
    if not record or record.get('dataset') != DATASET or record.get('variable') != VARIABLE or record.get('request') != request:
        return False
    path = Path(record['file'])
    return path.is_file() and digest(path) == record['sha256']


def validate_download(path, day):
    from ..solar_era5 import read_cdir
    year, month, number = map(int, day.split('-'))
    for hour in range(24):
        read_cdir(path, datetime(year, month, number, hour, tzinfo=timezone.utc))


def refresh_era5_clear_sky_direct(config, base, workdir, deliveries, request_limit):
    from ..pipeline import parse_time
    policy = config['solar']; campaign = config['campaign']
    days = sorted({(utc_timestamp(d.acquired_at)+timedelta(hours=1)).date().isoformat() for d in deliveries
                   if parse_time(campaign['start']) <= parse_time(d.acquired_at) < parse_time(campaign['end'])
                   and utc_timestamp(d.acquired_at).hour not in policy['excluded_utc_hours']})
    index_path = workdir/'cache/reference/era5_clear_sky_direct/index.json'
    index = json.loads(index_path.read_text(encoding='utf-8')) if index_path.exists() else {'months': {}, 'days': {}}
    index.setdefault('months', {}); index.setdefault('days', {})
    def cached(day):
        month = day[:7]
        return (verified(index['months'].get(month), request_for(month, policy['bounds']))
                or verified(index['days'].get(day), daily_request_for(day, policy['bounds'])))
    downloaded = reused = requested = 0; errors = []; deferred = []; client = None
    for day in days:
        request = daily_request_for(day, policy['bounds'])
        if cached(day):
            reused += 1; continue
        if requested >= request_limit:
            deferred.append(day); continue
        requested += 1
        signature = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        folder = index_path.parent/day/signature; folder.mkdir(parents=True, exist_ok=True)
        raw = folder/'response.part'; temporary = folder/'cdir.part.nc'
        try:
            if client is None:
                client = make_client(config, base)
            print(f'ERA5 clear-sky {day}: requesting daily CDIR', flush=True)
            client.retrieve(DATASET, request, str(raw))
            unpack_download(raw, temporary); validate_download(temporary, day)
            checksum = digest(temporary); path = folder/(checksum+'.nc'); temporary.replace(path)
            record = {'file': str(path.resolve()), 'sha256': checksum, 'dataset': DATASET,
                      'variable': VARIABLE, 'request': request,
                      'retrieved_at': datetime.now(timezone.utc).isoformat()}
            save_json(folder/'receipt.json', record)
            index['days'][day] = record; save_json(index_path, index); downloaded += 1
        except Exception as exc:
            errors.append({'day': day, 'reason': type(exc).__name__,
                           'action': 'Check CDS access, dataset licence, publication latency and dependencies'})
        finally:
            raw.unlink(missing_ok=True); temporary.unlink(missing_ok=True)
    pending = [day for day in days if not cached(day)]
    save_json(workdir/'inventory/era5_clear_sky_direct_refresh.json', {'days': days, 'errors': errors,
              'downloaded': downloaded, 'reused': reused, 'requested': requested,
              'deferred_days': deferred, 'pending_days': pending})
    if errors:
        raise OSError(f'{len(errors)} ERA5 clear-sky requests failed; see inventory/era5_clear_sky_direct_refresh.json')
    return {'new_downloaded_references': downloaded, 'reused_references': reused,
            'requested': requested, 'pending_days': pending, 'deferred_days': deferred}
