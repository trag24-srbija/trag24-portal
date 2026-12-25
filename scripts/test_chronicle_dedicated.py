"""Regression tests for dedicated chronicle feeds. Run: python scripts/test_chronicle_dedicated.py"""
import datetime as dt
import unittest
import update_news as u

NOW = dt.datetime(2026, 12, 25, 16, tzinfo=dt.timezone.utc)
URL = 'https://www.b92.net/info/hronika/123/example/vest'
TITLE = 'Hitna pomoć: U Beogradu tokom noći jedna saobraćajna nezgoda'
LEAD = 'U Beogradu se tokom noći dogodila jedna saobraćajna nezgoda, u kojoj nije bilo povređenih osoba, rečeno je u Hitnoj pomoći.'

class Tests(unittest.TestCase):
    def test_verified_service_notice(self):
        card = u.report_card('B92', TITLE, LEAD, URL, NOW, NOW)
        self.assertEqual(card['title'], u.OVERNIGHT_ONE_TITLE)
        self.assertTrue(u.keep_report(card, NOW))
        self.assertEqual(card['summary'], '')
    def test_negated_service_notice(self):
        self.assertIsNone(u.report_card('B92', TITLE, LEAD.replace('dogodila', 'nije dogodila'), URL, NOW, NOW))
    def test_minor(self):
        self.assertIsNone(u.report_card('B92', TITLE, LEAD.replace('nije bilo povređenih osoba','povređeno dete'), URL, NOW, NOW))
    def test_source(self):
        self.assertIsNone(u.report_card('B92', TITLE, LEAD, 'https://unverified.example/info/hronika/123/example/vest', NOW, NOW))
    def test_factory(self):
        self.assertEqual(u.material_fire_title('pozar u fabrici kod cajetine','u fabrici kod cajetine izbio je pozar'), 'Čajetina: Požar u fabrici')
    def test_factory_denied(self):
        self.assertFalse(u.material_fire_title('pozar u fabrici kod cajetine','u fabrici kod cajetine nije izbio pozar'))
    def test_factory_minor(self):
        self.assertFalse(u.material_fire_title('pozar u fabrici kod cajetine','u fabrici kod cajetine izbio je pozar i povredjeno je dete'))
    def test_court_denied(self):
        self.assertFalse(u.public_case_title('B92','doneta prva presuda','Veće Specijalnog suda u Beogradu nije osudilo zbog pranja novca'))
    def test_no_evidence(self):
        self.assertFalse(u.public_case_title('Nova.rs','produžen pritvor Draganu J. Vučićeviću','nepotvrđeno'))
    def test_court(self):
        self.assertEqual(u.public_case_title('B92','Doneta prva presuda','Veće Specijalnog suda u Beogradu osudilo je danas optužene zbog pranja novca.'), 'Beograd: Specijalni sud izrekao presudu u predmetu pranja novca')

if __name__ == '__main__':
    unittest.main()
