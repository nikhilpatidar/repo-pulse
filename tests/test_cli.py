import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
class CliTests(unittest.TestCase):
    def invoke(self,*args): return subprocess.run([sys.executable,'-m','repo_pulse',*args],text=True,capture_output=True,env={**os.environ, 'PYTHONPATH': 'src'})
    def test_formats_and_error(self):
        for fmt in ('text','json','markdown'):
            r=self.invoke('summary','--format',fmt); self.assertEqual(r.returncode,0)
        r=self.invoke('summary','--repo','/no/such/repo'); self.assertEqual(r.returncode,2); self.assertTrue(r.stderr)
    def test_bad_date(self): self.assertEqual(self.invoke('summary','--since','bad').returncode,2)
if __name__ == '__main__': unittest.main()
