"""Regression tests for verifiable local and morning Hronika coverage."""
import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,29,5,57,tzinfo=dt.timezone.utc)
BURL='https://www.blic.rs/vesti/beograd/dve-saobracajne-nezgode-u-beogradu-lekari-zbrinuli-povredjene-na-licu-mesta/lz0j0bn'
BH='Burna noć u Beogradu! Dve saobraćajne nezgode, lekari imali posla i sa velikim brojem alkoholisanih osoba'
BE='Dve saobraćajne nezgode dogodile su se tokom noći u Beogradu, a učesnici su zadobili lakše povrede, rečeno je Tanjugu u Hitnoj pomoći.'
RTS_D='https://www.rts.rs/vesti/hronika/6116663/odredjen-pritvor-predsedniku-opstinskog-veca-opstine-dimitrovgrad.html'
DH='Одређен притвор председнику Општинског већа општине Димитровград'
DE='Виши суд у Нишу одредио је до 30 дана притвор председнику Општинског већа општине Димитровград, осумњиченом за злоупотребу службеног положаја.'
VURL='https://013info.rs/pancevo/hronika/krivicna-prijava-protiv-vrscanina-u-stanu-zateceno-pasa/'
VH='Krivična prijava protiv Vrščanina: zatečeno više pasa'
VE='Pripadnici Ministarstva unutrašnjih poslova u Pančevu podneće krivičnu prijavu Osnovnom javnom tužilaštvu u Vršcu, zbog postojanja osnova sumnje da je izvršio krivična dela neovlašćeno bavljenje određenom delatnošću i ubijanje i zlostavljanje životinja.'
PURL='https://www.rts.rs/vesti/hronika/6116728/sudar-pecinci-povredjeni.html'
PH='Судар код Пећинаца, повређене особе'
PE='У Ургентни пријем Здравственог центра у Сремској Митровици довезено је више особа повређених у саобраћајној незгоди која се догодила код Пећинаца, сазнаје РТС.'
ROAD='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/example'
FOG_OLD='• I A бр. 4, зона тунела Сарлах - због појаве магле смањена видљивост.'
FOG_NEW='• I A бр. 4, зона тунела Сарлах, Пржојна падина и Прогон, нема више магле и видљивост је нормална.'
class Test(unittest.TestCase):
    def test_blic_daily(self):
        c=u.report_card('Blic',BH,BE,BURL,NOW,NOW)
        self.assertEqual(c['title'],u.OVERNIGHT_TITLE_BY_COUNT[2])
        self.assertTrue(u.keep_report(c,NOW))
        self.assertFalse(c['summary'])
    def test_blic_mismatch_or_unattributed(self):
        self.assertIsNone(u.report_card('Blic',BH,BE.replace('Dve','Tri'),BURL,NOW,NOW))
        self.assertIsNone(u.report_card('Blic',BH,BE.replace('rečeno je Tanjugu u Hitnoj pomoći','navode očevici'),BURL,NOW,NOW))
        self.assertIsNone(u.report_card('Blic',BH,BE+' Povređeno dete.',BURL,NOW,NOW))
    def test_blic_not_stale(self):
        self.assertIsNone(u.report_card('Blic',BH,BE,BURL,NOW-dt.timedelta(hours=25),NOW))
    def test_custody(self):
        c=u.public_case_card('RTS – Hronika', DH, DE, RTS_D,NOW,NOW)
        self.assertEqual(c['title'],'Dimitrovgrad: Sud odredio pritvor predsedniku opštinskog veća')
        self.assertTrue(u.keep_public_case(c,NOW))
    def test_custody_no_proposal_no_location_mismatch(self):
        self.assertIsNone(u.public_case_card('RTS – Hronika',DH,DE.replace('одредио','предложио'),RTS_D,NOW,NOW))
        self.assertIsNone(u.public_case_card('RTS – Hronika',DH,DE.replace('Димитровград','Бор'),RTS_D,NOW,NOW))
        self.assertIsNone(u.public_case_card('RTS – Hronika',DH,DE+' Povređeno dete.',RTS_D,NOW,NOW))
    def test_vrsac_future_procedural(self):
        c=u.public_case_card('013info – Hronika',VH,VE,VURL,NOW,NOW)
        self.assertEqual(c['title'],'Vršac: Policija najavila krivičnu prijavu u vezi sa slučajem držanja pasa')
        self.assertTrue(u.keep_public_case(c,NOW))
    def test_vrsac_no_human_abuse_evasion(self):
        self.assertIsNone(u.public_case_card('013info – Hronika',VH,VE+' Zlostavljanje deteta.',VURL,NOW,NOW))
        self.assertIsNone(u.public_case_card('013info – Hronika',VH,VE.replace('podneće','neće podneti'),VURL,NOW,NOW))
        self.assertIsNone(u.public_case_card('013info – Hronika',VH,VE.replace('Osnovnom javnom tužilaštvu u Vršcu','drugom organu'),VURL,NOW,NOW))
    def test_pecinci_neutral(self):
        c=u.report_card('RTS – Hronika',PH,PE,PURL,NOW,NOW)
        self.assertEqual(c['title'],u.PECINCI_TRAFFIC)
        self.assertTrue(u.keep_report(c,NOW))
        self.assertFalse(c['summary'])
    def test_pecinci_reject_wrong_place_or_victim_detail(self):
        self.assertIsNone(u.report_card('RTS – Hronika',PH,PE.replace('Пећинаца','Руме'),PURL,NOW,NOW))
        self.assertIsNone(u.report_card('RTS – Hronika',PH,PE+' Povređeno dete.',PURL,NOW,NOW))
        self.assertIsNone(u.report_card('RTS – Hronika',PH,PE,PURL,NOW-dt.timedelta(hours=25),NOW))
    def test_known_cluster_latest_only(self):
        old=u.road_safety_card('29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 3.20',FOG_OLD,ROAD+'-old',NOW)
        new=u.road_safety_card('29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 6.06',FOG_NEW,ROAD,NOW)
        self.assertIn('Sarlah',old['title'])
        self.assertIn('normalizovana',new['title'])
        states={}
        u.update_road_safety(states,new)
        u.update_road_safety(states,old)
        self.assertEqual(list(states.values()),[new])
        self.assertTrue(u.keep_road_safety(new,NOW))
    def test_no_fabricated_clear_or_unverified_host(self):
        self.assertIsNone(u.road_safety_card('29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 6.06',FOG_NEW.replace('Прогон','други тунел'),ROAD,NOW))
        self.assertIsNone(u.road_safety_card('29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 6.06',FOG_NEW,ROAD.replace('www.putevi-srbije.rs','unverified.example'),NOW))
    def test_stale_raw_only(self):
        x={'category':'Hronika','published_at':(NOW-dt.timedelta(days=10)).isoformat()}
        self.assertFalse(u.raw_chronicle_fresh(x,NOW))
        self.assertTrue(u.raw_chronicle_fresh(dict(x,category='Društvo'),NOW))
    def test_election_case_no_blame(self):
        c=u.public_case_card('RTS – Hronika','Тужилаштво у Новом Пазару формирало предмет због касног отварања бирачких места у три села','Основно јавно тужилаштво у Новом Пазару формирало је предмет поводом неблаговременог отварања три бирачка места током јучерашњих председничких избора.','https://www.rts.rs/vesti/hronika/6116534/ojt-novi-pazar-predsednicki-izbori-biracka-mesta.html',NOW,NOW)
        self.assertEqual(c['title'],'Novi Pazar: Tužilaštvo formiralo predmet povodom kašnjenja otvaranja biračkih mesta')
if __name__=='__main__':unittest.main()
