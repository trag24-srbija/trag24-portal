from copy import deepcopy
from datetime import datetime
import unittest
from unittest.mock import patch
from scripts import trag24_free_social as m

NOW = datetime.fromisoformat("2026-12-21T16:11:00+01:00")
SAMPLE = {"id":"1b214a05ddcd3e7932cb",
 "source_url":"https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/21-12-2026-сервисне-информације-15-22",
 "title":"Stanje na državnim putevima: servisni izveštaj u 15:22",
 "published_at":"2026-12-21T14:22+00:00"}
STORY = m.choose({"articles":[SAMPLE]},NOW)

class Ledger:
    state = None
    def read(self):
        return deepcopy(self.state)
    def save(self,state):
        self.state = deepcopy(state)

class MockBuffer:
    def __init__(self):
        self.called = []
    def upload(self,org,media):
        return 'asset'
    def post(self,service,*args):
        self.called.append(service)
        if service == 'instagram' and self.called.count(service) == 1:
            return {"status":"rejected"}
        if service == 'tiktok':
            raise TimeoutError()
        return {"status":"accepted","post_id":service}

class Social(unittest.TestCase):
    def test_current_official_notice(self):
        self.assertEqual(STORY["date_label"],"21.12.2026. u 15:22")
        self.assertIn("Putevi Srbije",m.caption(STORY))
    def test_skip_unapproved_stale_or_future(self):
        for change in [
            {"source_url":SAMPLE["source_url"].replace(".rs/",".rs.example/")},
            {"source_url":SAMPLE["source_url"].replace("21-12-2026","20-12-2026")},
            {"title":"Slavna glumica o deci"},
            {"published_at":"2026-12-20T22:59:00Z"},
            {"published_at":"2026-12-21T21:30:00Z"},
            {"published_at":"2026-12-21T14:22"},
        ]:
            self.assertIsNone(m.choose({"articles":[{**SAMPLE,**change}]},NOW))
    @patch.object(m,"card",return_value=b"jpeg")
    def test_daily_lock_and_channel_retries(self,card):
        ledger,buffer = Ledger(),MockBuffer()
        channels = {n:n for n in m.NETWORKS}
        self.assertIsNone(m.deliver(ledger,buffer,"org",channels,None))
        first = m.deliver(ledger,buffer,"org",channels,STORY)
        self.assertEqual(first["channels"]["tiktok"]["status"],"attempting")
        next_ = m.deliver(ledger,buffer,"org",channels,{**STORY,"id":"other"})
        self.assertEqual(next_["story"],STORY)
        self.assertEqual(buffer.called,["facebook","instagram","tiktok","instagram"])
        self.assertEqual(next_["channels"]["instagram"]["status"],"accepted")
        self.assertEqual(card.call_count, 2)
    def test_buffer_channel_payload(self):
        buf = m.Buffer("not-an-actual-key")
        with patch.object(buf,"graph",return_value={"createPost":{"__typename":"PostActionSuccess","post":{"id":"test"}}}) as graph:
            buf.post("instagram","id",STORY,"image")
            data = graph.call_args.args[1]["input"]
            self.assertEqual(data["metadata"]["instagram"]["type"],"post")
            self.assertEqual(data["assets"],[{"image":{"id":"image"}}])
            self.assertEqual(data["schedulingType"],"automatic")

if __name__=="__main__":
    unittest.main()
