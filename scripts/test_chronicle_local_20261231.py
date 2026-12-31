import datetime as dt
import unittest
import update_news as u
NOW=dt.datetime(2026,12,31,12,40,tzinfo=dt.timezone.utc)
DATE=NOW-dt.timedelta(hours=2)
CACAK='https://www.blic.rs/vesti/drustvo/auto-na-krovu-u-kanalu-pored-puta-saobracajka-na-ulazu-u-cacak/lrdnfln'
NIS='https://www.juznevesti.com/hronika/ojt-konacno-potvrdio-sef-u-policiji-i-dva-policajca-pod-istragom-u-slucaju-pozara-na-bedemu-niske-tvrdjave/'
class LocalRecovery(unittest.TestCase):
    def test_cacak(self):
        h='(Video) Auto na krovu u kanalu pored puta: Prava je sreća da niko nije povređen, saobraćajka na ulazu u Čačak'
        e='Na ulazu u Čačak jutros se dogodila saobraćajna nezgoda u kojoj, na sreću, niko nije povređen.'
        a=u.report_card('Blic',h,e,CACAK,DATE,NOW)
        self.assertEqual(a['title'],u.CACAK_ENTRANCE_TRAFFIC)
        self.assertTrue(u.keep_report(a,NOW))
        self.assertEqual(a['summary'],'')
        for wrong in [e.replace('Čačak','Kraljevo'),e.replace('se dogodila','se nije dogodila'),e+' Navodno.',e.replace('niko','dete')]:
            self.assertIsNone(u.report_card('Blic',h,wrong,CACAK,DATE,NOW))
        self.assertIsNone(u.report_card('Blic',h,e,CACAK.replace('www.blic.rs','example.com'),DATE,NOW))
    def test_nis(self):
        h='OJT konačno potvrdio: Šef u policiji i dva policajca pod istragom u slučaju požara na bedemu Niške tvrđave'
        e='Osnovno javno tužilaštvo u Nišu formiralo je predmet i vodi istragu nakon podnošenja krivične prijave protiv šefa u niškoj policiji V. B, kao i protiv dvojice njegovih kolega, a povodom paljenja bedema Niške tvrđave tokom SNS skupa u oktobru ove godine. Oni se terete za neprijavljivanje krivičnog dela i učinioca.'
        a=u.public_case_card('Južne vesti – Hronika',h,e,NIS,DATE,NOW)
        self.assertEqual(a['title'],u.NIS_FORTRESS_PROCEDURE)
        self.assertTrue(u.keep_public_case(a,NOW))
        self.assertEqual(a['summary'],'')
        self.assertNotIn('SNS',a['title'])
        for wrong in [e.replace('u Nišu','u Pirotu'),e.replace('formiralo je','nije formiralo'),e.replace('vodi istragu','ne vodi istragu'),e+' Nezvanično.',e.replace('paljenja bedema Niške tvrđave','drugog slučaja'), e+' Maloletnik.']:
            self.assertIsNone(u.public_case_card('Južne vesti – Hronika',h,wrong,NIS,DATE,NOW))
        self.assertIsNone(u.public_case_card('Južne vesti – Hronika',h,e,NIS,DATE-dt.timedelta(days=1),NOW))
        self.assertIsNone(u.public_case_card('Južne vesti – Hronika',h,e,NIS.replace('www.juznevesti.com','example.com'),DATE,NOW))
if __name__=='__main__':unittest.main()
