import datetime as dt, unittest
from sports_learning import verified_player_context
class PlayerContextTests(unittest.TestCase):
    def test_valid_and_invalid(self):
        k=dt.datetime(2026,12,30,20,tzinfo=dt.timezone.utc)
        valid={"player":"A","team":"Home","role":"Napadač","availability":"Nepotvrđen","metrics":[{"label":"Golovi","value":3}],"source_url":"https://club.example","source_published_at":"2026-12-29","assessment":"Provera"}
        c={"version":1,"checked_at":"2026-12-30T18:00:00Z","players":[valid,dict(valid,player="B",source_published_at="2026-12-30T21:00:00Z"),dict(valid,player="C",team="Other"),dict(valid,player="D",source_published_at="2026-12-30"),dict(valid,player="E",metrics=[{"label":"Golovi","value":-1}]),dict(valid,player="F",source_url="javascript:alert(1)")]}
        m={"home":"Home","away":"Away","player_context":c}
        self.assertEqual([x["player"] for x in verified_player_context(m,k)["players"]],["A"])
        c["checked_at"]="2026-12-30T21:00:00Z"
        self.assertIsNone(verified_player_context(m,k))
if __name__=="__main__":unittest.main()
