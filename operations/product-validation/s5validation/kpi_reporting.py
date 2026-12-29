"""Distinct-date operational KPI counts; reference samples stay separate.

Daily scores use all eligible pairs. Hourly dates qualify with one passing hour;
percentages/errors are never pooled between hours. Geographic coverage is sampled
reference support, not full pixel coverage. Monthly gases retain their AOI gate.
"""
import calendar,csv,html,json,math,re
from collections import defaultdict
from pathlib import Path
from .downloads import digest,save_json
from .metrics import evaluate_target
from .hourly_reporting import hourly_results,write_csv
AREAS=('Whole AOI','North','Center','South')
HOURLY=('S5-02-03','S5-02-04','S5-02-06')


def decoded(row,key):
    value=row.get(key,{})
    return json.loads(value) if isinstance(value,str) else value


def current_rows(rows):
    current={}
    for i,raw in enumerate(rows):
        row=dict(raw);key=(row['product'],row['acquired_at']);match=re.search(r'_V(\d+)$',row['delivery_id'])
        rank=(int(match[1]) if match else 0,row.get('updated_at',''),i)
        if key not in current or rank>current[key][0]:current[key]=(rank,row)
    return [r for _,r in current.values()]


def pair_areas(row):
    """Recompute regional scores from retained all-eligible pair evidence."""
    import numpy as np
    p=row['product'];prov=decoded(row,'provenance');names=('pooled_pairs.npz','paired_data.npz','paired_station_days.csv')
    paths=[Path(a) for a in prov.get('artifacts',[]) if Path(a).name in names]
    if len(paths)!=1:return {}
    path=paths[0]
    if not path.exists():return {}
    expected=prov.get('artifact_sha256',{}).get(str(path))
    if expected and digest(path)!=expected:raise ValueError('KPI pair evidence checksum mismatch')
    if path.suffix=='.npz':
        with np.load(path,allow_pickle=False) as z:pred=np.asarray(z['predicted'],float);ref=np.asarray(z['reference'],float);lat=np.asarray(z['latitude'],float)
    else:
        with path.open(newline='') as f:data=list(csv.DictReader(f))
        pred=np.array([float(d['predicted']) for d in data]);ref=np.array([float(d['reference']) for d in data]);lat=np.array([float(d['latitude']) for d in data])
    valid=np.isfinite(pred)&np.isfinite(ref)&np.isfinite(lat);out={}
    for a,mask in [('Whole AOI',valid),('North',valid&(lat>=44)),('Center',valid&(lat>=41.5)&(lat<44)),('South',valid&(lat<41.5))]:
        pp,rr=pred[mask],ref[mask]
        if not len(pp):continue
        if p=='S5-02-05':
            tp=int(((pp==1)&(rr==1)).sum());fp=int(((pp==1)&(rr==0)).sum());fn=int(((pp==0)&(rr==1)).sum());den=2*tp+fp+fn
            out[a]={'n':len(pp),'f1':2*tp/den if den else None}
        else:
            mean=abs(float(np.mean(rr)));out[a]={'n':len(pp),'relative_rmse_pct':float(100*np.sqrt(np.mean((pp-rr)**2))/mean) if mean else None}
    return out


