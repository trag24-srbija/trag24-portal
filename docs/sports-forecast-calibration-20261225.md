# TRAG 24 model 2.0 — kalibracija 25.12.2026

**Procene su nesigurne i ne predstavljaju preporuke za klađenje.** Model je optimizovan za prediktivnu raspodelu rezultata, ne tako da naknadno namešta tačan rezultat ili namerno izbegava 1:1.

## Podaci i metod

- OpenFootball, CC0: https://github.com/openfootball/football.json — 25 datoteka pet domaćih liga (ENG, ESP, ITA, GER, FRA), sezone 2021/22 do 2025/26; 25 liga-sezona, korišćeni samo provereni završeni rezultati koji ispunjavaju uslove postojećeg modela. Datoteke 2024/25 ITA i 2025/26 FRA imaju nepotpune rezultate; rezultat koji nedostaje nije izmišljen. 6.752 podobna istorijska meča.
- Za svaku istorijsku utakmicu korišćeni su samo završeni mečevi prethodnih dana u odgovarajućoj ligi/sezoni; datum se koristi konzervativno bez rezultata iste dnevne grupe. Za trening 4.083 (2021/22–2023/24), odabir kandidata 1.332 (2024/25), nezavisni test 1.337 (2025/26). Kandidati: osnovni, optimizovane težine, prošireni model, obe varijante sa Dixon–Coles korekcijom. Izbor napravljen samo prema validacionom gubitku raspodele tačnog rezultata plus 0,5 gubitka raspodele ishoda. Ciljevi su log loss (niže je bolje) i pogodak; ne podešavati na testu.
- Nakon odabira dodatna provera 414 podobnih mečeva tekuće sezone 2026/27 iz Football-Data.org API-ja (atribucija https://www.football-data.org/). Ni jedna od tih utakmica nije korišćena za fit modela 2.0. Nema plaćenog paketa, kvota ni generativnih AI poziva.

## Rezultat

| Skup | Mečevi | Model | Pogodak ishoda | Tačan rezultat | Log loss ishoda | Log loss rezultata |
|---|---:|---|---:|---:|---:|---:|
| 2024/25 validacija | 1332 | Osnovni | 670 | 166 | 1.01918 | 2.96629 |
| 2024/25 validacija | 1332 | Model 2.0 | 695 | 165 | 0.99662 | 2.93356 |
| 2025/26 nezavisni test | 1337 | Osnovni | 670 | 152 | 1.02559 | 2.93808 |
| 2025/26 nezavisni test | 1337 | Model 2.0 | 688 | 157 | 1.00689 | 2.90791 |
| 2026/27 dodatna provera | 414 | Osnovni | 217 | 45 | 1.01357 | 3.12678 |
| 2026/27 dodatna provera | 414 | Model 2.0 | 220 | 47 | 0.99777 | 3.09510 |

Model 2.0 skromno poboljšava ukupni rezultat na dva vremenski izdvojena skupa; nije potvrđen veći broj tačnih pogodaka u Premijer ligi zasebno (2025/26: 39→36 tačnih i 150→149 ishoda; 2026/27: 14→13 i 48→45), iako su log loss i prosečna greška golova niži. Model nije garancija niti pouzdan izvor tačnog rezultata. Stara prognoza se čuva radi transparentnog poređenja; ne prepisivati prognoze posle početka meča. Model 2.0 nije kalibrisan za Ligu šampiona pa ona koristi osnovni model.

## Parametri

Osnovna kombinacija očekivanih golova: 8,6289% učinak domaćin/gost, 12,7945% poslednjih pet mečeva, 28,6083% prosek lige, 49,9682% sezonski prosek golova ekipa (napad/odbrana). Dodatna multiplikativna korekcija sa naučenim koeficijentima u `scripts/sports_forecast.py`: početni pomak, domaći/strani teren, Elo razlika (početni 1500, K20, domaći pomak 60), razlika bodova po utakmici, odmor u istom takmičenju, prethodni susret u istoj sezoni. Korekcija raspodele niskih rezultata rho=-0,0283646983. Koeficijenti nisu procentualni uticaji; zajedno deluju na izračunate stope golova. Povrede, timski sastavi, izjave, taktika i vreme nisu numerički fitovani jer nedostaje istorijski standardizovan i pouzdan skup. Ne izmišljati njihov uticaj. 

Svih pet aktivnih najava 25.12. ostaju sa tačnim modalnim rezultatom 1:1; očekivani golovi i verovatnoće ishoda su promenjene na osnovu novih parametara. Ne forsirati raznolikost. Model 2.0 ima zasebnu oznaku; skladišni format TRAG-24-1.0 ostaje kompatibilan. 
