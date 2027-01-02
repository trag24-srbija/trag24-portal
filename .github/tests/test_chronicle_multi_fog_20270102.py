import datetime as dt
import itertools
import unittest
import update_news as u

NOW=dt.datetime(2027,1,2,12,5,tzinfo=dt.timezone.utc)
ROWS = [['2.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 7.50', '• I A бр. 4, зона тунела Пржојна падина и Прогон, нема више магле и видљивост је нормална. • II Б бр. 397, Слатинска река – Штубик, привремена обустава саобраћаја, због радова на санацији пута, до 29.1.2027. г. Алтернативни путни правци за села Уровица и Вратна су преко државног пута II Б бр. 397 из правца Штубика и локалног пута Јабуковац – Дупљане веза са државним путем I Б бр. 35 Неготин – Брза Паланка. • II А бр. 191, на деоници Прибој – граница СРБ/БиХ (Увац), радови на хидродротехничким инсталацијама, до 31.5.2027. г, од 7 до 17 ч - уз наизменично пропуштање возила. • I А бр. 5, петља Врњачка Бања, ка Појатама, измењен режим саобраћаја због радова на јавној расвети до 2.1.2027.г. Татворена зауставна трака, у дужини од 100 м. • II А бр. 136, Богатић - Петловача, код места Дубље - обустава саобраћаја Због изградње брзе саобраћајнице, до 29.1.2027.г Алтернативни путни правац је преко II А бр. 136, Богатић - Мајур, а затим I Б бр. 26, Мајур - Петловача. • I Б бр. 27, Лазаревац – Даросава (Белановица), место Крушевица обустава саобраћаја због радова на санацији клизишта до 29.1.2027. г. Саобраћај преусмерен: II Б бр. 364 (Лазаревац – Белановица), даље на II Б бр. 365 (Белановица – Даросава). • На наплатним станицама на аутопутевима у Републици Србији нема задржавања возила.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/2-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-7-50'], ['2.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 6.05', 'I А бр. 2, у зони тунела Муњино брдо, Лаз и Трбушани магла се подигла и видљивост је нормална. I А бр. 4, у зони тунела Сарлах магла се подигла и видљивост је нормална.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/2-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-6-05'], ['2.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 3.10', '• I A бр. 2, зона тунела Трбушани - због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/2-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-3-10'], ['2.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 1.45', '• I A бр. 4, у зонама тунела Пржојна падина и Прогон - због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/2-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-1-45'], ['1.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 22.45', '• I A бр. 4, зона тунела Сарлах - због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река.', 'https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/1-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-22-45']]

class MultiLocationClearance(unittest.TestCase):
    def card(self,i,lead=None,link=None,now=NOW):
        t,b,l=ROWS[i]
        return u.road_safety_card(t,b if lead is None else lead,l if link is None else link,now)
    def test_real_official_bulletins(self):
        a,b=self.card(0),self.card(1)
        self.assertEqual(a['title'],'Putevi Srbije: Vidljivost normalizovana u zoni tunela Pržojna padina i Progon')
        self.assertEqual(b['title'],'Putevi Srbije: Vidljivost normalizovana kod tunela Munjino brdo, Laz, Trbušani i Sarlah')
        self.assertTrue(u.keep_road_safety(a,NOW))
        self.assertTrue(u.keep_road_safety(b,NOW))
    def test_every_order_and_independent_locations(self):
        cards=[self.card(i) for i in range(5)]
        expected={cards[0]['id'],cards[1]['id']}
        for order in itertools.permutations(cards):
            states={}
            for x in order:u.update_road_safety(states,x)
            self.assertEqual({x['id'] for x in states.values()},expected)
        states={}
        u.update_road_safety(states,cards[4])
        u.update_road_safety(states,cards[0])
        self.assertEqual(len(states),2)
        states={}
        u.update_road_safety(states,cards[3])
        u.update_road_safety(states,cards[1])
        self.assertEqual(len(states),2)
    def test_fail_closed(self):
        a,b=ROWS[0][1],ROWS[1][1]
        for x in [a.replace('нема више','има још'),a.replace('је нормална','није нормална'),a.replace('бр. 4','бр. 2'),a.replace('Прогон','други тунел'),a+' • У зони тунела Пржојна падина и Прогон смањена видљивост.',a+' • Сарлах, нема више магле.',a.replace('нема више магле и видљивост је нормална.','').replace('• II Б','• Нема више магле и видљивост је нормална. • II Б')]:
            self.assertIsNone(self.card(0,lead=x),x)
        for x in [b.replace('је нормална','није нормална',1),b.replace('бр. 2','бр. 1'),b.replace('Трбушани','други тунел'),b.split('. I А')[0]+'.',b+' • Прогон: смањена видљивост.',b.replace('магла се подигла','могуће да се магла подигла',1)]:
            self.assertIsNone(self.card(1,lead=x),x)
        self.assertIsNone(self.card(1,link='https://example.com/notice'))
        self.assertIsNone(self.card(1,now=NOW+dt.timedelta(days=2)))
if __name__=='__main__':unittest.main()
