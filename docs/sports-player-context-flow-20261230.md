# TRAG 24 — pojedinačni igrači i tok utakmice (30.12.2026)

## Individualni kontekst
U `sportski-prognoze.json`, uz svaki tačno identifikovani meč, opcioni `player_context` beleži isključivo izvorno potvrđene pojedinačne pokazatelje i status postave, sa stvarnim vremenom provere pre kickoff. Igrači iz obe ekipe mogu imati golove/xG, asistencije/xA, šuteve, stvorene prilike, odbrambene i golmanske pokazatelje, minutažu, formu i dostupnost. Nepotpuni izvori ne predstavljaju kompletne ocene startnih 11. Podaci se ne koriste kao proizvoljni koeficijenti.

Primeri od 30.12: João Pedro 5/7 ligaških pobeda sa startom i 3/10 bez starta (mali uzorci, ne kauzalni efekat); Jackson 10 ligaških golova, Manzambi 8 ligaških asistencija, Wirtz 48 prilika iz otvorene igre i 3,6 očekivanih asistencija. Izvori: [Premier League, 28.12](https://www.premierleague.com/en/news/4809284/ten-key-questions-for-matchweek-18-fixtures-including-aston-villa-v-liverpool), [Liverpool FC, 29.12](https://www.liverpoolfc.com/en-us/news/the-opposition-lowdown-aston-villa). Igrači, klubovi i startni sastavi su nezavisne činjenice; ne pretpostavljati dostupnost.

Dnevnik učenja kopira samo vremenski validne činjenice pre meča pri upisu novog potvrđenog ishoda. Ne menja postojeće prognoze, istoriju ili težine i ne pripisuje uzročnost iz malog uzorka; kandidat mora proći prospektivno poređenje.

## Simulacija
Iz iste postojeće zajedničke raspodele konačnog rezultata, uz ravnomerno vreme pojedinačnih golova u 90 minuta, analitički se računa verovatnoća prvog gola, vođstva i nerešenog stanja u 15, 30, 45, 60, 75 i 90. minutu. Dixon-Coles korekcije četiri niska rezultata prenose se u parcijalno vreme binomnim raspoređivanjem; konačna raspodela je identična postojećem modelu. Statistika poluvremena je ilustrativna pretpostavka, a ne dokazana kalibracija vremenskog toka. Ovo NIJE simulacija konkretnih igrača, kartona, izmena, taktičkih događaja ili preciznog minuta gola; takav model zahteva dodatnu licenciranu, vremenski validnu bazu i testiranje. Nema dodatnog API-ja, troška ili promene glavne prognoze.

Testovi: `node scripts/test_sports_match_flow.cjs`, `node scripts/test_sports_uncertainty.cjs`, `python -m unittest discover -s scripts -p test_player_context.py`, `python -m unittest discover -s scripts -p test_sports_learning.py`. Postojeći dnevnik od 13 zapisa ostaje identičan.
