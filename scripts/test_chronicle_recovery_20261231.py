import datetime as dt
import unittest
import update_news as u

NOW=dt.datetime(2026,12,31,6,10,tzinfo=dt.timezone.utc)
DATE=NOW-dt.timedelta(hours=1)
ROAD='https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/31-12-2026-servisne-informacije-6-44'
TITLE='31.12.2026. SERVISNE INFORMACIJE - 6.44'

class RecoveryTests(unittest.TestCase):
    def test_road(self):
        for body, place in [
            ('• I А бр. 5, Прељина – Адрани - због појаве магле смањена видљивост на 100 m. Саветујемо учесницима у саобраћају максималан опрез. • I А бр. 2, зона тунела Муњино Брдо – нема више магле, видљивост нормална.', 'na deonici Preljina–Adrani'),
            ('• I А бр. 5, петља Ћићевац – петља Велика Дренова, због појаве магле смањена видљивост. Саветујемо учесницима у саобраћају максималан опрез.', 'na deonici Ćićevac–Velika Drenova'),
            ('• I A бр. 1, зона тунела Манајле - због појаве магле видљивост смањена. Саветујемо учесницима у саобраћају максималан опрез.', 'u zoni tunela Manajle')]:
            with self.subTest(place=place):
                a=u.road_safety_card(TITLE,body,ROAD,NOW)
                self.assertEqual(a['title'],'Putevi Srbije: Smanjena vidljivost zbog magle '+place)
                self.assertTrue(u.keep_road_safety(a,NOW))
    def test_road_clear_and_hold(self):
        a=u.road_safety_card(TITLE,'I A br. 1, zona tunela Manajle - nema više magle, vidljivost normalna.',ROAD,NOW)
        self.assertEqual(a['title'],'Putevi Srbije: Vidljivost normalizovana u zoni tunela Manajle')
        self.assertEqual(u.road_safety_key(a),'manajle-fog')
        for body in ['I A br. 1, zona tunela Manajle - moguća magla.', 'I A br. 1, zona tunela Manajle - zbog pojave magle vidljivost nije smanjena.', 'I A br. 1, zona tunela Drugi - zbog pojave magle vidljivost smanjena.']:
            self.assertIsNone(u.road_safety_card(TITLE,body,ROAD,NOW))
        self.assertIsNone(u.road_safety_card(TITLE,'I A br. 1, zona tunela Manajle - zbog pojave magle vidljivost smanjena.',ROAD.replace('www.putevi-srbije.rs','unknown.example'),NOW))
    def test_recovery(self):
        h='Potvrđena još jedna žrtva tragedije u Bariču; četvrtina od 4.200 pregledanih objekata neupotrebljiva'
        e='Potvrđena je 21. žrtva eksplozije u fabrici Prva iskra u Bariču. Zatvoren prihvatni centar na Beogradskom sajmu. Sve interventne službe nastaviće da rade na sanaciji nakon eksplozije i tokom praznika.'
        url='https://www.rts.rs/vesti/drustvo/6118664/potvrdjena-jos-jedna-zrtva-tragedije-u-baricu.html'
        a=u.public_case_card('RTS',h,e,url,DATE,NOW)
        self.assertEqual(a['title'],u.BARIC_RECOVERY_TITLE)
        self.assertTrue(u.keep_public_case(a,NOW))
        self.assertEqual(a['summary'],'')
        self.assertIsNone(u.public_case_card('RTS',h,e.replace('Zatvoren','Nije zatvoren'),url,DATE,NOW))
        self.assertIsNone(u.public_case_card('RTS',h,e.replace('Beogradskom sajmu','drugom mestu'),url,DATE,NOW))
    def test_procedure(self):
        h='Uhapšeno sedam osumnjičenih za nasilje 25. oktobra'
        e='Policija je na više lokacija u Beogradu uhapsila sedam osumnjičenih da su 25. oktobra u Borči fizički napali više osoba i naneli im teške telesne povrede.'
        url='https://www.rts.rs/vesti/hronika/6118638/hapsenje-borca.html'
        a=u.public_case_card('RTS',h,e,url,DATE,NOW)
        self.assertEqual(a['title'],u.BORCA_PROCEDURE_TITLE)
        self.assertTrue(u.keep_public_case(a,NOW))
        self.assertIsNone(u.public_case_card('RTS',h,e.replace('sedam','osam'),url,DATE,NOW))
        self.assertIsNone(u.public_case_card('RTS',h,e.replace('Borči','Zemunu'),url,DATE,NOW))
    def test_mup(self):
        h='Pucnjava u Crnogorskoj ulici; Dvojica muškaraca osumnjičena za pokušaj teškog ubistva'
        e='Beogradska policija uhapsila je dvojicu muškaraca zbog sumnje da su učestvovali u pokušaju teškog ubistva dvadesetpetogodišnjaka 19. decembra u Crnogorskoj ulici, saopštilo je danas Ministarstvo unutrašnjih poslova.'
        url='https://www.b92.net/info/hronika/298085/uhapsena-dvojica/vest'
        a=u.public_case_card('B92',h,e,url,DATE,NOW)
        self.assertEqual(a['title'],u.BELGRADE_ARREST_TITLE)
        self.assertTrue(u.keep_public_case(a,NOW))
        self.assertNotIn('Crnogorskoj',a['title'])
        self.assertIsNone(u.public_case_card('B92',h,e.replace('saopštilo je danas Ministarstvo unutrašnjih poslova','navode nezvanični izvori'),url,DATE,NOW))
if __name__=='__main__':unittest.main()