def daily_scores(rows,config,workdir=None):
    from .pipeline import parse_time
    rows=current_rows([r for r in rows if parse_time(config['campaign']['start'])<=parse_time(dict(r)['acquired_at'])<parse_time(config['campaign']['end'])]);out=[];groups=defaultdict(list)
    for h in hourly_results(rows,config,workdir):groups[h['product'],h['hour_start_utc'][:10],h['area']].append(h)
    adjusted_path=Path(workdir)/'report/precipitation_uncertainty.json' if workdir else None
    adjusted=json.loads(adjusted_path.read_text()) if adjusted_path and adjusted_path.is_file() else None
    for (p,day,area),hours in groups.items():
        if p=='S5-02-04' and adjusted and adjusted['status']=='EVALUATED':
            continue
        eligible=[h for h in hours if h['passes'] is not None];passing=[h for h in eligible if h['passes']]
        out.append({'product':p,'date':day,'area':area,'passes':bool(passing) if eligible else None,'evaluated_hours':len(eligible),'passing_hours':len(passing),
                    'undefined_hours':sum(h['evaluation_status']=='UNDEFINED' for h in hours),'partial_hours':sum(h['evaluation_status']=='PARTIAL_REFERENCE_COVERAGE' for h in hours),
                    'evaluation_status':'PASS' if passing else 'FAIL' if eligible else 'UNEVALUATED','processing_status':','.join(sorted({h['processing_status'] for h in hours}))})
    if adjusted and adjusted['status']=='EVALUATED':
        for item in adjusted['dates']:
            out.append({'product':'S5-02-04','date':item['date'],'area':item['area'],'passes':item['passes'],
                        'evaluated_hours':item['evaluated_hours'],'passing_hours':item['passing_hours'],
                        'undefined_hours':0,'partial_hours':0,
                        'evaluation_status':'PASS' if item['passes'] else 'FAIL' if item['passes'] is False else 'UNEVALUATED',
                        'processing_status':'OFFICIAL_KPI'})
    for row in rows:
        p=row['product']
        if p in HOURLY:continue
        m=decoded(row,'metrics');cfg=config['products'][p];target=cfg['thematic_target'];monthly=cfg['sample_unit']=='month'
        ready=row['status'] in ('DIAGNOSTIC','PROCESSED','COMPLETE');areas={}
        if ready:
            areas={'Whole AOI':m,**m.get('subareas',{})} if monthly else pair_areas(row)
            if not areas and m:areas={'Whole AOI':m,**m.get('subareas',{})}
        for area in AREAS:
            mm=areas.get(area,{});value=mm.get(target['metric']);status='NO_AREA_SUPPORT';passed=None
            if not ready:status=row['status']
            elif monthly and not m.get('coverage_meets_requirement',False):status='PARTIAL_REFERENCE_COVERAGE'
            elif mm.get('n',0):
                minimum=cfg.get('minimum_pairs_per_subaoi_date',0) if area!='Whole AOI' else 0
                if mm.get('n',0)<minimum:status='INSUFFICIENT_PAIRS'
                elif value is None:status='UNDEFINED'
                else:status=evaluate_target(value,target['operator'],target['value']);passed=status=='PASS'
            out.append({'product':p,'date':row['acquired_at'][:7] if monthly else row['acquired_at'][:10],'area':area,'passes':passed,'revision':row['revision'],'evaluated_hours':0,'passing_hours':0,
                        'undefined_hours':0,'partial_hours':0,'evaluation_status':status,'processing_status':row['status']})
    return sorted(out,key=lambda r:(r['product'],r['date'],r['area']))


def monthly_summary(data,config):
    output=[];policy=config.get('operational_kpi_policy',{})
    months=sorted({d['date'][:7] for d in data}) or [config['campaign']['start'][:7]]
    for product,cfg in config['products'].items():
        monthly=cfg['sample_unit']=='month';target=policy.get('monthly_product_monthly_target',1) if monthly else policy.get('daily_monthly_target',5)
        for month in months:
            ds=[r for r in data if r['product']==product and r['date'].startswith(month)]
            selected={a:[r for r in ds if r['area']==a] for a in AREAS}
            passing={a:sorted({r['date'] for r in rs if r['passes'] is True}) for a,rs in selected.items()}
            evaluated={a:sorted({r['date'] for r in rs if r['passes'] is not None}) for a,rs in selected.items()}
            distinct=passing['Whole AOI'] if monthly else sorted(set().union(*(set(passing[a]) for a in AREAS[1:])))
            if monthly:
                spread=None
                covered_dates=set(distinct)
                year,month=map(int,month.split('-'))
                required_dates=1
                # Monthly references have their own explicit coverage gate in
                # the adapter. Their KPI is one supported month; do not require
                # daily-product North/Center/South coverage as a second gate.
                subarea_coverage_met=None
                shared_date_target_met=None
            else:
                covered_dates=set(distinct)
                year,month=map(int,month.split('-'))
                required_dates=max(1,math.ceil(calendar.monthrange(year,month)[1] * policy.get('minimum_subarea_date_fraction',.1)))
                subarea_coverage_met=all(passing[a] for a in AREAS[1:])
                shared_date_target_met=len(covered_dates)>=required_dates and subarea_coverage_met
            count_met=len(distinct)>=target
            output.append({'product':product,'month':f'{year:04d}-{month:02d}' if isinstance(month,int) else month,'unit':'month' if monthly else 'distinct_date','target':target,'qualifying_dates':distinct,'qualifying_count':len(distinct),
                           'count_target_met':count_met,'geographic_target_met':shared_date_target_met,'covered_dates':sorted(covered_dates),'subarea_coverage_met':subarea_coverage_met,'required_covered_dates':required_dates,'monthly_target_met':count_met if monthly else count_met and shared_date_target_met,
                           'areas':{a:{'passing':len(passing[a]),'evaluated':len(evaluated[a]),'dates':passing[a],
                                       'undefined_dates':sum(r['evaluation_status']=='UNDEFINED' or (r['passes'] is None and r['undefined_hours']>0) for r in rs),
                                       'partial_dates':sum(r['partial_hours']>0 or r['evaluation_status']=='PARTIAL_REFERENCE_COVERAGE' for r in rs),
                                       'unevaluated_dates':sum(r['passes'] is None for r in rs)} for a,rs in selected.items()},
                           'processing_statuses':sorted({r['processing_status'] for r in ds}), 'overall_contractual_acceptance':False})
    return output


