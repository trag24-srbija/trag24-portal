"""Regression checks for neutral, attributed public-procedure Hronika cards."""
import datetime as dt
import unittest

from update_news import public_case_card, public_case_title, keep_public_case


class PublicCaseTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 24, 11, 0, tzinfo=dt.timezone.utc)
        self.title = 'Uhapšen predsednik opštine Dimitrovgrad'
        self.lead = ('Zbog sumnje na zloupotrebu službenog položaja, po nalogu '
                     'Višeg javnog tužilaštva u Nišu, uhapšen je predsednik opštine Dimitrovgrad.')
        self.link = 'https://www.juznevesti.com/hronika/uhapsen-predsednik-opstine-dimitrovgrad/'
        self.source = 'Južne vesti – Hronika'

    def test_municipal_arrest(self):
        card = public_case_card(self.source, self.title, self.lead, self.link, self.now, self.now)
        self.assertEqual(card['title'], 'Dimitrovgrad: Hapšenje lokalnih funkcionera zbog sumnje na zloupotrebu položaja')
        self.assertTrue(keep_public_case(card, self.now))
        self.assertFalse(keep_public_case(dict(card, title='Izveštaj o hapšenju'), self.now))

    def test_another_city(self):
        title = self.title.replace('Dimitrovgrad', 'Pirot')
        lead = self.lead.replace('Dimitrovgrad', 'Pirot')
        self.assertIn('Pirot:', public_case_title(self.source, title, lead))

    def test_reject_minors_and_uncertainty(self):
        for lead in (self.lead + ' Maloletna osoba.', self.lead + ' Nezvanično.',
                     self.lead.replace('Zbog sumnje', 'Bez sumnje'),
                     self.lead.replace('Dimitrovgrad', 'Kikinda')):
            self.assertFalse(public_case_title(self.source, self.title, lead))
        self.assertFalse(public_case_title(self.source, self.title + '?', self.lead))

    def test_reject_untrusted_url_and_old_date(self):
        self.assertIsNone(public_case_card(self.source, self.title, self.lead,
                          'https://example.com/hronika/uhapsen-predsednik/', self.now, self.now))
        self.assertIsNone(public_case_card(self.source, self.title, self.lead,
                          self.link, self.now - dt.timedelta(days=3), self.now))

    def test_procedural_outcome_not_claim_of_guilt(self):
        t = 'Sud odbio da Šapiću odredi pritvor, braniće se sa slobode'
        e = ('Treći osnovni sud u Beogradu odbio je predlog tužilaštva da gradonačelniku Beograda odredi pritvor. '
             'U daljem toku postupka će se braniti sa slobode.')
        self.assertEqual(public_case_title('RTS – Hronika', t, e),
                         'Beograd: Sud odbio predlog za pritvor gradonačelnika')
        self.assertFalse(public_case_title('RTS – Hronika', t, e.replace('odbio je', 'prihvatio je')))


if __name__ == '__main__':
    unittest.main()
