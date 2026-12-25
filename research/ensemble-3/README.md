# TRAG 24 3.0 — istraživačka proba, NE proizvodnja

Cilj: za svaki parametar, na nivou lige, uporediti izvore na istim završenim utakmicama i istom vremenu prognoze; kombinovati proverene numeričke procene u sopstveni model očekivanih golova. Ne koristi kvote, ne daje savete za klađenje i ne objavljuje ništa, ne pokreće Make ili AI.

## Rezultati početnog poređenja (25.12.2026)

- Bundesliga i Ligue 1, 82 zajedničke utakmice sa potvrđenim rezultatom i prognozom pre starta: TRAG 46, Forepitch 46 pogođenih ishoda; jednaka mešavina 48. Ranijih 54 za izbor, poslednjih 28 za test: TRAG 17, Forepitch 15, mešavina 16; log loss 1.01873, 0.99515 i 0.99655. Nije potvrđena stabilna prednost mešavine.
- Na 49 zajedničkih utakmica za tri izvora: TRAG 26 (log loss .96826, Brier .57641), Forepitch 27 (.92673, .54958), Football Analytics 28 (.92803, .55153). Prosečna apsolutna greška očekivanih golova po ekipi TRAG .95551, Football Analytics .95578. Ovo je eksplorativni skup, ne dokaz izbora ili budućeg učinka.
- Prognoze za šuteve, šuteve u okvir, kornere, posed i kartone: nedostaje dozvoljena, istorijska i pre utakmice dostupna baza prognoza. Ne unositi izmišljene vrednosti.

## Izvori i dozvole

- Football-Data.org besplatni TRAG nalog i OpenFootball: rezultati/raspored, postojeći model 2.0; atribucija Football data provided by the Football-Data.org API.
- Forepitch, CC BY 4.0: https://github.com/forepitch/sports-forecasts-vs-results — samo istorijski javni podaci 1X2; atribucija https://forepitch.com/.
- Football Analytics, CC BY 4.0: https://footballanalytics.pro/en/data — istorijski 1X2 i očekivani golovi; buduće numeričke procene nisu u besplatnom feedu.
- KickoffPredict, CC BY 4.0: https://kickoffpredict.com/accuracy/ — javno dokumentovana arhiva, preuzimanje nije potvrđeno. Ne koristiti za klađenje.
- Ballileo: https://ballileo.com/en/terms — zabranjeno masovno automatizovano preuzimanje i predstavljanje njihovih prognoza kao svojih. Samo istraživanje javne metodologije, ne automatizovati bez dozvole.
- Opta: https://theanalyst.com/articles/power-rankings-your-club-ranked — metodologija, ne pretpostavljati dozvolu za automatski pristup.
- Za svaki novi izvor prvo verifikovati dozvolu, definiciju metrike, vreme objave, tačnu utakmicu i rezultat.

## Kako radi proba
- `sports_ensemble_research.py`: validira izvor i vreme, kontrola identičnih utakmica i ishoda, MAE za numeričke parametre, log loss za verovatnoće; na ranijem skupu bira izvor, na kasnijem proverava da je bolji od TRAG-a. Najmanje 100 zajedničkih mečeva u svakoj grupi; rezultati nisu automatsko odobrenje.
- Eksperimentalni regularizovani Poisson model može kombinovati numeričke pre-match parametre; podaci za učenje moraju biti odobreni i odvojeni od budućeg testa. Ne postoji fit sa stvarnim šutevima/kornersima dok se ne pribave dozvoljeni podaci. Potom izračunati verovatnoće ishoda i rezultata, uporediti na netaknutom testu sa 2.0; tek ako je poboljšanje stabilno, pripremiti kontrolisanu objavu.
- `python -m unittest -v` u ovom direktorijumu (Python, NumPy/SciPy za prototip fit): 10 testova, sintetički testovi provere logike, ne učinka realnog 3.0.
- Model 2.0 ostaje aktivan i ne menja se. Nema rasporeda, spoljne objave ili novih plaćenih poziva.
