import datetime as dt
import unittest
import update_news as u
NOW=dt.datetime(2026,12,29,16,5,tzinfo=dt.timezone.utc)
HEAD='29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 16.20'
URL='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/29-12-2026-example'
LEAD='• Саобраћајне незгоде: I А бр. 2, Обреновац - Нови Београд, на 1,5 km пре петље Сурчин Југ, ка Београду, за саобраћај затворена претицајна саобраћајна трака. Јавност ће бити благовремено обавештена о нормализацији саобраћаја. Молимо учеснике у саобраћају да прилагоде брзину кретања условима на путу.'
CLEAR='• I А бр. 2, Обреновац - Нови Београд, на 1,5 km пре петље Сурчин југ, ка Београду, нормализован саобраћај након саобраћајне незгоде.'
class Approach(unittest.TestCase):
 def card(self,lead,head=HEAD,url=URL):return u.road_safety_card(head,lead,url,NOW)
 def test_actual_bulletin(self):
  c=self.card(LEAD)
  self.assertEqual(c['title'],'Putevi Srbije: Ograničen saobraćaj zbog nezgode na deonici Obrenovac–Novi Beograd kod petlje Surčin jug, ka Beogradu')
  self.assertEqual(c['published_at'],'2026-12-29T15:20+00:00')
  self.assertTrue(u.keep_road_safety(c,NOW))
 def test_clearance_and_direction(self):
  a=self.card(LEAD); b=self.card(CLEAR,'29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 16.30',URL+'-clear')
  self.assertTrue(u.keep_road_safety(b,NOW))
  self.assertEqual(u.road_safety_key(a),u.road_safety_key(b))
  self.assertNotEqual(u.road_safety_key(a),u.road_safety_key(self.card(LEAD.replace('ка Београду','ка Обреновцу'))))
  for order in ((a,b),(b,a)):
   states={}
   for c in order:u.update_road_safety(states,c)
   self.assertEqual(list(states.values()),[b])
 def test_does_not_borrow_or_infer(self):
  for body in (LEAD.replace('Саобраћајне незгоде: ',''),
     LEAD.replace('затворена','није затворена'),
     LEAD.replace('затворена','можда затворена'),
     LEAD.replace('затворена','затворена због радова'),
     LEAD.replace('ка Београду, ',''),
     LEAD.replace('Обреновац - Нови Београд','Обреновац - Обреновац'),
     LEAD.replace('Саобраћајне незгоде:','Радови:'),
     LEAD+' '+CLEAR,
     LEAD+' У незгоди су повређени путници.'):
   self.assertIsNone(self.card(body),body)
  self.assertIsNone(self.card(LEAD,url='https://example.com/road'))
  self.assertIsNone(self.card(LEAD,head='29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 22.20'))
if __name__=='__main__':unittest.main()
