import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2027,1,1,10,9,tzinfo=dt.timezone.utc)
DATE=dt.datetime(2027,1,1,7,58,31,tzinfo=dt.timezone.utc)
URL='https://www.blic.rs/vesti/hronika/foto-tezak-udes-u-kikindi-kolima-unistio-betonsku-banderu-stub-pao-na-smrskano-vozilo/y5b28v1'
HEAD='(Foto) Težak udes u Kikindi: Automobilom pokosio betonsku banderu, stub pao direktno na smrskano vozilo'
LEAD='U Distričkoj ulici u Kikindi dogodila se saobraćajna nezgoda u kojoj je putnički automobil sleteo sa kolovoza i udario u betonski ulični stub.'

class KikindaTraffic(unittest.TestCase):
    def test_verified_rss(self):
        a=u.report_card('Blic',HEAD,LEAD,URL,DATE,NOW)
        self.assertEqual(a['title'],u.KIKINDA_DISTRICT_TRAFFIC)
        self.assertEqual(a['summary'],'')
        self.assertTrue(u.keep_report(a,NOW))
        self.assertEqual(a['category'],'Hronika')
        self.assertEqual(a['region'],'Srbija')
    def test_reject_mismatch_and_sensitive(self):
        for text in (LEAD.replace('Kikindi','Zrenjaninu'),LEAD.replace('dogodila se','nije se dogodila'),LEAD.replace('Distričkoj','drugoj'),LEAD+' Navodno.',LEAD+' Dete.',LEAD+' Arhivski izveštaj.'):
            with self.subTest(text=text):self.assertIsNone(u.report_card('Blic',HEAD,text,URL,DATE,NOW))
        self.assertIsNone(u.report_card('Blic',HEAD.replace('Kikindi','Zrenjaninu'),LEAD,URL,DATE,NOW))
        self.assertIsNone(u.report_card('Blic',HEAD,LEAD,URL.replace('www.blic.rs','example.com'),DATE,NOW))
        self.assertIsNone(u.report_card('Blic',HEAD,LEAD,URL,DATE-dt.timedelta(days=3),NOW))
        self.assertIsNone(u.report_card('Blic',HEAD,LEAD,URL,NOW+dt.timedelta(minutes=1),NOW))
if __name__=='__main__':unittest.main()
