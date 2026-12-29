import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,29,12,10,tzinfo=dt.timezone.utc)
DATE=dt.datetime(2026,12,29,11,31,45,tzinfo=dt.timezone.utc)
SOURCE='Južne vesti – Hronika'
URL='https://www.juznevesti.com/hronika/zaplena-na-gradini-umesto-garderobe-u-koferima-imala-800-paklica-cigareta-i-500-paketa-rezanog-duvana/'
H='Zaplena na Gradini: Umesto garderobe, u koferima imala 800 paklica cigareta i 500 paketa rezanog duvana'
E='Prilikom kontrole prtljaga na graničnom prelazu “Gradina”, carinici su u autobusu, u koferima jedne putnice, našli ukupno 800 paklica cigareta raznih marki i 500 pakovanja rezanog duvana teškog 20 kilograma, kažu iz Uprave carina. Kako navode, putnica je predata na dalju nadležnost MUP-u, kao i krijumčarene cigarete i duvan.'

class Customs(unittest.TestCase):
    def test_actual_rss(self):
        c=u.public_case_card(SOURCE,H,E,URL,DATE,NOW)
        self.assertEqual(c['title'],u.CUSTOMS_GRADINA_TITLE)
        self.assertTrue(u.keep_public_case(c,NOW))
        self.assertEqual(c['category'],'Hronika')
        self.assertEqual(c['region'],'Srbija')
        self.assertEqual(c['summary'],'')
        for word in ('800','500','kofer','putnic','autobus'):
            self.assertNotIn(word,c['title'].lower())
    def test_reject_unverified(self):
        for e in [E.replace('kažu iz Uprave carina','navodi neimenovani izvor'),E.replace('Gradina','Preševo'),E.replace('našli','nisu našli'),E.replace('predata na dalju nadležnost MUP-u','mogla bi biti predata na dalju nadležnost MUP-u'),E+' Navodno.',E+' Učestvovao je maloletnik.',E+' Osoba je povređena.',E+' Zaplenjen je eksploziv.',E.split('Kako navode')[0]]:
            self.assertIsNone(u.public_case_card(SOURCE,H,e,URL,DATE,NOW),e)
        self.assertIsNone(u.public_case_card(SOURCE,H+'?',E,URL,DATE,NOW))
        self.assertIsNone(u.public_case_card('Telegraf',H,E,URL,DATE,NOW))
        self.assertIsNone(u.public_case_card(SOURCE,H,E,'https://example.com/example',DATE,NOW))
        self.assertIsNone(u.public_case_card(SOURCE,H,E,URL,NOW+dt.timedelta(seconds=1),NOW))
if __name__=='__main__':unittest.main()
