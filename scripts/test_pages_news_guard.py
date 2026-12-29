"""Exercise actual embedded sports guard, including a superseded news deploy."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import textwrap
import unittest
from unittest.mock import patch
from urllib.request import Request

WORKFLOW = Path(__file__).resolve().parent.parent / '.github/workflows/trag24-pages.yml'
if not WORKFLOW.exists():
    WORKFLOW = Path(__file__).with_name('new.yml')
CODE = textwrap.dedent(WORKFLOW.read_text().split("python -u - <<'PY'\n",1)[1].split("\n          PY",1)[0])
OLD = '2026-12-29T14:34:12.249396+00:00'
NEW = '2026-12-29T14:42:30.429503+00:00'
N1 = [{'id':'old','category':'Hronika'}]
N2 = N1 + [{'id':'a5a58a637737e94ff402','category':'Hronika'}]
def news(stamp, rows):return json.dumps({'updated_at':stamp,'articles':rows}).encode()
def sports(rows):return json.dumps({'matches':rows}).encode()
RSS=b'<rss><channel><item><guid>same</guid></item></channel></rss>'
class Guard(unittest.TestCase):
    def run_guard(self, main_news, public_news, sports_changed=False, sports_error=False):
        calls=[]
        def open_url(req:Request, timeout=None):
            u=req.full_url; public='www.trag24.rs' in u
            path=u.split('?')[0].split('/')[-1]; calls.append((path,public))
            if path=='news.json':
                body=public_news if public else main_news
            elif sports_error:raise OSError('unavailable')
            elif path=='sportski-insajder.json':
                body=sports([{'id':'new' if sports_changed and not public else 'same'}])
            elif path=='sportski-prognoze.json':body=sports({'same':{}})
            else:body=RSS
            if isinstance(body,Exception):raise body
            return io.BytesIO(body)
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ,{'GH_TOKEN':'test','REPO':'test/example','GITHUB_OUTPUT':str(Path(td)/'out')}), patch('urllib.request.urlopen',open_url), contextlib.redirect_stdout(io.StringIO()):
            exec(compile(CODE,'sports_guard','exec'),{})
            return (Path(td)/'out').read_text(),calls
    def test_actual_gap_recovered_without_extra_sports_reads(self):
        out,calls=self.run_guard(news(NEW,N2),news(OLD,N1),sports_error=True)
        self.assertEqual(out,'changed=true\n')
        self.assertEqual(calls,[('news.json',False),('news.json',True)])
    def test_unchanged_news_and_sports_skips(self):
        self.assertEqual(self.run_guard(news(NEW,N1),news(NEW,N1))[0],'changed=false\n')
    def test_timestamp_only_change_skips(self):
        self.assertEqual(self.run_guard(news(NEW,N1),news(OLD,N1))[0],'changed=false\n')
    def test_sports_change_still_builds(self):
        self.assertEqual(self.run_guard(news(NEW,N1),news(NEW,N1),sports_changed=True)[0],'changed=true\n')
    def test_news_failure_preserves_sports_check(self):
        self.assertEqual(self.run_guard(news(NEW,N1),OSError('unavailable'),sports_changed=True)[0],'changed=true\n')
        self.assertEqual(self.run_guard(news(NEW,N1),OSError('unavailable'))[0],'changed=false\n')
    def test_both_failed_do_not_build(self):
        self.assertEqual(self.run_guard(news(NEW,N1),OSError('unavailable'),sports_error=True)[0],'changed=false\n')
    def test_no_false_trigger_for_public_ahead_or_bad_schema(self):
        for a,b in [(news(OLD,N1),news(NEW,N2)),(news(NEW,[]),news(OLD,N1)),(news('2026-12-29T14:42:30',N2),news(OLD,N1))]:
            self.assertEqual(self.run_guard(a,b)[0],'changed=false\n')
if __name__=='__main__':unittest.main()
