import datetime as dt
import hashlib
import unittest
import update_news as u

NOW=dt.datetime(2027,1,1,20,40,tzinfo=dt.timezone.utc)
ROWS=[('1.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 21.05', '• I А бр. 2, Паковраће - Прилипац - због појаве магле смањена видљивост до 100 m. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/1-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-21-05', 'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Pakovraće–Prilipac'), ('1.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 19.38', '• I М бр. 3, Мајур - Лозница - Због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река. Детаљније информације можете наћи у Извештају зимске службе, који се налази на интернет презентацији „Путеви Србије" д.о.о, на следећем линку: https://www.putevi-srbije.rs', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/1-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-19-38', 'Putevi Srbije: Smanjena vidljivost zbog magle na deonici Majur–Loznica'), ('1.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 19.00', '• I A бр. 2, Прељина – Паковраће, ка Пожеги, возило које је претходно учествовало у саобраћајној незгоди је уклоњено из зауставне траке. Саобраћај се одвија неометано.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/1-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-19-00', 'Putevi Srbije: Normalizovan saobraćaj posle nezgode na deonici Preljina–Pakovraće')]

class EveningRoads(unittest.TestCase):
    def test_three_real_notices(self):
        for title,lead,url,label in ROWS:
            c=u.road_safety_card(title,lead,url,NOW)
            self.assertEqual(c['title'],label)
            self.assertEqual(c['id'],hashlib.sha256(url.encode()).hexdigest()[:20])
            self.assertTrue(u.keep_road_safety(c,NOW))
    def test_fog_negated_or_invalid(self):
        for title,lead,url,_ in ROWS[:2]:
            for changed in [lead.replace('смањена','није смањена'),lead.replace('појаве магле','могуће појаве магле'),lead.replace('смањена видљивост','радови'),lead.replace('Прилипац','Тест').replace('Лозница','Тест'),lead.replace('бр. 2','бр. 1').replace('бр. 3','бр. 4')]:
                self.assertIsNone(u.road_safety_card(title,changed,url,NOW))
            self.assertIsNone(u.road_safety_card(title,lead,'https://example.org/notice',NOW))
    def test_clearance_supersedes_correct_warning(self):
        for title,lead,url,label in ROWS[:2]:
            c=u.road_safety_card(title,lead,url,NOW)
            # Same explicit route, a later independent official notice.
            cleared=lead.split('због појаве магле')[0].split('Због појаве магле')[0]+'нема више магле и видљивост је нормална.'
            later_title='1.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 21.20'
            later_url=url.rsplit('-',2)[0]+'-21-20'
            d=u.road_safety_card(later_title,cleared,later_url,NOW)
            self.assertIsNotNone(d)
            self.assertEqual(u.road_safety_key(c),u.road_safety_key(d))
            items={};u.update_road_safety(items,c);u.update_road_safety(items,d);u.update_road_safety(items,c)
            self.assertEqual(list(items.values()),[d])
    def test_clearance_requires_all_facts(self):
        title,lead,url,_=ROWS[2]
        for changed in [lead.replace('је уклоњено','није уклоњено'),lead.replace('неометано','отежано'),lead.replace('Паковраће','Тест'),lead.replace('бр. 2','бр. 1'),lead.replace('ка Пожеги','ка Чачку'),lead.replace('Саобраћај се одвија неометано.','')]:
            self.assertIsNone(u.road_safety_card(title,changed,url,NOW))
if __name__=='__main__': unittest.main()
