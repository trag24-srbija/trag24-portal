import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2027,1,1,12,10,tzinfo=dt.timezone.utc)
DATE=dt.datetime(2027,1,1,11,1,3,tzinfo=dt.timezone.utc)
URL='https://www.juznevesti.com/hronika/pu-nis-noc-u-nisu-protekla-relativno-mirno-6-saobracajki-i-3-narusavanja-javnog-reda-i-mira/'
HEAD='PU Niš: Noć u Nišu protekla relativno mirno – 6 saobraćajki i 3 narušavanja javnog reda i mira'
LEAD='Novogodišnja noć i jutro protekli su u Nišu, kako kažu u Policijskoj upravi Niš, relativno mirno. U periodu od 18 sati 31. decembra do 6 ujutru 1. januara zabeležena su 3 narušavanja javnog reda i mira, kao i 6 saobraćajnih nezgoda.'

class NisNewYear(unittest.TestCase):
    def test_report(self):
        for src in ('Južne vesti – Hronika','Južne vesti'):
            r=u.report_card(src,HEAD,LEAD,URL,DATE,NOW)
            self.assertEqual(r['title'],u.NIS_NEW_YEAR_TRAFFIC)
            self.assertEqual(r['summary'],'')
            self.assertEqual(r['category'],'Hronika')
            self.assertTrue(u.keep_report(r,NOW))

    def test_invalid(self):
        for lead in (LEAD.replace('Nišu','Pirotu'),LEAD.replace('Policijskoj','drugoj'),LEAD.replace('6 saobraćajnih','7 saobraćajnih'),LEAD.replace('31. decembra','30. decembra'),LEAD.replace('zabeležena su','nisu zabeležena'),LEAD+' Navodno.',LEAD+' Dete.',LEAD+' Poginuo.',LEAD+' Arhivski izveštaj.'):
            with self.subTest(lead=lead):
                self.assertIsNone(u.report_card('Južne vesti – Hronika',HEAD,lead,URL,DATE,NOW))
        self.assertIsNone(u.report_card('Južne vesti – Hronika',HEAD.replace('6 saobraćajki','7 saobraćajki'),LEAD,URL,DATE,NOW))
        self.assertIsNone(u.report_card('Južne vesti – Hronika',HEAD,LEAD,URL.replace('www.juznevesti.com','example.com'),DATE,NOW))
        self.assertIsNone(u.report_card('Južne vesti – Hronika',HEAD,LEAD,URL,DATE-dt.timedelta(days=1),NOW))

if __name__=='__main__':unittest.main()
