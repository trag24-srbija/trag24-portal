import datetime as dt
import unittest
import update_news as u

class FinanceProcedures(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime.now(dt.timezone.utc)
        self.source = 'RTS – Hronika'
        self.title = 'Хапшења због сумњи на прање новца у Спортском центру Врњачка Бања'
        self.lead = 'Руководилац Спортског центра Врњачка Бања и запослени задржани су по налогу ВЈТ у Краљеву у поступку због сумње на прање новца.'
        self.label = 'Vrnjačka Banja: Zadržavanje rukovodilaca sportskog centra zbog sumnje na finansijske nepravilnosti'
        self.url = 'https://www.rts.rs/vesti/hronika/1234567/test.html'
    def test_rts_cyrillic(self):
        self.assertEqual(u.public_case_title(self.source,self.title,self.lead),self.label)
    def test_b92_police(self):
        self.assertEqual(u.public_case_title('B92','Uhapšen direktor Sportskog centra Vrnjačka Banja','Direktoru Sportskog centra Vrnjačka Banja određeno je policijsko zadržavanje zbog sumnje na fiktivne ugovore.'),self.label)
    def test_nova_acronym(self):
        self.assertEqual(u.public_case_title('Nova.rs','Uhapšen direktor SC Vrnjačka Banja','Direktoru Sportskog centra Vrnjačka Banja određeno je policijsko zadržavanje zbog sumnje na fiktivne ugovore.'),self.label)
    def test_general_city_and_institution(self):
        self.assertEqual(u.public_case_title('RTS','Hapšenje direktora javnog preduzeća u Nišu','Direktoru javnog preduzeća u Nišu određeno je policijsko zadržavanje zbog sumnje na primanje mita.'),'Niš: Zadržavanje rukovodilaca javnog preduzeća zbog sumnje na finansijske nepravilnosti')
    def test_refuses_unknown_source(self):
        self.assertFalse(u.public_case_title('Nepoznat',self.title,self.lead))
    def test_no_authority(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead.replace('по налогу ВЈТ у Краљеву','')))
    def test_no_custody(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead.replace('задржани су','позвани су')))
    def test_no_suspicion(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead.replace('сумње на','')))
    def test_negation(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead.replace('задржани су','нису задржани')))
    def test_unconfirmed(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead+' Незванично.'))
    def test_children(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead+' Оштећено је дете.'))
    def test_different_place(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead.replace('Врњачка Бања','Ниш')))
    def test_different_institution(self):
        self.assertFalse(u.public_case_title(self.source,self.title,self.lead.replace('Спортског центра','јавне установе')))
    def test_not_crime_url(self):
        self.assertIsNone(u.public_case_card(self.source,self.title,self.lead,'https://example.org/fake',self.now,self.now))
    def test_expired(self):
        self.assertIsNone(u.public_case_card(self.source,self.title,self.lead,self.url,self.now-dt.timedelta(hours=49),self.now))
    def test_card_retention(self):
        card=u.public_case_card(self.source,self.title,self.lead,self.url,self.now,self.now)
        self.assertIsNotNone(card)
        self.assertTrue(u.keep_public_case(card,self.now))
        self.assertEqual(card['category'],'Hronika')
        self.assertEqual(card['summary'],'')
        self.assertEqual(card['title'],self.label)

if __name__=='__main__':
    unittest.main()
