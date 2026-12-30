import datetime as dt
import hashlib
import unittest
import update_news as u

NOW=dt.datetime(2026,12,30,11,40,tzinfo=dt.timezone.utc)
HEAD='30.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 12.25'
URL='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/30-12-2026-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-12-25'
LEAD='• Нема више магле и видљивост је нормална, на следећим државним путевима: - I А бр. 1, петља Баточина – петља Појате, - I А бр. 1, петља Грделица – ГП СРБ/РСМ, као и у зони тунела Манајле, - I А бр. 4, петља Трупале – ГП СРБ/БУГ, као и у зони тунела Сарлах, - I А бр. 1, на деоници петља Трупале – петља Грделица, - I А бр. 2, у зони тунела Муњино Брдо и Лаз.'
class FogClearanceTest(unittest.TestCase):
    def test_five_routes_real_bulletin(self):
        c=u.road_safety_card(HEAD,LEAD,URL,NOW)
        self.assertEqual(c['title'],'Putevi Srbije: Vidljivost normalizovana na navedenim deonicama A1, A2 i A4')
        self.assertEqual(c['published_at'],'2026-12-30T11:25+00:00')
        self.assertEqual(c['id'],hashlib.sha256(URL.encode()).hexdigest()[:20])
        self.assertEqual(c['summary'],'')
        self.assertTrue(u.keep_road_safety(c,NOW))
    def test_invalid_source(self):
        self.assertIsNone(u.road_safety_card(HEAD,LEAD,'https://example.com/false',NOW))
    def test_not_clearance(self):
        for x in (LEAD.replace('је нормална','није нормална'),LEAD.replace('Нема више','Могућа појава'),LEAD+' • На другом путу магла.'):
            self.assertIsNone(u.road_safety_card(HEAD,x,URL,NOW))
    def test_changed_or_missing_location(self):
        self.assertIsNone(u.road_safety_card(HEAD,LEAD.replace('Муњино Брдо','Банцарево'),URL,NOW))
        self.assertIsNone(u.road_safety_card(HEAD,LEAD.split(', - I А бр. 2')[0]+'.',URL,NOW))
    def test_future_and_old(self):
        self.assertIsNone(u.road_safety_card(HEAD,LEAD,URL,NOW-dt.timedelta(hours=1)))
        self.assertIsNone(u.road_safety_card(HEAD,LEAD,URL,NOW+dt.timedelta(days=2)))
    def test_title_and_location_dashes(self):
        c=u.road_safety_card(HEAD,LEAD.replace(' – ',' - '),URL,NOW)
        self.assertIn('A1, A2 i A4',c['title'])
if __name__=='__main__':unittest.main()
