import datetime as dt
import hashlib
import unittest
import update_news as u
NOW=dt.datetime(2027,1,2,6,10,tzinfo=dt.timezone.utc)
ROAD_TITLE='2.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 3.10'
ROAD_LEAD='• I A бр. 2, зона тунела Трбушани - због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез при вожњи и да прилагоде брзину кретања због појаве магле која смањује видљивост на путевима, а поготово на деоницама које се простиру дуж речних токова, котлина, клисура као и на путним објектима преко река.'
ROAD_URL='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/2-1-2027-%D1%81%D0%B5%D1%80%D0%B2%D0%B8%D1%81%D0%BD%D0%B5-%D0%B8%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%86%D0%B8%D1%98%D0%B5-3-10'
TITLE='U Beogradu dve saobraćajne nesreće u toku noći, jedna osoba lakše povređena'
LEAD='U Beogradu su se tokom noći dogodile dve saobraćajne nezgode, u kojima je jedna osoba lakše povređena, rečeno je Tanjugu u Hitnoj pomoći.'
URL='https://www.telegraf.rs/vesti/beograd/4462172-u-beogradu-dve-saobracajne-nesrece-u-toku-noci-jedna-osoba-lakse-povredjena'
DATE=dt.datetime.fromisoformat('2027-01-02T06:35:25+01:00')

class MorningReports(unittest.TestCase):
    def road(self, lead=ROAD_LEAD, url=ROAD_URL):
        return u.road_safety_card(ROAD_TITLE,lead,url,NOW)
    def report(self, title=TITLE, lead=LEAD, url=URL, date=DATE):
        return u.report_card('Telegraf',title,lead,url,date,NOW)
    def test_real_tunnel_warning(self):
        c=self.road()
        self.assertEqual(c['title'],'Putevi Srbije: Smanjena vidljivost zbog magle u zoni tunela Trbušani')
        self.assertTrue(u.keep_road_safety(c,NOW))
        self.assertEqual(c['id'],hashlib.sha256(ROAD_URL.encode()).hexdigest()[:20])
    def test_tunnel_clearance(self):
        c=self.road()
        d=u.road_safety_card('2.1.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 6.00','I A br. 2, zona tunela Trbušani - nema više magle i vidljivost je normalna.',ROAD_URL.rsplit('-',2)[0]+'-6-00',NOW)
        self.assertEqual(d['title'],'Putevi Srbije: Vidljivost normalizovana u zoni tunela Trbušani')
        self.assertEqual(u.road_safety_key(c),u.road_safety_key(d))
        items={};u.update_road_safety(items,c);u.update_road_safety(items,d)
        self.assertEqual(list(items.values()),[d])
    def test_tunnel_rejects_contradictions_and_untrusted_host(self):
        for lead in [ROAD_LEAD.replace('смањена','није смањена'),ROAD_LEAD.replace('бр. 2','бр. 1'),ROAD_LEAD.replace('Трбушани','Други'),ROAD_LEAD.replace('појаве магле','могуће појаве магле')]:
            self.assertIsNone(self.road(lead))
        self.assertIsNone(self.road(url='https://example.org/notice'))
    def test_real_telegraf_aggregate(self):
        c=self.report()
        self.assertEqual(c['title'],'Beograd: Hitna pomoć – dve saobraćajne nezgode tokom noći')
        self.assertFalse(c['summary'])
        self.assertTrue(u.keep_report(c,NOW))
    def test_telegraf_rejects_unverified_or_sensitive(self):
        for lead in [LEAD.replace('dve saobraćajne','tri saobraćajne'),LEAD.replace('u Hitnoj pomoći','svedocima'),LEAD.replace('tokom noći','pre mesec dana'),LEAD.replace('U Beogradu','U Novom Sadu'),LEAD.replace('dogodile','nisu dogodile'),LEAD+' Povređeno dete.',LEAD+' Ima poginulih.']:
            self.assertIsNone(self.report(lead=lead))
        self.assertIsNone(self.report(url=URL.replace('www.telegraf.rs','example.org')))
        self.assertIsNone(self.report(date=DATE-dt.timedelta(days=1)))
    def test_telegraf_local_path_does_not_expand_other_reports(self):
        self.assertIsNone(self.report(title='Požar u Beogradu',lead='U Beogradu izbio požar u stanu, vatrogasci su ugasili požar.'))
        c=self.report();c['title']='Beograd: Izveštaj o požaru'
        self.assertFalse(u.keep_report(c,NOW))
if __name__=='__main__':unittest.main()
