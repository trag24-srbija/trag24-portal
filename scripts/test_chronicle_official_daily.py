import datetime as dt
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.sax.saxutils import escape
import update_news as u

NOW = dt.datetime(2026, 12, 28, 16, 45, tzinfo=dt.timezone.utc)
ACTION = (
    'N1', 'MUP: Pronađeno 5,7 tona duvana i više od 27.000 paklica cigareta, krivične prijave protiv 31 osobe',
    'U akciji suzbijanja nelegalnog prometa akciznih proizvoda, sprovedenoj tokom decembra na teritoriji 18 policijskih uprava, pronađeno je 5,7 tona duvan',
    'https://n1info.rs/vesti/mup-pronadjeno-57-tona-duvana-i-vise-od-27000-paklica-cigareta-krivicne-prijave-protiv-31-osobe/',
    dt.datetime(2026,12,28,14,16,5,tzinfo=dt.timezone.utc))
ARREST = (
    'Blic', 'Policija uhapsila muškarca osumnjičenog da je švercovao cigare',
    'Po nalogu Višeg javnog tužilaštva u Novom Sadu uhapšen je osumnjičeni zbog sumnje da je organizovao prevoz cigareta.',
    'https://www.blic.rs/vesti/hronika/razbijen-bunker-u-autobusu-na-izlasku-iz-srbije-a-unutra-sok/ecfg676',
    dt.datetime(2026,12,28,12,7,4,tzinfo=dt.timezone.utc))
OVERNIGHT = (
    'B92', 'Hitna pomoć: U Beogradu tokom noći četiri saobraćajne nezgode, jedna osoba teže povređena',
    'Osoba je prevezena u Urgentni centar, rečeno je Tanjugu u Hitnoj pomoći.',
    'https://www.b92.net/info/hronika/297248/hitna-pomoc-u-beogradu-tokom-noci-cetiri-saobracajne-nezgode-jedna-osoba-teze-povredjena/vest',
    dt.datetime(2026,12,28,6,44,tzinfo=dt.timezone.utc))
DOC = {'@type': 'NewsArticle', 'mainEntityOfPage': {'@id': OVERNIGHT[3]},
       'headline': OVERNIGHT[1], 'datePublished': '2026-12-28T07:44:00+01:00',
       'articleBody': 'U Beogradu su se tokom noći dogodile četiri saobraćajne nezgode. Hitna pomoć intervenisala je tokom noći.'}

class OfficialDailyTest(unittest.TestCase):
    def test_mup_action(self):
        card = u.public_case_card(*ACTION, NOW)
        self.assertEqual(card['title'], u.EXCISE_ACTION_TITLE)
        self.assertTrue(u.keep_public_case(card, NOW))
        self.assertEqual(card['category'], 'Hronika')
        self.assertNotIn('31', card['title'])

    def test_prosecutor_case(self):
        card = u.public_case_card(*ARREST, NOW)
        self.assertEqual(card['title'], u.EXCISE_ARREST_TITLE)
        self.assertTrue(u.keep_public_case(card, NOW))
        self.assertNotIn('bunker', card['title'])

    def test_no_unverified_case(self):
        for lead in ('Navodno je uhapšen zbog krijumčarenja cigareta.',
                     'Po nalogu Višeg javnog tužilaštva u Novom Sadu možda je uhapšen osumnjičeni zbog sumnje na krijumčarenje cigareta.',
                     'Po nalogu Višeg javnog tužilaštva u Novom Sadu uhapšen maloletnik zbog sumnje na krijumčarenje cigareta.',
                     'Po nalogu Višeg javnog tužilaštva u Novom Sadu uhapšen osumnjičeni zbog sumnje na krađu.',
                     'Po nalogu Višeg javnog tužilaštva u Novom Sadu nije uhapšen osumnjičeni zbog sumnje na krijumčarenje cigareta.'):
            self.assertIsNone(u.public_case_card(ARREST[0], ARREST[1], lead, ARREST[3], ARREST[4], NOW))

    def test_no_foreign_or_stale(self):
        self.assertIsNone(u.public_case_card(*ACTION[:3], 'https://unknown.example/vesti/akcija/', ACTION[4], NOW))
        self.assertIsNone(u.public_case_card(*ACTION[:-1], NOW-dt.timedelta(days=3), NOW))

    def test_uptake_of_matching_article(self):
        self.assertEqual(u.overnight_article_evidence(*OVERNIGHT[1:], DOC), u.OVERNIGHT_FOUR_TITLE)
        self.assertEqual(u.report_card(*OVERNIGHT, NOW), None)

    def test_conflicting_unverified_article(self):
        for body in ('U Beogradu su se tokom noći dogodile tri saobraćajne nezgode.',
                     'U Novom Sadu su se tokom noći dogodile četiri saobraćajne nezgode.',
                     'U Beogradu su se tokom noći navodno dogodile četiri saobraćajne nezgode.',
                     'U Beogradu su se tokom noći dogodile četiri saobraćajne nezgode. Povređeno dete.',
                     'U Beogradu su se tokom noći dogodile četiri saobraćajne nezgode. U napadu su povređene osobe.'):
            self.assertEqual(u.overnight_article_evidence(*OVERNIGHT[1:], dict(DOC, articleBody=body)), '')
        for doc in (dict(DOC, mainEntityOfPage={'@id':'https://example.com/'}), dict(DOC, datePublished='2026-12-27T07:44:00+01:00')):
            self.assertEqual(u.overnight_article_evidence(*OVERNIGHT[1:], doc), '')

if __name__ == '__main__':
    unittest.main()
