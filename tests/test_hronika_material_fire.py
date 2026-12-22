import datetime as dt
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from update_news import report_card, keep_report, CHRONICLE_FEEDS

class MaterialFires(unittest.TestCase):
    now = dt.datetime(2026, 12, 22, 12, tzinfo=dt.timezone.utc)
    date = dt.datetime(2026, 12, 22, 5, 56, tzinfo=dt.timezone.utc)
    # Captured publisher RSS fields, abbreviated to the factual clauses.
    head = 'Izgorelo više kamiona u Novom Sadu! Buknuo veći požar u distributivnom centru'
    lead = ('Više kamiona izgorelo je tokom noći u požaru koji je izbio u krugu distributivnog centra '
            'na Zrenjaninskom putu u Novom Sadu. Prema prvim informacijama, povređenih nije bilo.')
    url = 'https://www.blic.rs/vesti/drustvo/izgorelo-vise-kamiona-u-novom-sadu-buknuo-veci-pozar-dim-i-vatra-kuljaju-na-sve/c1ylnht'

    def make(self, head=None, lead=None, url=None, date=None):
        return report_card('Blic', head or self.head, lead or self.lead,
                           url or self.url, date or self.date, self.now)

    def test_society_feed(self):
        self.assertIn(('Blic', 'https://www.blic.rs/rss/Vesti/Drustvo'), CHRONICLE_FEEDS)
        card = self.make()
        self.assertEqual(card['title'], 'Novi Sad: Izgorelo više kamiona u distributivnom centru')
        self.assertEqual(card['category'], 'Hronika')
        self.assertEqual(card['region'], 'Srbija')
        self.assertEqual(card['source_url'], self.url)
        self.assertTrue(keep_report(card, self.now))
        self.assertFalse(keep_report(card, self.now + dt.timedelta(days=3)))

    def test_other_city_and_object(self):
        card = self.make('Požar u magacinu u Nišu', 'Izbio je požar u magacinu u Nišu. Nema povređenih.')
        self.assertEqual(card['title'], 'Niš: Požar u magacinu')
        self.assertTrue(keep_report(card, self.now))

    def test_reject_sensitive_or_uncertain(self):
        for lead in (self.lead + ' Povređen je maloletnik.',
                     self.lead + ' Policija sumnja na izazivanje požara.',
                     self.lead + ' Jedna osoba je povređena.',
                     self.lead.replace('Više kamiona izgorelo','Nije tačno da je više kamiona izgorelo'),
                     self.lead.replace('Novom Sadu','Nišu'),
                     self.lead + ' Prema nezvaničnim informacijama.',
                     self.lead.replace('povređenih nije bilo','nije bilo požara')):
            with self.subTest(lead=lead):
                self.assertIsNone(self.make(lead=lead))

    def test_reject_unverified_paths_and_times(self):
        self.assertIsNone(self.make(url=self.url.replace('www.blic.rs','example.org')))
        self.assertIsNone(self.make(url=self.url.replace('/drustvo/','/zabava/')))
        self.assertIsNone(self.make(date=self.now+dt.timedelta(minutes=1)))
        self.assertIsNone(self.make(date=self.now-dt.timedelta(days=3)))

if __name__ == '__main__':
    unittest.main()
