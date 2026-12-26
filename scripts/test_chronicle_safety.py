"""Daily public safety coverage regression tests; run python scripts/test_chronicle_safety.py."""
import datetime as dt
import unittest
import update_news as u

NOW = dt.datetime(2026, 12, 26, 7, tzinfo=dt.timezone.utc)
BULLETIN = '26.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 7.50'
ROAD_URL = 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/example'
BLIC_URL = 'https://www.blic.rs/vesti/hronika/example/123abc'
HIGHWAY_HEAD = 'Kolaps na auto-putu Beograd-Niš zbog saobraćajne nesreće'
HIGHWAY_LEAD = 'Na auto-putu Beograd-Niš večeras je došlo do teške saobraćajne nesreće.'

class SafetyTests(unittest.TestCase):
    def test_highway(self):
        c = u.report_card('Blic', HIGHWAY_HEAD, HIGHWAY_LEAD, BLIC_URL, NOW, NOW)
        self.assertEqual(c['title'], 'Saobraćajna nezgoda na auto-putu Beograd–Niš')
        self.assertTrue(u.keep_report(c, NOW))

    def test_highway_different_route(self):
        self.assertIsNone(u.report_card('Blic', HIGHWAY_HEAD, HIGHWAY_LEAD.replace('Niš','Novi Sad'), BLIC_URL, NOW, NOW))

    def test_highway_denial(self):
        self.assertIsNone(u.report_card('Blic', HIGHWAY_HEAD, HIGHWAY_LEAD.replace('je došlo','nije došlo'), BLIC_URL, NOW, NOW))

    def test_highway_minor(self):
        self.assertIsNone(u.report_card('Blic', HIGHWAY_HEAD, HIGHWAY_LEAD+' Povređeno dete.', BLIC_URL, NOW, NOW))

    def test_highway_host(self):
        self.assertIsNone(u.report_card('Blic', HIGHWAY_HEAD, HIGHWAY_LEAD,'https://unverified.example/vesti/hronika/example/123abc',NOW,NOW))

    def test_official_fog_latest(self):
        old = u.road_safety_card('26.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 6.15', 'Na deonici petlja Malča - tunel Bancarevo, zbog pojave magle vidljivost smanjena na 50 metara.', ROAD_URL+'-old', NOW)
        newer = u.road_safety_card(BULLETIN,'U zoni tunela Bancarevo - nema više magle i vidljivost je normalna.', ROAD_URL, NOW)
        states = {}
        u.update_road_safety(states,newer)
        u.update_road_safety(states,old)
        self.assertEqual(len(states),1)
        self.assertIn('normalizovana',states['tunel-bancarevo-fog']['title'])
        self.assertTrue(u.keep_road_safety(newer,NOW))

    def test_official_landslide_latest(self):
        old = u.road_safety_card('25.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 23.23','GP Gostun, obustava saobraćaja zbog odrona.',ROAD_URL+'-old',NOW)
        newer = u.road_safety_card('25.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 23.54','Neposredno pre graničnog prelaza Gostun - nakon obustave zbog odrona, vozila se naizmenično propuštaju.',ROAD_URL,NOW)
        states={}
        u.update_road_safety(states,old)
        u.update_road_safety(states,newer)
        self.assertEqual(len(states),1)
        self.assertIn('Naizmenično',states['gostun-landslide']['title'])
        self.assertTrue(u.keep_road_safety(newer,NOW))

    def test_official_routine(self):
        self.assertIsNone(u.road_safety_card(BULLETIN,'Planirani radovi u tunelu Bancarevo.',ROAD_URL,NOW))

    def test_official_minor(self):
        self.assertIsNone(u.road_safety_card(BULLETIN,'Nema više magle i vidljivost je normalna u zoni tunela Bancarevo, povređeno dete.',ROAD_URL,NOW))

    def test_official_host(self):
        self.assertIsNone(u.road_safety_card(BULLETIN,'Nema više magle i vidljivost je normalna u zoni tunela Bancarevo.',ROAD_URL.replace('www.putevi-srbije.rs','unverified.example'),NOW))

    def test_prosecutor_statement(self):
        h='Detalji krivične prijave koju je Stefanović podneo protiv Dolovac: Oglasilo se Više javno tužilaštvo'
        e='Glavni javni tužilac Višeg javnog tužilaštva u Beogradu podneo je Javnom tužilaštvu za organizovani kriminal novu krivičnu prijavu protiv Vrhovnog javnog tužioca.'
        self.assertTrue(u.public_case_card('Blic',h,e,BLIC_URL,NOW,NOW))
        self.assertIsNone(u.public_case_card('Blic',h,e.replace('podneo je','nije podneo'),BLIC_URL,NOW,NOW))

    def test_construction_case(self):
        h='Tužilaštvo traži pritvor: Saslušani pred tužiocem'
        e='Treće osnovno javno tužilaštvo u Beogradu obaveštava javnost da je javni tužilac saslušao osumnjičene, odgovorna lica privrednog društva, zbog postojanja osnova sumnje da su izvršili krivično delo Građenje bez građevinske dozvole.'
        self.assertTrue(u.public_case_card('Blic',h,e,BLIC_URL,NOW,NOW))
        self.assertIsNone(u.public_case_card('Blic',h,e.replace('saslušao','nije saslušao'),BLIC_URL,NOW,NOW))

    def test_cyrillic_business_fraud(self):
        h='Ухапшен привредник из Ћићевца, осумњичен за превару од скоро четири милина динара'
        e='Одговорно лице фирме из Крушевца ухапшено је због сумње на превару у привредном пословању, саопштио је МУП.'
        c=u.judicial_card('RTS – Hronika', h, e,'https://www.rts.rs/vesti/hronika/6114977/cicevac-privrednik-prevara-hapsenje.html',NOW,NOW)
        self.assertEqual(c['arrest_subject'],'prevaru u privrednom poslovanju')
        self.assertTrue(list(u.publishable_judicial([c])))

if __name__ == '__main__':
    unittest.main()
