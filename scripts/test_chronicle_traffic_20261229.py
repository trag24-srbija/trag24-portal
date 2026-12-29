import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,29,9,40,tzinfo=dt.timezone.utc)
DATE=dt.datetime(2026,12,29,8,18,tzinfo=dt.timezone.utc)
H='Masovno vozili pijani i pod uticajem droga, a kritični period tek dolazi: Policija otkrila više od 11.000 prekršaja, pojačane kontrole se nastavljaju i tokom praznika'
E='Saobraćajna policija kontrolisala je oko 30.000 vozača i otkrila 11.170 prekršaja od početka 11. centralne akcije pojačane kontrole saobraćaja, koja se sprovodi od 24. decembra do 10. januara, izjavio je danas potpukovnik Uprave saobraćajne policije Vladimir Vida.'
URL='https://www.blic.rs/vesti/drustvo/policija-otkrila-vise-od-11000-prekrsaja-pojacane-kontrole-se-nastavljaju-i-tokom/m3gjty7'
ROAD='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/example'
HEAD='29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 9.25'
FOG='I А бр. 4, петља Трупале - ГП СРБ/БУГ - подигла се магла и видљивост је нормална.'

class Traffic(unittest.TestCase):
    def test_official_traffic_report(self):
        c=u.public_case_card('Blic',H,E,URL,DATE,NOW)
        self.assertEqual(c['title'],u.TRAFFIC_CONTROL_TITLE)
        self.assertTrue(u.keep_public_case(c,NOW))
        self.assertFalse(c['summary'])
    def test_unverified_or_mismatch(self):
        for e in [E.replace('11.170','10.900'), E.replace('izjavio je danas potpukovnik Uprave saobraćajne policije','rekli su očevici'), E+' Navodno.', E+' U pitanju je maloletnik.', E.replace('otkrila','nije otkrila')]:
            self.assertIsNone(u.public_case_card('Blic',H,e,URL,DATE,NOW))
        self.assertIsNone(u.public_case_card('N1',H,E,URL,DATE,NOW))
        self.assertIsNone(u.public_case_card('Blic',H+'?',E,URL,DATE,NOW))
    def test_road(self):
        c=u.road_safety_card(HEAD,FOG,ROAD,NOW)
        self.assertIn('Trupale',c['title'])
        self.assertTrue(u.keep_road_safety(c,NOW))
        self.assertIsNone(u.road_safety_card(HEAD,FOG.replace('Трупале','Бела Паланка'),ROAD,NOW))
        self.assertIsNone(u.road_safety_card(HEAD,FOG.replace('нормална','није нормална'),ROAD,NOW))
        self.assertIsNone(u.road_safety_card(HEAD,FOG+' • На другом путу могућа незгода.',ROAD,NOW))
        self.assertIsNone(u.road_safety_card(HEAD,FOG,'https://example.com/fake',NOW))
    def test_restriction_supersedes_clearance(self):
        c=u.road_safety_card(HEAD,FOG,ROAD,NOW)
        n=u.road_safety_card('29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 10.30','I А бр. 4, петља Трупале - ГП СРБ/БУГ - видљивост смањена због местимичне магле.',ROAD+'-new',NOW)
        self.assertIn('Smanjena vidljivost',n['title'])
        states={}
        for x in (n,c):u.update_road_safety(states,x)
        self.assertEqual(list(states.values()),[n])
if __name__=='__main__':unittest.main()
