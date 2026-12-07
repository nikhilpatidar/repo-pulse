import unittest
from datetime import datetime, timezone, timedelta
from repo_pulse.analysis import *
from repo_pulse.models import *
class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.data = RepositoryData((Commit('1','A','a@x',datetime(2024,1,1,tzinfo=timezone.utc),(FileChange('x.py',3,1),)), Commit('2','A','a@x',datetime(2024,1,2,tzinfo=timezone.utc),(FileChange('x.py',1,2),)), Commit('3','B','b@x',datetime(2024,1,10,tzinfo=timezone.utc),(FileChange('y.py',5,0),))), (Branch('main',datetime(2024,1,10,tzinfo=timezone.utc)), Branch('old',datetime(2023,1,1,tzinfo=timezone.utc))), (('big.bin',2_000_000),), (('x.py','TODO FIXME'),('y.py','HACK HACK')))
    def test_activity(self): self.assertEqual(activity(self.data).commit_count,3); self.assertEqual(activity(self.data).active_days,3)
    def test_contributors(self): self.assertEqual(contributors(self.data).bus_factor,1)
    def test_hotspots(self): self.assertEqual(hotspots(self.data,top=1)[0].path,'x.py')
    def test_stale(self): self.assertEqual(stale_branches(self.data,90,datetime(2024,4,1,tzinfo=timezone.utc))[0].name,'old')
    def test_todos(self): self.assertEqual(todos(self.data)[0].total,2)
    def test_large(self): self.assertEqual(large_files(self.data)[0].path,'big.bin')
    def test_analyze(self): self.assertEqual(analyze(self.data).activity.commit_count,3)
if __name__ == '__main__': unittest.main()
