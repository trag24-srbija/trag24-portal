import datetime as dt
import hashlib
import unittest
import update_news as u

NOW=dt.datetime(2027,1,1,15,7,tzinfo=dt.timezone.utc)
HEAD='1.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 15.20'
URL='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/1-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-15-20'
LEAD='• I А бр. 2, зона тунела Лаз - због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река.'
class LazFog(unittest.TestCase):
    def test_actual_notice(self):
        c=u.road_safety_card(HEAD,LEAD,URL,NOW)
        self.assertEqual(c['title'],'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Laz')
        self.assertEqual(c['id'],hashlib.sha256(URL.encode()).hexdigest()[:20])
        self.assertEqual(c['published_at'],'2027-01-01T14:20+00:00')
        self.assertTrue(u.keep_road_safety(c,NOW))
    def test_location_and_negation(self):
        for b in [LEAD.replace('бр. 2','бр. 1'),LEAD.replace('Лаз','Тест'),LEAD.replace('смањена','није смањена'),LEAD.replace('због појаве магле','могућа појава магле'),LEAD.replace('због појаве магле','радови')]:
            self.assertIsNone(u.road_safety_card(HEAD,b,URL,NOW))
    def test_wrong_source(self):
        self.assertIsNone(u.road_safety_card(HEAD,LEAD,'https://example.com/fake',NOW))
    def test_clearance_supersedes(self):
        warning=u.road_safety_card(HEAD,LEAD,URL,NOW)
        later_head=HEAD.replace('15.20','15.30')
        later_url=URL.replace('15-20','15-30')
        clear=u.road_safety_card(later_head,'• I А бр. 2, у зони тунела Лаз - нема више магле и видљивост је нормална.',later_url,NOW)
        self.assertEqual(clear['title'],'Putevi Srbije: Vidljivost normalizovana u zoni tunela Laz')
        self.assertEqual(u.road_safety_key(warning),u.road_safety_key(clear))
        items={};u.update_road_safety(items,warning);u.update_road_safety(items,clear);self.assertEqual(list(items.values()),[clear])
if __name__=='__main__': unittest.main()
