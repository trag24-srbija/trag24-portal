import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,29,19,tzinfo=dt.timezone.utc)
BASE='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/29-12-2026-example'
NIS='Саобраћајна незгода: I А бр. 1, петља Ниш југ – петља Мерошина, смер Ниш- Прешево, у близини петље Мерошина - за саобраћај затворене возна и претицајна саобраћајна трака. Јавност ће бити благовремено обавештена о нормализацији саобраћаја.'
CLEAR='I А реда број 1, петља Ниш југ – петља Мерошина, смер Ниш- Прешево, у близини петље Мерошина - нормализован саобраћај након саобраћајне незгоде.'
NORTH='Саобраћајна незгода: I А бр. 4, петља Ниш север – петља Ниш исток, на 5. км у смеру Пирот - Ниш, саобраћај се одвија претицајном саобраћајном траком, док су за саобраћај затворене возна и зауставна трака. Екипе су на терену.'
APPROACH='I А бр. 2, Обреновац - Нови Београд, на 1,5 km пре петље Сурчин Југ, ка Београду - нормализован саобраћај након саобраћајних незгода.'
BEFORE='Саобраћајне незгоде: I А бр. 2, Обреновац - Нови Београд, на 1,5 km пре петље Сурчин Југ, ка Београду, за саобраћај затворена претицајна саобраћајна трака.'
class Segments(unittest.TestCase):
 def card(self,lead,time='17.12'):
  return u.road_safety_card('29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - '+time,lead,BASE+time.replace('.','-'),NOW)
 def test_directions_and_lanes(self):
  a=self.card(NIS);b=self.card(CLEAR,'17.44');c=self.card(NORTH,'17.40')
  self.assertEqual(a['title'],'Putevi Srbije: Ograničen saobraćaj zbog nezgode na deonici Niš jug–Merošina')
  self.assertEqual(c['title'],'Putevi Srbije: Ograničen saobraćaj zbog nezgode na deonici Niš sever–Niš istok')
  self.assertEqual(u.road_safety_key(a),u.road_safety_key(b))
  self.assertNotEqual(u.road_safety_key(a),u.road_safety_key(c))
  for card in (a,b,c):self.assertTrue(u.keep_road_safety(card,NOW))
  for order in ((a,b,c),(c,b,a)):
   states={}
   for row in order:u.update_road_safety(states,row)
   self.assertEqual({x['id'] for x in states.values()},{b['id'],c['id']})
 def test_plural_clearance(self):
  a=self.card(BEFORE,'16.20');b=self.card('• Саобраћајнa незгодa:I А бр. 1, у тунелу Бели Поток, ка Добановцима, саобраћај се одвија претицајном саобраћајном траком. • '+APPROACH,'19.10')
  self.assertTrue(u.keep_road_safety(b,NOW))
  self.assertEqual(u.road_safety_key(a),u.road_safety_key(b))
  self.assertIn('Normalizovan saobraćaj',b['title'])
  self.assertNotIn('Beli Potok',b['title'])
  states={}
  for c in (b,a):u.update_road_safety(states,c)
  self.assertEqual(list(states.values()),[b])
 def test_reject_uncertain_or_wrong_route(self):
  for body in (NIS.replace('Саобраћајна незгода:','Радови:'),NIS.replace('затворене','нису затворене'),NIS.replace('затворене','могуће затворене'),NIS.replace('петља Мерошина','петља Ниш југ'),NIS+' Повређени путници.',CLEAR.replace('нормализован','није нормализован'),APPROACH.replace('нормализован','можда нормализован'),APPROACH.replace('саобраћајних незгода','радова'),NIS+' • '+NORTH):
   self.assertIsNone(self.card(body),body)
if __name__=='__main__':unittest.main()
