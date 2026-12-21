import datetime as dt
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from update_news import ROAD_VERGE_FIRE, SUBOTICA_ROAD_SIGNS, keep_report, report_card


class LocalReports(unittest.TestCase):
    now = dt.datetime(2026, 12, 21, 21, tzinfo=dt.timezone.utc)
    date = now - dt.timedelta(hours=1)
    fire_url = 'https://www.blic.rs/vesti/drustvo/pozar-kod-mihajlovca/c1zyzpz'
    fire_title = 'Požar pored auto-puta Beograd-Niš kod Mihajlovca'
    fire_lead = 'Požar je izbio danas pored puta Beograd–Niš, u blizini Mihajlovca.'
    n1_url = 'https://n1info.rs/vesti/nps-subotica-signalizacija/'
    n1_title = 'NPS Subotica: Policija utvrdila nepravilnosti saobraćajne signalizacije na Majšanskom putu'
    n1_lead = ('Saobraćajna policija u Subotici utvrdila je da privremena saobraćajna '
               'signalizacija tokom radova na Majšanskom putu nije bila postavljena i održavana.')

    def make(self, source, title, lead, url):
        return report_card(source, title, lead, url, self.date, self.now)

    def test_confirmed_fire(self):
        item = self.make('Blic', self.fire_title, self.fire_lead, self.fire_url)
        self.assertEqual(item['title'], ROAD_VERGE_FIRE)
        self.assertEqual(item['category'], 'Hronika')
        self.assertTrue(keep_report(item, self.now))
        self.assertFalse(keep_report(item, self.now + dt.timedelta(days=2)))

    def test_road_signs_keep_attribution(self):
        item = self.make('N1', self.n1_title, self.n1_lead, self.n1_url)
        self.assertEqual(item['title'], SUBOTICA_ROAD_SIGNS)
        self.assertTrue(keep_report(item, self.now))

    def test_reject_mismatch_and_sensitive_report(self):
        for lead in (self.fire_lead.replace('Mihajlovca', 'Jagodine'),
                     self.fire_lead + ' Pominje se maloletnik.',
                     'Nije izbio požar. ' + self.fire_lead):
            with self.subTest(lead=lead):
                self.assertIsNone(self.make('Blic', self.fire_title, lead, self.fire_url))

    def test_reject_untrusted_url_and_incomplete_lead(self):
        self.assertIsNone(self.make('Blic', self.fire_title, self.fire_lead,
                                    self.fire_url.replace('www.blic.rs', 'example.org')))
        self.assertIsNone(self.make('N1', self.n1_title, 'U toku su radovi.', self.n1_url))


if __name__ == '__main__':
    unittest.main()
