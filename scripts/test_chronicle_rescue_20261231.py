import datetime as dt
import hashlib
import unittest
import update_news as u

NOW = dt.datetime(2026,12,31,13,38,tzinfo=dt.timezone.utc)
DATE = NOW-dt.timedelta(minutes=40)
N1 = 'https://n1info.rs/vesti/uhapseno-dvoje-nislija-zbog-pozara-na-zlatiboru/'
BLIC = 'https://www.blic.rs/vesti/hronika/muskarac-58-upao-u-dunav-u-novom-sadu-izvucen-sa-brojnim-povredama/237nwkl'
H = 'Uhapšeno dvoje Nišlija zbog izazivanja požara u ugostiteljskom objektu na Zlatiboru'
E = 'Policija je uhapsila dve osobe iz Niša zbog sumnje da su izazvale požar u jednom ugostiteljskom objektu na Zlatiboru u kom nije bilo povređenih ali je'
RH = 'Muškarac upao u Dunav, rečna policija ga jedva izvukla! Drama u Novom Sadu: Sa brojnim povredama i u alkoholisanom stanju odmah prevezen u Urgentni'
RE = 'Muškarac (58) upao je danas u Dunav u Novom Sadu, nakon čega su ga pripadnici rečne policije izvukli iz vode. On je sa brojnim povredama prevezen u Urgentni centar Univerzitetskog kliničkog centra Vojvodine.'

class RescueProcedure(unittest.TestCase):
    def test_n1_short_and_full(self):
        for body in [E,E+' pričinjena velika materijalna šteta, saopšteno je.']:
            x=u.public_case_card('N1',H,body,N1,DATE,NOW)
            self.assertEqual(x['title'],u.ZLATIBOR_FIRE_PROCEDURE)
            self.assertEqual(x['summary'],'')
            self.assertEqual(x['id'],hashlib.sha256(N1.encode()).hexdigest()[:20])
            self.assertTrue(u.keep_public_case(x,NOW))
    def test_n1_reject(self):
        for body in [E.replace('je uhapsila','nije uhapsila'),E.replace('Zlatiboru','Užicu'),E.replace('nije bilo','bilo je'),E+' Navodno.',E+' Maloletnik.']:
            self.assertIsNone(u.public_case_card('N1',H,body,N1,DATE,NOW))
        self.assertIsNone(u.public_case_card('N1',H,E,N1,DATE-dt.timedelta(days=1),NOW))
        self.assertIsNone(u.public_case_card('N1',H,E,N1.replace('n1info.rs','example.com'),DATE,NOW))
    def test_rescue(self):
        x=u.report_card('Blic',RH,RE,BLIC,DATE,NOW)
        self.assertEqual(x['title'],u.NOVI_SAD_RIVER_RESCUE)
        self.assertEqual(x['summary'],'')
        self.assertTrue(u.keep_report(x,NOW))
        self.assertNotIn('58',x['title'])
    def test_rescue_reject(self):
        for body in [RE.replace('izvukli','nisu izvukli'), RE.replace('Novom Sadu','Beogradu'),RE.replace('(58)','(16)'),RE+' Navodno.',RE.replace('danas','prošle godine')]:
            self.assertIsNone(u.report_card('Blic',RH,body,BLIC,DATE,NOW))
        self.assertIsNone(u.report_card('Blic',RH,RE,BLIC.replace('www.blic.rs','example.com'),DATE,NOW))
        self.assertIsNone(u.report_card('Blic',RH,RE,BLIC,DATE-dt.timedelta(days=1),NOW))

if __name__=='__main__': unittest.main()
