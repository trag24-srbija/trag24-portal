import datetime as dt
import unittest
import hashlib
import update_news as u

TITLE = 'Саобраћајна несрећа код Смедерева – две особе погинуле, три повређене'
LEAD = 'Две особе су погинуле, а три су повређене у тешкој саобраћајној несрећи која се догодила касно синоћ на обилазници око Смедерева, у близини Ковинског моста.'
URL = 'https://www.rts.rs/vesti/hronika/6117898/saobracajna-nesreca-kod-smedereva--dve-osobe-poginule-tri-povredjene.html'
NOW = dt.datetime(2026, 12, 30, 14, 35, tzinfo=dt.timezone.utc)
DATE = dt.datetime(2026, 12, 30, 8, 55, 14, tzinfo=dt.timezone.utc)

class SmederevoTrafficTests(unittest.TestCase):
    def test_verified_rss_neutral_headline(self):
        for source in ('RTS – Hronika', 'RTS'):
            card = u.report_card(source, TITLE, LEAD, URL, DATE, NOW)
            self.assertEqual(card['title'], u.SMEDEREVO_BYPASS_TRAFFIC)
            self.assertEqual(card['id'], hashlib.sha256(URL.encode()).hexdigest()[:20])
            self.assertEqual(card['summary'], '')
            self.assertEqual(card['category'], 'Hronika')
            self.assertEqual(card['region'], 'Srbija')
            self.assertTrue(u.keep_report(card, NOW))
            for bad in ('pogin', 'povređ', 'dve', 'tri'):
                self.assertNotIn(bad, card['title'].lower())

    def test_negative_and_conflicting(self):
        for body in (LEAD.replace('догодила', 'није догодила'),
                     LEAD.replace('касно синоћ', 'navodno'),
                     LEAD + ' Наводно.', LEAD + ' Вежба.', LEAD + ' Малолетник.',
                     LEAD.replace('Смедерева', 'Ниша'),
                     LEAD.replace('Ковинског моста', 'Панчевачког моста'),
                     'Saobraćajna nesreća u Smederevu.'):
            self.assertIsNone(u.report_card('RTS – Hronika', TITLE, body, URL, DATE, NOW), body)
        self.assertIsNone(u.report_card('RTS – Hronika', TITLE.replace('Смедерева', 'Ниша'), LEAD, URL, DATE, NOW))
        self.assertIsNone(u.report_card('RTS – Hronika', TITLE, LEAD, 'https://example.org/vesti/hronika/6117898/foo.html', DATE, NOW))
        self.assertIsNone(u.report_card('RTS – Hronika', TITLE, LEAD, URL, NOW-dt.timedelta(days=3), NOW))
        self.assertIsNone(u.report_card('RTS – Hronika', TITLE + '?', LEAD, URL, DATE, NOW))

if __name__ == '__main__':
    unittest.main()
