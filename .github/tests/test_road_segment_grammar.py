"""Official segment grammar and latest-status regression."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import update_news as news

NOW = dt.datetime(2026, 12, 31, 19, 5, tzinfo=dt.timezone.utc)
TITLE_1825 = "31.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 19.25"
TITLE_1735 = "31.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 18.35"
BASE = "https://www.putevi-srbije.rs/index.php/sr/servisne-informacije-all/"
URL_1825 = BASE + "31-12-2026-servisne-informacije-19-25"
URL_1735 = BASE + "31-12-2026-servisne-informacije-18-35"
CLEAR = "• I А бр. 1, на деоници петља Ћуприја – петља Параћин, на км 359+500, у смеру ка Нишу (десна страна), код Параћина, нормализован саобраћај након саобраћајне незгоде."
RESTRICTED = "• Саобраћајна незгода: IА бр. 1, на деоници петља Ћуприја – петљаПараћин, на км 359+500 у смеру ка Нишу (десна страна), код Параћина, за саобраћај је затворена претицајна и зауставна саобраћајна трака, док се саобраћај одвија возном траком. Екипе су на терену. Јавност ће бити благовремено обавештена о нормализацији саобраћаја. Молимо учеснике у саобраћају да прилагоде брзину кретања условима на путу."
CLEAR_LABEL = "Putevi Srbije: Normalizovan saobraćaj posle nezgode na deonici Ćuprija–Paraćin"
RESTRICTED_LABEL = "Putevi Srbije: Ograničen saobraćaj zbog nezgode na deonici Ćuprija–Paraćin"


class RoadSegmentTest(unittest.TestCase):
    def test_official_typo_and_latest_state(self):
        earlier = news.road_safety_card(TITLE_1735, RESTRICTED, URL_1735, NOW)
        latest = news.road_safety_card(TITLE_1825, CLEAR, URL_1825, NOW)
        self.assertEqual(earlier["title"], RESTRICTED_LABEL)
        self.assertEqual(latest["title"], CLEAR_LABEL)
        self.assertEqual(latest["published_at"], "2026-12-31T18:25+00:00")
        self.assertEqual(earlier["published_at"], "2026-12-31T17:35+00:00")
        self.assertEqual(news.road_safety_key(earlier), news.road_safety_key(latest))
        self.assertTrue(news.keep_road_safety(latest, NOW))
        for order in ((earlier, latest), (latest, earlier)):
            with self.subTest(order=order):
                results = {}
                for card in order:
                    news.update_road_safety(results, card)
                self.assertEqual(list(results.values()), [latest])

    def test_existing_grammar_unchanged(self):
        self.assertEqual(news.road_accident_label(CLEAR.replace("на деоници ", "")), CLEAR_LABEL)
        old_lanes = RESTRICTED.replace("на деоници ", "").replace("петљаПараћин", "петља Параћин").replace("претицајна и зауставна саобраћајна", "возна и зауставна")
        self.assertEqual(news.road_accident_label(old_lanes), RESTRICTED_LABEL)

    def test_routine_uncertain_ambiguous_or_invalid_held(self):
        variants = [
            CLEAR.replace("нормализован", "није нормализован"),
            CLEAR.replace("нормализован", "наводно нормализован"),
            CLEAR.replace("саобраћајне незгоде", "радова"),
            CLEAR.replace("Ћуприја", "Параћин"),
            CLEAR.replace("петља Параћин", "петљапараћин"),
            RESTRICTED.replace("Саобраћајна незгода: ", ""),
            RESTRICTED.replace("затворена", "није затворена"),
            RESTRICTED.replace("затворена", "планирана обустава"),
            RESTRICTED.replace("Екипе су на терену", "У току су радови"),
            CLEAR + " • " + CLEAR.replace("Ћуприја", "Јагодина"),
            CLEAR.replace("I А бр. 1", "локални пут"),
            CLEAR + " Повређено дете.",
        ]
        for lead in variants:
            with self.subTest(lead=lead):
                self.assertIsNone(news.road_safety_card(TITLE_1825, lead, URL_1825, NOW))

    def test_domain_dates_and_retention_not_weakened(self):
        self.assertIsNone(news.road_safety_card(TITLE_1825, CLEAR, URL_1825.replace("www.putevi-srbije.rs", "example.com"), NOW))
        self.assertIsNone(news.road_safety_card(TITLE_1825, CLEAR, URL_1825 + "?q=1", NOW))
        self.assertIsNone(news.road_safety_card("01.01.2027. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 19.25", CLEAR, URL_1825, NOW))
        self.assertIsNone(news.road_safety_card("29.12.2026. СЕРВИСНЕ ИНФОРМАЦИЈЕ - 19.25", CLEAR, URL_1825, NOW))
        card = news.road_safety_card(TITLE_1825, CLEAR, URL_1825, NOW)
        self.assertFalse(news.keep_road_safety(dict(card, source="N1"), NOW))
        self.assertFalse(news.keep_road_safety(card, NOW + dt.timedelta(hours=25)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
