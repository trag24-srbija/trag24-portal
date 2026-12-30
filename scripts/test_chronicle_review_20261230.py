import datetime as dt
import unittest
import hashlib
import update_news as u

NOW=dt.datetime(2026,12,30,9,37,tzinfo=dt.timezone.utc)
DATE=dt.datetime(2026,12,30,8,32,56,tzinfo=dt.timezone.utc)
URL='https://www.juznevesti.com/drustvo/komisija-vrhovnog-javnog-tuzilastva-ce-u-januaru-proveravati-predmete-viseg-tuzilastva-u-nisu/'
H='Komisija Vrhovnog javnog tužilaštva će u januaru proveravati predmete Višeg tužilaštva u Nišu'
E='Kako bi pratila i usmeravala rad javnih tužilaštava i nadzirala sprovođenje opštih obaveznih uputstava, Komisija Vrhovnog javnog tužilaštva, će u januaru pristupiti u Više javno tužilaštvo u Nišu radi vršenja uvida u predmete. U saopštenju objavljenom na sajtu Vrhovnog javnog tužilaštva, navodi se da će u niškom Tužilaštvu Komisija boraviti od 15. do 31. januara.'
class ReviewTest(unittest.TestCase):
    def test_attributed_future_audit(self):
        c=u.public_case_card('Južne vesti',H,E,URL,DATE,NOW)
        self.assertEqual(c['title'],u.NIS_REVIEW_TITLE)
        self.assertEqual(c['id'],hashlib.sha256(URL.encode()).hexdigest()[:20])
        self.assertEqual(c['category'],'Hronika')
        self.assertEqual(c['summary'],'')
        self.assertEqual(c['published_at'],DATE.isoformat(timespec='minutes'))
        self.assertTrue(u.keep_public_case(c,NOW))
        self.assertTrue(u.keep_report(c,NOW))
    def test_reject_different_place(self):
        self.assertIsNone(u.public_case_card('Južne vesti',H,E.replace('u Nišu','u Boru'),URL,DATE,NOW))
    def test_reject_lack_of_attribution(self):
        self.assertIsNone(u.public_case_card('Južne vesti',H,E.replace('U saopštenju objavljenom na sajtu Vrhovnog javnog tužilaštva','Prema komentaru'),URL,DATE,NOW))
    def test_reject_cancellation_uncertainty(self):
        for extra in [' Provera je odložena.',' Komisija neće pristupiti.',' Navodno je planirano.']:
            with self.subTest(extra=extra):
                self.assertIsNone(u.public_case_card('Južne vesti',H,E+extra,URL,DATE,NOW))
    def test_reject_sensitive_content(self):
        self.assertIsNone(u.public_case_card('Južne vesti',H,E+' Povređeno dete.',URL,DATE,NOW))
    def test_reject_wrong_host_and_date(self):
        self.assertIsNone(u.public_case_card('Južne vesti',H,E,URL.replace('www.juznevesti.com','unverified.example'),DATE,NOW))
        self.assertIsNone(u.public_case_card('Južne vesti',H,E,URL,NOW-dt.timedelta(hours=25),NOW))
        self.assertIsNone(u.public_case_card('Južne vesti',H,E,URL,NOW+dt.timedelta(minutes=1),NOW))
    def test_source_not_globally_added(self):
        self.assertNotIn('Južne vesti',u.PUBLIC_CASE_SOURCES)
        self.assertFalse(u.public_case_title('Južne vesti','Sud odredio pritvor','Sud odredio pritvor osumnjičenom.'))
if __name__=='__main__':unittest.main()
