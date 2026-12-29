import json,tempfile,unittest
from pathlib import Path
from s5validation.kpi_reporting import daily_scores,monthly_summary,passing_rankings
ROOT=Path(__file__).resolve().parents[1]
class KPITests(unittest.TestCase):
 def setUp(self):self.cfg=json.loads((ROOT/'config/validation.json').read_text())
 def row(self,day,hour,areas):
  return {'product':'S5-02-06','delivery_id':f'C_{day}{hour}_V1','revision':'a','acquired_at':f'2026-10-{day:02d}T{hour:02d}:00:00Z','status':'DIAGNOSTIC','metrics':{'f1':.1,'n':10,'subareas':{a:{'f1':v,'n':10} for a,v in areas.items()}},'provenance':{}}
 def test_many_areas_and_hours_on_same_date_count_one_kpi(self):
  rows=[self.row(1,8,{'North':1,'Center':1,'South':1}),self.row(1,9,{'North':1,'Center':1,'South':1})]
  summary=next(s for s in monthly_summary(daily_scores(rows,self.cfg),self.cfg) if s['product']=='S5-02-06')
  self.assertEqual(summary['qualifying_count'],1);self.assertFalse(summary['geographic_target_met']);self.assertFalse(summary['count_target_met'])
 def test_five_dates_in_only_one_area_do_not_meet_geographic_target(self):
  rows=[self.row(d,8,{'North':1}) for d in range(1,6)]
  s=next(s for s in monthly_summary(daily_scores(rows,self.cfg),self.cfg) if s['product']=='S5-02-06')
  self.assertTrue(s['count_target_met']);self.assertFalse(s['monthly_target_met'])
  rows.extend([self.row(1,9,{'Center':1}),self.row(2,9,{'South':1})])
  s=next(s for s in monthly_summary(daily_scores(rows,self.cfg),self.cfg) if s['product']=='S5-02-06')
  self.assertEqual(s['qualifying_count'],5);self.assertTrue(s['monthly_target_met'])
 def test_partial_and_undefined_hours_do_not_qualify(self):
  r=self.row(1,8,{'North':None});r['metrics'].update(partial_reference_coverage=True)
  scores=daily_scores([r],self.cfg);whole=next(s for s in scores if s['area']=='Whole AOI')
  self.assertIsNone(whole['passes']);self.assertEqual(whole['partial_hours'],1)
  s=next(s for s in monthly_summary(scores,self.cfg) if s['product']=='S5-02-06');self.assertEqual(s['qualifying_count'],0)
 def test_monthly_coverage_gate_is_required(self):
  r=self.row(1,8,{});r['product']='S5-02-07';r['metrics']={'n':20,'relative_rmse_pct':0,'coverage_meets_requirement':False}
  s=next(s for s in monthly_summary(daily_scores([r],self.cfg),self.cfg) if s['product']=='S5-02-07')
  self.assertEqual(s['target'],1);self.assertFalse(s['monthly_target_met'])
  r['metrics']['coverage_meets_requirement']=True
  s=next(s for s in monthly_summary(daily_scores([r],self.cfg),self.cfg) if s['product']=='S5-02-07')
  self.assertTrue(s['monthly_target_met']);self.assertIsNone(s['geographic_target_met'])
 def test_aod_regional_score_includes_failing_stations(self):
  import csv
  from s5validation.kpi_reporting import pair_areas
  from s5validation.downloads import digest
  with tempfile.TemporaryDirectory() as t:
   path=Path(t)/'paired_station_days.csv'
   with path.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['latitude','predicted','reference','passes']);w.writeheader();w.writerows([{'latitude':45,'predicted':100,'reference':100,'passes':True},{'latitude':45,'predicted':100,'reference':200,'passes':False}])
   r={'product':'S5-02-09','provenance':{'artifacts':[str(path)],'artifact_sha256':{str(path):digest(path)}}}
   m=pair_areas(r)['North'];self.assertEqual(m['n'],2);self.assertGreater(m['relative_rmse_pct'],30)
   path.write_text('corrupt')
   with self.assertRaisesRegex(ValueError,'checksum'):pair_areas(r)

 def test_passing_rankings_keep_metric_and_support_ranks_separate(self):
  self.cfg['campaign']['start']='2026-12-01T00:00:00Z';self.cfg['campaign']['end']='2027-01-01T00:00:00Z'
  def hourly(day,hour,area,f1,n):
   return {'product':'S5-02-06','delivery_id':f'C_202612{day:02d}{hour:02d}_V1','revision':'a',
           'acquired_at':f'2026-12-{day:02d}T{hour:02d}:00:00Z','status':'PROCESSED',
           'metrics':{'f1':f1,'n':n,'subareas':{area:{'f1':f1,'n':n}}},'provenance':{}}
  rows=[hourly(1,10,'North',.91,100),hourly(1,11,'North',.95,30),
        hourly(2,10,'North',.90,200),hourly(2,11,'Center',.85,300)]
  ranked=passing_rankings(rows,self.cfg)
  selected={(r['date'],r['area']):r for r in ranked}
  self.assertEqual(len(selected),3)
  self.assertEqual(selected['2026-12-01','North']['hour_utc'],'2026-12-01T11:00:00+00:00')
  self.assertEqual(selected['2026-12-01','North']['metric_rank'],1)
  self.assertEqual(selected['2026-12-01','North']['pair_support_rank'],3)
  self.assertEqual(selected['2026-12-02','Center']['pair_support_rank'],1)

 def test_precipitation_ranks_official_fraction_highest_first(self):
  import tempfile
  self.cfg['campaign']['start']='2026-12-01T00:00:00Z';self.cfg['campaign']['end']='2027-01-01T00:00:00Z'
  with tempfile.TemporaryDirectory() as temp:
   workdir=Path(temp);(workdir/'report').mkdir()
   hours=[]
   for day,hour,passed,total in ((1,6,40,50),(1,7,90,100),(2,6,68,80)):
    stamp=f'2026-12-{day:02d}T{hour:02d}:00:00+00:00'
    hours.append({'hour':stamp,'area':'North','qualifies':True,
                  'adjusted_lower_passing_pixels':passed,'evaluable_rainy_pixels':total,'tile_spread_fraction':1.0})
   (workdir/'report/precipitation_uncertainty.json').write_text(json.dumps({'hours':hours}))
   rows=[]
   for day,hour in ((1,6),(1,7),(2,6)):
    rows.append({'product':'S5-02-04','delivery_id':f'P_202612{day:02d}{hour:02d}_V1','revision':'a',
                 'acquired_at':f'2026-12-{day:02d}T{hour:02d}:00:00Z','status':'PROCESSED',
                 'metrics':{'relative_rmse_pct':10,'n':50,'subareas':{'North':{'relative_rmse_pct':10,'n':50}}},
                 'provenance':{}})
   ranked=passing_rankings(rows,self.cfg,workdir)
   selected={(r['date'],r['area']):r for r in ranked}
   self.assertEqual(selected['2026-12-01','North']['value'],90)
   self.assertEqual(selected['2026-12-01','North']['operator'],'>=')
   self.assertEqual(selected['2026-12-02','North']['metric_rank'],2)

 def test_lST_and_aod_subarea_minimum_support_gates(self):
  lst={'product':'S5-02-01','delivery_id':'LST_20261001_V1','revision':'a',
       'acquired_at':'2026-10-01T00:00:00Z','status':'PROCESSED','provenance':{},
       'metrics':{'relative_rmse_pct':10,'n':60,'subareas':{
        'North':{'relative_rmse_pct':5,'n':29},'Center':{'relative_rmse_pct':5,'n':30},
        'South':{'relative_rmse_pct':5,'n':31}}}}
  aod={'product':'S5-02-09','delivery_id':'AOD_20261001_V1','revision':'a',
       'acquired_at':'2026-10-01T00:00:00Z','status':'PROCESSED','provenance':{},
       'metrics':{'relative_rmse_pct':10,'n':6,'subareas':{
        'North':{'relative_rmse_pct':10,'n':2},'Center':{'relative_rmse_pct':10,'n':3},
        'South':{'relative_rmse_pct':10,'n':1}}}}
  scores=daily_scores([lst,aod],self.cfg)
  north_lst=next(r for r in scores if r['product']=='S5-02-01' and r['area']=='North')
  center_lst=next(r for r in scores if r['product']=='S5-02-01' and r['area']=='Center')
  north_aod=next(r for r in scores if r['product']=='S5-02-09' and r['area']=='North')
  center_aod=next(r for r in scores if r['product']=='S5-02-09' and r['area']=='Center')
  south_aod=next(r for r in scores if r['product']=='S5-02-09' and r['area']=='South')
  self.assertIsNone(north_lst['passes']);self.assertEqual(north_lst['evaluation_status'],'INSUFFICIENT_PAIRS')
  self.assertTrue(center_lst['passes'])
  self.assertIsNone(north_aod['passes']);self.assertEqual(north_aod['evaluation_status'],'INSUFFICIENT_PAIRS')
  self.assertTrue(center_aod['passes'])
  self.assertIsNone(south_aod['passes']);self.assertEqual(south_aod['evaluation_status'],'INSUFFICIENT_PAIRS')
