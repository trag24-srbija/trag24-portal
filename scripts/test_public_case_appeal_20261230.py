"""A verified court-procedure update, never a finding of guilt."""
import datetime as dt
import unittest
from update_news import public_case_card, public_case_title, keep_public_case

TITLE='Uložena žalba na odbijanje određivanja pritvora za osumnjičene u slučaju gradnje na mestu hotela "Jugoslavija"'
LEAD=('Javni tužilac 3. OJT u Beogradu izjavio je žalbe protiv rešenja sudije za prethodni postupak kojima su odbijeni predlozi za određivanje pritvora prema osumnjičenima, zbog sumnje da su izvršili krivično delo građenje bez građevinske dozvole.')
LINK='https://www.b92.net/info/hronika/298027/ulozena-zalba-na-odbijanje-odredjivanja-pritvora-za-osumnjicene-u-slucaju-gradnje-na-mestu-hotela-jugoslavija/vest'
LABEL='Beograd: Tužilaštvo uložilo žalbu na odluku o pritvoru u predmetu gradnje kod hotela Jugoslavija'
NOW=dt.datetime(2026,12,30,18,0,tzinfo=dt.timezone.utc)

class AppealTests(unittest.TestCase):
    def test_confirmed_appeal(self):
        card=public_case_card('B92',TITLE,LEAD,LINK,NOW,NOW)
        self.assertEqual(card['id'],'857e05c45b636c12b2a8')
        self.assertEqual(card['title'],LABEL)
        self.assertEqual(card['summary'],'')
        self.assertTrue(keep_public_case(card,NOW))

    def test_named_case_and_completed_action(self):
        for h,e in ((TITLE.replace('Jugoslavija','Drugi hotel'),LEAD),
                    (TITLE,LEAD.replace('izjavio je žalbe','najavio je žalbe')),
                    (TITLE,LEAD.replace('odbijeni predlozi','prihvaćeni predlozi')),
                    (TITLE,LEAD.replace('u Beogradu','u Nišu')),
                    (TITLE,LEAD.replace('građenje bez građevinske dozvole','pranje novca')),
                    (TITLE,LEAD+' Žalbe su povučene.'),
                    (TITLE+'?',LEAD)):
            self.assertFalse(public_case_title('B92',h,e))

    def test_safety_and_source(self):
        for tail in (' Nezvanično.',' Maloletna osoba.',' Nasilje.',' Možda.'):
            self.assertFalse(public_case_title('B92',TITLE,LEAD+tail))
        self.assertFalse(public_case_title('Nova.rs',TITLE,LEAD))
        self.assertIsNone(public_case_card('B92',TITLE,LEAD,'https://example.com/info/hronika/298027/vest',NOW,NOW))
        self.assertIsNone(public_case_card('B92',TITLE,LEAD,LINK,NOW-dt.timedelta(days=3),NOW))
