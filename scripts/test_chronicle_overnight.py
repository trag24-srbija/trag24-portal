"""Aggregate emergency-service reports, not injury details."""
import unittest,datetime as dt
import update_news as u
NOW=dt.datetime(2026,12,26,17,tzinfo=dt.timezone.utc)
URL='https://www.b92.net/info/hronika/296852/cetiri-osobe-povredjene-u-dve-saobracajne-nezgode-u-beogradu/vest'
H='Hitna pomoć: Četiri osobe povređene u dve saobraćajne nezgode'
E='Četiri osobe povređene su u dve odvojene saobraćajne nezgode, koje su se tokom noći dogodile u Beogradu, rečeno je danas Tanjugu iz Hitne pomoći ističući da nema stradalih.'
class Tests(unittest.TestCase):
    def card(self,h=H,e=E,url=URL,source='B92'):return u.report_card(source,h,e,url,NOW,NOW)
    def test_count_not_casualties(self):
        c=self.card()
        self.assertEqual(c['title'],'Beograd: Hitna pomoć – dve saobraćajne nezgode tokom noći')
        self.assertFalse(c['summary'])
        self.assertTrue(u.keep_report(c,NOW))
    def test_mismatch(self):
        self.assertIsNone(self.card(e=E.replace('dve odvojene','tri odvojene')))
    def test_nonincident_count(self):
        self.assertIsNone(self.card(h='Hitna pomoć: Četiri osobe povređene u saobraćajnim nezgodama'))
    def test_minors_or_fatal(self):
        self.assertIsNone(self.card(e=E+' Povređeno dete.'))
        self.assertIsNone(self.card(e=E.replace('nema stradalih','ima stradalih')))
    def test_no_authority(self):
        self.assertIsNone(self.card(e=E.replace('rečeno je danas Tanjugu iz Hitne pomoći','navode očevici')))
    def test_location_or_time_mismatch(self):
        self.assertIsNone(self.card(e=E.replace('u Beogradu','u drugom gradu')))
        self.assertIsNone(self.card(e=E.replace('tokom noći','pre mesec dana')))
    def test_denial(self):
        self.assertIsNone(self.card(e=E.replace('dogodile','nisu dogodile')))
    def test_unverified_host(self):
        self.assertIsNone(self.card(url=URL.replace('www.b92.net','unverified.example')))
    def test_different_incident_count(self):
        c=self.card(h='Hitna pomoć: Tri saobraćajne nezgode tokom noći',e='Tri saobraćajne nezgode koje su se tokom noći dogodile u Beogradu, saopšteno je iz Hitne pomoći.')
        self.assertEqual(c['title'],'Beograd: Hitna pomoć – tri saobraćajne nezgode tokom noći')
if __name__=='__main__':unittest.main()
