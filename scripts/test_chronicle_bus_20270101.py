import unittest
import datetime as dt
import update_news as u
NOW=dt.datetime(2027,1,1,14,8,tzinfo=dt.timezone.utc)
DATE=dt.datetime(2027,1,1,11,46,21,tzinfo=dt.timezone.utc)
URL='https://www.blic.rs/vesti/hronika/ukrao-autobus-pa-napravio-rusvaj-na-kosutnjaku-u-novogodisnjoj-noci/shz8015'
HEAD='Ukrao autobus, pa napravio rusvaj na Košutnjaku u novogodišnjoj noći! Policija ga pronašla vidno povređenog'
LEAD='Muškarac R. Đ. uhapšen je zbog sumnje da je tokom novogodišnje večeri neovlašćeno uzeo autobus stranih registarskih oznaka i njime se kretao ulicama Beograda, pri čemu je pričinjena materijalna šteta. Policija je potvrdila da je osumnjičeni uhapšen nakon što je autobusom udario u objekat, dok je vozilo pronađeno napušteno u Ulici Blagoja Parovića.'
class BusProcedure(unittest.TestCase):
    def test_card(self):
        r=u.public_case_card('Blic',HEAD,LEAD,URL,DATE,NOW)
        self.assertEqual(r['title'],u.BELGRADE_BUS_PROCEDURE)
        self.assertEqual(r['summary'],'')
        self.assertEqual(r['category'],'Hronika')
        self.assertTrue(u.keep_report(r,NOW))
    def test_negative(self):
        for lead in (LEAD.replace('Policija je potvrdila','Navodno'),LEAD.replace('Beograda','Niša'),LEAD.replace('uhapšen nakon','nije uhapšen nakon'),LEAD.replace('autobus stranih','kamion stranih'),LEAD+' Arhivski snimak.',LEAD+' Dete.',LEAD+' Povređen je putnik.'):
            with self.subTest(lead=lead):
                self.assertIsNone(u.public_case_card('Blic',HEAD,lead,URL,DATE,NOW))
        self.assertIsNone(u.public_case_card('Blic',HEAD.replace('Košutnjaku','Zemunu'),LEAD,URL,DATE,NOW))
        self.assertIsNone(u.public_case_card('Blic',HEAD,LEAD,URL.replace('www.blic.rs','example.com'),DATE,NOW))
        self.assertIsNone(u.public_case_card('Blic',HEAD,LEAD,URL,DATE-dt.timedelta(days=1),NOW))
        self.assertIsNone(u.public_case_card('Nova.rs',HEAD,LEAD,URL,DATE,NOW))
if __name__=='__main__':unittest.main()
