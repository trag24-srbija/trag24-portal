import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,29,14,35,tzinfo=dt.timezone.utc)
H='29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 13.40'
H_OLD='29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 13.00'
U='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/example'
CLEAR='• На укључењу/искључењу на I А бр.4, у зони петље Ниш исток - нормализован саобраћај након саобраћајне незгоде.'
RESTRICT='• Саобраћајна незгода: на укључењу/искључењу на I А бр.4, у зони петље Ниш исток - саобраћај се одвија наизменичним пропуштањем возила, док се на државном путу I А реда број 4 саобраћај одвија нормално. Јавност ће бити благовремено обавештена о нормализацији саобраћаја. Молимо учеснике у саобраћају да прилагоде брзину кретања условима на путу.'

class Ramps(unittest.TestCase):
    def card(self, lead, head=H, url=U):
        return u.road_safety_card(head,lead,url,NOW)
    def test_actual_clearance_and_prior_restriction(self):
        a,b=self.card(CLEAR),self.card(RESTRICT,H_OLD,U+'-old')
        self.assertEqual(a['title'],'Putevi Srbije: Normalizovan saobraćaj posle nezgode kod petlje Niš istok')
        self.assertEqual(b['title'],'Putevi Srbije: Naizmenično propuštanje vozila zbog nezgode kod petlje Niš istok')
        self.assertTrue(u.keep_road_safety(a,NOW))
        self.assertTrue(u.keep_road_safety(b,NOW))
        for order in ((a,b),(b,a)):
            states={}
            for c in order:u.update_road_safety(states,c)
            self.assertEqual(list(states.values()),[a])
    def test_other_explicit_location(self):
        a=self.card(CLEAR.replace('Ниш исток','Београд југ'))
        self.assertIn('Beograd jug',a['title'])
        self.assertNotEqual(u.road_safety_key(a),u.road_safety_key(self.card(CLEAR)))
    def test_denial_uncertainty_routine(self):
        for x in (CLEAR.replace('нормализован','није нормализован'),
                  CLEAR.replace('нормализован','можда нормализован'),
                  CLEAR.replace('након саобраћајне незгоде','након радова'),
                  RESTRICT.replace('Саобраћајна незгода: ',''),
                  RESTRICT.replace('реда број 4','реда број 2'),
                  CLEAR+' • Могућа незгода на другом путу.'):
            self.assertIsNone(self.card(x))
    def test_no_conflicting_or_borrowed_state(self):
        self.assertIsNone(self.card(CLEAR+RESTRICT))
        self.assertIsNone(self.card(CLEAR.replace('нормализован саобраћај након саобраћајне незгоде.','информације се чекају.')+' • Нормализован саобраћај након саобраћајне незгоде.'))
    def test_safety_rejects_sensitive_or_wrong_source(self):
        self.assertIsNone(self.card(CLEAR+' У незгоди је повређено дете.'))
        self.assertIsNone(self.card(CLEAR,url='https://example.com/fake'))
        self.assertIsNone(self.card(CLEAR,head='29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 22.40'))
if __name__=='__main__':unittest.main()
