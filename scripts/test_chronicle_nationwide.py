"""Nationwide official road-event selection and neutral fire regressions."""
import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,26,17,15,tzinfo=dt.timezone.utc)
HEAD='26.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 18.08'
OLD_HEAD='26.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 17.30'
URL='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/example'
NIS='• I А бр. 1, петља Ниш Југ – петља Мерошина, смер Ниш - Прешево, у близини петље Ниш Југ, нормализован саобраћај након саобраћајне незгоде.'
NIS_OLD='• Саобраћајна незгода: I А бр. 1, петља Ниш Југ – петља Мерошина, смер Ниш - Прешево, у близини петље Ниш Југ, затворене возна и зауставна трака. Јавност ће бити благовремено обавештена о нормализацији саобраћаја. • II Б бр. 339, код Јелове Горе, радови на рехабилитацији коловоза.'
POZ='• I А бр. 1, петља Мали Пожаревац - петља Врчин, на Бегаљичком брду, ка Нишу - нормализован саобраћај након саобраћајне незгоде.'
POZ_OLD='• Саобраћајна незгода: I А бр. 1, петља Мали Пожаревац - петља Врчин, на Бегаљичком брду, ка Нишу - затворена претицајна саобраћајна трака. Јавност ће бити благовремено обавештена о нормализацији саобраћаја.'
FIRE_H='Prvi snimci sa mesta požara u Mirijevu! Gorele stvari i klima u stanu, devojka bila zarobljena na terasi!'
FIRE_E='Jutros je u stanu u beogradskom naselju Mirijevo izbio požar. Požar je ugašen, a spasena osoba predata lekarskoj ekipi.'
FIRE_URL='https://www.blic.rs/vesti/hronika/example/abc123'

class Tests(unittest.TestCase):
    def card(self,lead,head=HEAD,url=URL):
        return u.road_safety_card(head,lead,url,NOW)

    def test_nis(self):
        c=self.card(NIS)
        self.assertEqual(c['title'],'Putevi Srbije: Normalizovan saobraćaj posle nezgode na deonici Niš Jug–Merošina')
        self.assertTrue(u.keep_road_safety(c,NOW))

    def test_pozarevac_niš_direction(self):
        c=self.card(POZ)
        self.assertEqual(c['title'],'Putevi Srbije: Normalizovan saobraćaj posle nezgode na deonici Mali Požarevac–Vrčin')
        self.assertTrue(u.keep_road_safety(c,NOW))

    def test_latest_state_independent_corridors(self):
        states={}
        for c in [self.card(NIS),self.card(NIS_OLD,OLD_HEAD,URL+'-old'),self.card(POZ_OLD,OLD_HEAD,URL+'-other-old'),self.card(POZ,HEAD,URL+'-other-new')]:
            u.update_road_safety(states,c)
        self.assertEqual(len(states),2)
        self.assertTrue(all('Normalizovan' in x['title'] for x in states.values()))

    def test_reject_future_or_denial(self):
        self.assertIsNone(self.card(NIS.replace('нормализован','није нормализован')))
        self.assertIsNone(self.card(NIS,'26.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 23.00'))

    def test_reject_unverified_host(self):
        self.assertIsNone(self.card(NIS,url=URL.replace('www.putevi-srbije.rs','unverified.example')))

    def test_reject_planned_roadworks(self):
        self.assertIsNone(self.card(NIS.replace('нормализован саобраћај након саобраћајне незгоде','радови на обнови коловоза')))

    def test_reject_two_accidents_in_one_bulletin(self):
        self.assertIsNone(self.card(NIS+POZ))

    def test_reject_victim_details(self):
        self.assertIsNone(self.card(NIS+' Povređeno dete.'))

    def test_no_borrowing_status_from_other_bulletin(self):
        self.assertIsNone(self.card('• Saobraćajna nezgoda: I A br. 1, petlja Niš Jug – petlja Merošina, informacije se čekaju. • I A br. 1, sanacija, normalizovan saobraćaj nakon saobraćajne nezgode.'))

    def test_fire_neutral(self):
        card=u.report_card('Blic',FIRE_H,FIRE_E,FIRE_URL,NOW,NOW)
        self.assertEqual(card['title'],'Beograd: Ugašen požar u stanu u Mirijevu')
        self.assertTrue(u.keep_report(card,NOW))
        self.assertFalse(card['summary'])

    def test_fire_denial_or_minor(self):
        self.assertIsNone(u.report_card('Blic',FIRE_H,FIRE_E.replace('Požar je ugašen','Požar nije ugašen'),FIRE_URL,NOW,NOW))
        self.assertIsNone(u.report_card('Blic',FIRE_H,FIRE_E+' Povređeno dete.',FIRE_URL,NOW,NOW))

    def test_fire_without_confirmation(self):
        self.assertIsNone(u.report_card('Blic',FIRE_H,FIRE_E.replace('Požar je ugašen','Požar još traje'),FIRE_URL,NOW,NOW))

if __name__=='__main__':unittest.main()