def passing_rankings(rows,config,workdir=None):
    """Rank passing date/sub-AOI results independently by KPI and pair support.

    Hourly products contribute their best passing hour per date and sub-AOI.
    Rankings are partitioned by product and month; no weighted composite is
    formed between metric quality and sample count.
    """
    from .pipeline import parse_time
    from .hourly_reporting import hourly_results

    start=parse_time(config['campaign']['start']);end=parse_time(config['campaign']['end'])
    selected=current_rows([r for r in rows if start<=parse_time(dict(r)['acquired_at'])<end])
    records=[]
    for score in hourly_results(selected,config,workdir):
        product=score['product'];area=score['area']
        if area not in AREAS[1:] or score.get('passes') is not True:continue
        date=score['hour_start_utc'][:10];target=config['products'][product]['thematic_target']
        value=score.get('metric_value');metric=score.get('metric');pairs=score.get('reference_pairs',0)
        operator=target['operator'];threshold=target['value']
        if product=='S5-02-04':
            denominator=score.get('evaluable_rainy_pixels') or 0
            if not denominator:continue
            value=100.0*score.get('adjusted_lower_passing_pixels',0)/denominator
            metric='adjusted_lower_passing_fraction_pct';pairs=denominator;operator='>=';threshold=50
        if not isinstance(value,(int,float)) or not math.isfinite(value):continue
        records.append({'product':product,'month':date[:7],'date':date,'area':area,'hour_utc':score['hour_start_utc'],
                        'metric':metric,'value':value,'operator':operator,'threshold':threshold,
                        'pairs':pairs,'support_unit':'evaluable_rainy_pixels' if product=='S5-02-04' else 'paired_samples'})

    for row in selected:
        product=row['product']
        if product in HOURLY:continue
        cfg=config['products'][product];target=cfg['thematic_target'];monthly=cfg['sample_unit']=='month'
        metrics=decoded(row,'metrics');ready=row['status'] in ('DIAGNOSTIC','PROCESSED','COMPLETE')
        area_metrics=({'Whole AOI':metrics,**metrics.get('subareas',{})} if monthly else pair_areas(row)) if ready else {}
        if not area_metrics and ready and metrics:area_metrics={'Whole AOI':metrics,**metrics.get('subareas',{})}
        candidate_areas=('Whole AOI',) if monthly else AREAS[1:]
        for area in candidate_areas:
            result=area_metrics.get(area,{})
            value=result.get(target['metric']);pairs=result.get('n',0)
            minimum=cfg.get('minimum_pairs_per_subaoi_date',0) if area!='Whole AOI' else 0
            if pairs<minimum:continue
            if not pairs or not isinstance(value,(int,float)) or not math.isfinite(value):continue
            if evaluate_target(value,target['operator'],target['value'])!='PASS':continue
            date=row['acquired_at'][:7] if monthly else row['acquired_at'][:10]
            records.append({'product':product,'month':date[:7],'date':date,'area':area,'hour_utc':'',
                            'metric':target['metric'],'value':value,'operator':target['operator'],
                            'threshold':target['value'],'pairs':pairs,
                            'support_unit':'station_day_pairs' if product=='S5-02-09' else 'paired_samples'})

    # One row per passing date and sub-AOI. KPI value leads selection of the
    # representative hour; pair count and UTC hour break exact metric ties.
    best={}
    for item in records:
        key=(item['product'],item['date'],item['area']);current=best.get(key)
        better=(current is None or
                (item['value']<current['value'] if item['operator']=='<=' else item['value']>current['value']) or
                (item['value']==current['value'] and item['pairs']>current['pairs']) or
                (item['value']==current['value'] and item['pairs']==current['pairs'] and item['hour_utc']<current['hour_utc']))
        if better:best[key]=item
    grouped=defaultdict(list)
    for item in best.values():grouped[item['product'],item['month']].append(item)
    ranked=[]
    for (product,month),items in sorted(grouped.items()):
        operator=items[0]['operator']
        metric_order=sorted(items,key=lambda r:((r['value'] if operator=='<=' else -r['value']),-r['pairs'],r['date'],r['area'],r['hour_utc']))
        support_order=sorted(items,key=lambda r:(-r['pairs'],(r['value'] if operator=='<=' else -r['value']),r['date'],r['area'],r['hour_utc']))
        metric_rank={};support_rank={}
        for index,item in enumerate(metric_order):
            metric_rank[id(item)]=(metric_rank[id(metric_order[index-1])] if index and item['value']==metric_order[index-1]['value'] else index+1)
        for index,item in enumerate(support_order):
            support_rank[id(item)]=(support_rank[id(support_order[index-1])] if index and item['pairs']==support_order[index-1]['pairs'] else index+1)
        for item in items:ranked.append({**item,'metric_rank':metric_rank[id(item)],'pair_support_rank':support_rank[id(item)]})
    return sorted(ranked,key=lambda r:(r['product'],r['month'],r['metric_rank'],r['pair_support_rank'],r['date'],r['area']))


