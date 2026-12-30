import datetime as dt
import unittest
from update_news import public_case_card, keep_public_case, ZAJECAR_PEDESTRIAN_ARREST

class ZajecarRoadProcedure(unittest.TestCase):
    now=dt.datetime(2026,12,30,20,38,tzinfo=dt.timezone.utc)
    date=now-dt.timedelta(minutes=3)
    title='Uhapšen vozač iz Zaječara: udario muškarca (80) na pešačkom prelazu'
    lead='Policija u Zaječaru uhapsila je V. Đ. (56) zbog sumnje da je jutros na pešačkom prelazu udario muškarca (80), koji je tom prilikom zadobio teške telesne povrede, saopštila je Policijska uprava Zaječar.'
    url='https://www.blic.rs/vesti/hronika/uhapsen-vozac-u-zajecaru-pokosio-deku-na-pesackom-prelazu/mf3ms52'
    def card(self, title=None, lead=None, source='Blic', url=None, date=None):
        return public_case_card(source,title or self.title,lead or self.lead,url or self.url,date or self.date,self.now)
    def test_confirmed_neutral(self):
        c=self.card()
        self.assertEqual(c['title'],ZAJECAR_PEDESTRIAN_ARREST)
        self.assertEqual(c['summary'],'')
        self.assertTrue(keep_public_case(c,self.now))
        self.assertNotIn('V. Đ.',str(c))
        self.assertNotIn('(80)',str(c))
    def test_reject_unattributed(self):
        self.assertIsNone(self.card(lead=self.lead.replace('saopštila je Policijska uprava Zaječar.','prenosi portal.')))
    def test_reject_wrong_city(self):
        self.assertIsNone(self.card(lead=self.lead.replace('u Zaječaru','u Nišu')))
    def test_reject_minor(self):
        self.assertIsNone(self.card(lead=self.lead.replace('(80)','(16)')))
    def test_reject_negation(self):
        self.assertIsNone(self.card(lead=self.lead.replace('uhapsila je','nije uhapsila')))
    def test_reject_additional_harm(self):
        self.assertIsNone(self.card(lead=self.lead+' Pominje se drugo nasilje.'))
    def test_reject_mismatch(self):
        self.assertIsNone(self.card(title=self.title.replace('pešačkom prelazu','parkingu')))
    def test_reject_future_stale(self):
        self.assertIsNone(self.card(date=self.now+dt.timedelta(minutes=1)))
        self.assertIsNone(self.card(date=self.now-dt.timedelta(hours=25)))
    def test_reject_bad_url(self):
        self.assertIsNone(self.card(url=self.url.replace('www.blic.rs','example.org')))
if __name__=='__main__':unittest.main()
