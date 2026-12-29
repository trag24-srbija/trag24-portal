"""Regression for a non-publishing workflow completion replacing a valid queued deployment."""
from pathlib import Path
import re
import unittest
from types import SimpleNamespace

WORKFLOW=Path(__file__).resolve().parent.parent/'.github/workflows/trag24-pages.yml'
def group(event,conclusion,ref,run):
    expression=re.search(r"^  group: trag24-pages-\$\{\{ (.+) \}\}$",WORKFLOW.read_text(),re.M).group(1)
    expression=expression.replace('&&',' and ').replace('||',' or ')
    github=SimpleNamespace(event_name=event,ref=ref,run_id=run,event=SimpleNamespace(workflow_run=SimpleNamespace(conclusion=conclusion)))
    return eval(expression,{'__builtins__':{}},{'github':github,'format':lambda template, value:template.format(value)})
class Queue(unittest.TestCase):
    def test_cancelled_cannot_displace_news(self):
        self.assertEqual(group('workflow_run','cancelled','refs/heads/main',52551229290),'nonpublish-52551229290')
        self.assertEqual(group('workflow_run','success','refs/heads/main',52550750021),'production')
    def test_other_failed_conclusions(self):
        for state in ('failure','timed_out','skipped','neutral','action_required'):
            self.assertEqual(group('workflow_run',state,'refs/heads/main',42),'nonpublish-42')
    def test_production_remains_serial(self):
        for event in ('push','workflow_dispatch'):
            self.assertEqual(group(event,None,'refs/heads/main',43),'production')
    def test_pr_isolated(self):
        self.assertEqual(group('pull_request',None,'refs/pull/94/merge',44),'refs/pull/94/merge')
if __name__=='__main__':unittest.main()