def comparison_html(rows,config,workdir):
    rain=None
    if not rows or any(r['product']=='S5-02-04' for r in rows):
        from .precipitation_uncertainty import evaluate
        rain=evaluate(config,workdir)
    data=daily_scores(rows,config,workdir);summary=monthly_summary(data,config);folder=Path(workdir)/'report'
    save_json(folder/'kpi_dates.json',data);write_csv(folder/'kpi_dates.csv',data);save_json(folder/'kpi_monthly_summary.json',summary)
    write_csv(folder/'kpi_rankings.csv',passing_rankings(rows,config,workdir))
    lines=[]
    for s in summary:
        ratios=[f"{s['areas'][a]['passing']}/{s['areas'][a]['evaluated']}" for a in AREAS]
        state='Target met' if s['monthly_target_met'] else 'Pending / shortfall'
        lines.append('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in [s['product'],s['month'],f"{s['qualifying_count']}/{s['target']}",*ratios,state])+'</tr>')
    rain_note=('<p>Product 04 official date KPI: gauge-only uncertainty lower bound, 50 evaluable rainy pixels, mean rain ≥1 mm, ≥50% passing pixels and ≥50% 25 km tile spread in one UTC hour. Raw rRMSE is reported separately. A KPI pass means the calculated lower bound is within 20%; it does not assert that measured product RMSE is within 20%. <a href="precipitation_uncertainty.json">Full product 04 evidence and decisions</a>.</p>' if rain else '')
    return '<section><h2>Monthly operational KPI dates</h2><p>Five distinct dates per daily product, including hourly products; at least one qualifying date per North/Center/South. One passing hour qualifies a date. Monthly products: one reference-supported month, retaining the coverage gate. Counts use thematic thresholds, not legacy reference-sample units or overall contractual acceptance. Whole-AOI scores describe sampled support, not every pixel.</p>'+rain_note+'<p>Additional per-date sub-AOI support gates: 10 matched pixel pairs for S5-02-01 LST and S5-02-10 LST Downscaled; 3 station-day pairs for S5-02-09 AOD. Product 04 retains its existing 50 evaluable rainy-pixel gate.</p><p><a href="kpi_dates.csv">Date detail</a> · <a href="kpi_monthly_summary.json">Monthly counts and exclusions</a> · <a href="kpi_rankings.csv">Passing-result metric and support rankings</a></p><p>Metric and pair-support ranks are independent within each product and month. Hourly products use their best passing hour per date and sub-AOI; no weighted score combines KPI value with support count.</p><table><tr><th>Product</th><th>Month</th><th>Distinct dates / target</th><th>Whole AOI</th><th>North</th><th>Center</th><th>South</th><th>Count + geographic target</th></tr>'+''.join(lines)+'</table></section>'
