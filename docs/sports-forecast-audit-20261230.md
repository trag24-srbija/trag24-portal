# Revizija TRAG 24 prognoza — 30.12.2026

## Evidencija promašaja (ne menjati objavljenu istoriju)
Šest zvanično završenih utakmica od 27.12: 0/6 tačan rezultat, 1/6 u tri prikazana rezultata, 1/6 ishod. Juče 0/3 za sva tri merila.

| Meč | Glavni ishod | Prognoza | Stvarno | Poznat signal pre meča i poslemeč objašnjenje |
|---|---:|---:|---:|---|
| Hull–Leeds | 42,3% domaćin | 1:0 | 0:5 | Izostanci Hala, povratnici Lidsa, 5,70 protivničkog xG u prethodna tri domaća meča bez primljenog gola. Rani penal i realizacija povećali su razliku. |
| Tottenham–Brighton | 47,1% gost | 0:1 | 1:1 | Povratak Marmousha, povrede/izostanci u odbrani Brajtona; pad intenziteta, propuštene prilike. Model je već davao 1:1 kao najverovatniji pojedinačni rezultat (12,9%). |
| Everton–Man City | 49,9% gost | 1:2 | 0:0 | Četiri promene sastava Sitija i golmana, organizovana odbrana Evertona, neiskorišćene prilike. |
| Coventry–Chelsea | 45,2% gost | 1:1 | 1:3 | Mogući povratak važnog napadača bio poznat, početni sastav nije zabeležen pre meča; het-trik. |
| Crystal Palace–Arsenal | 60,7% gost | 1:2 | 1:1 | Poznata slabija gostujuća realizacija, promene sastava, kasno izjednačenje. |
| Man United–Nottingham | 40,7% gost | 1:1 | 2:0 | Poznat napadački potencijal domaćina i izostanak Wooda; prekid, realizacija i sprečen gol gosta. |

Izvori i detalji su u `sportski-prognoze-osvrti.json`. Izostanci i postave su proverljiv kontekst; iz šest mečeva ne može se izvesti kauzalni koeficijent. Pet od šest vodećih ishoda imalo je ispod 50%; sva tri jučerašnja. Najnoviji podatak za jučerašnje ekipe nije bio zastareo u odnosu na prethodni ligaški meč. Glavni slabosti: preuska lista rezultata jednog ishoda, slaba prednost favorita, nedostatak strukturiranih podataka o stvarnom xG, šutevima, sastavima, kvalitetu izostanaka i odmoru kroz sva takmičenja. Poslemeč događaji nisu ulaz budućih prognoza osim kao historijski podaci.

## Ponovljiv istorijski test
OpenFootball CC0, 25 datoteka pet liga, 2021/22–2025/26. Samo ishodi ranijih UTC dana; iste provere podobnosti kao produkcija. 4.003 trening, 1.313 validacija, 1.322 ponovljeni istorijski test. Test nije nova nezavisna prospektivna provera: sezona 2025/26 ranije je korišćena za ocenu modela. Kandidati: smanjeni ka proseku iterativni napad/odbrana korigovani za protivnika i teren (70 dana poluživot) i vremenski ponderisani proseci golova. Konveksne nenegativne težine naučene na treningu, odabir po score log loss + 0,5 outcome log loss na validaciji. Težine oba nova parametra su 0; kandidat nije bolji, ne aktivirati.

Na 1.322 meča:
- 1/X/2 pogodak 51,4%; vodeći ishod ispod 50%: 324/745 (43,5%); >=50%: 355/577 (61,5%).
- Pojedinačni najverovatniji rezultat svih ishoda 157/1.322 (11,9%); usklađen samo sa vodećim ishodom 131/1.322 (9,9%).
- Tri najverovatnija rezultata svih ishoda 415/1.322 (31,4%); tri rezultata iz vodećeg ishoda 390/1.322 (29,5%).
- Premijer liga, 302 meča: 48,7% ishoda; slab favorit 73/176 (41,5%), ostali 74/126 (58,7%).

Ovo je poređenje tačno definisanih pravila prikaza, NE obećanje da će učinak budućih utakmica biti isti. Uvedeno vidljivo upozorenje ispod 50% i odvojena tri rezultata svih ishoda; glavni predlog, tri iz vodećeg 1/X/2 i istorija ostaju nepromenjeni. U poslednjih 75 min upozorenje ako nema evidentiranog potvrđenog sastava sa vremenski odgovarajućim izvorom. Ne izmišljati brojčani uticaj sastava/povreda; prikupljati podatke i testirati ih prospektivno. Nema novih troškova.

## Kontrolne sume ulaznih datoteka
Izvor: https://github.com/openfootball/football.json; datoteke `YYYY-YY/{en,es,it,de,fr}.1.json`.
- 2021-de.1.json: `f1b9901cffb6b073f389e730213b5f8efe6a9a73b2f86058794f2d0f1dcc54dc`
- 2021-en.1.json: `fbdfd426fa18fa2f8630b77de87c082734da495ac4668d6d72f29f76b73b9564`
- 2021-es.1.json: `7beb67dd49d7132bf9f7baea540342439b97ed4a7b21ffb90d3231a402c54d02`
- 2021-fr.1.json: `8abb493061d32faaf413c403b440c043723d9743a9e69d6472bf5410e2d4e039`
- 2021-it.1.json: `a3e94b23cac768e4191e99312f4d48471c4000c5c2fe766b0325cee935754061`
- 2022-de.1.json: `b0c052dc75836dfc6b0d3781d35b828851db7377c9f6ccb39643dbbe1964f3bd`
- 2022-en.1.json: `8d09f0f9846981626cdfec48903e1f21e7c79aabe6f92535c9e092e8e79b808b`
- 2022-es.1.json: `0204c66c919c2cd5cc3d1ba26be4f68592e4e173843162a9e6755182ccf83778`
- 2022-fr.1.json: `6301ac1ba1fa0f5b72345759711beac3b3be3c989725cc1c6ef9307ffef692c7`
- 2022-it.1.json: `d775fdd375af6998233fbfcd5b33d176cb9d016a981682626c5ce2f95b0c2f88`
- 2023-de.1.json: `d104edde48a5e254545eac3d3ed379a09801e1ebcef5c6480e28bc36fcfa202d`
- 2023-en.1.json: `03e13eafbf78dfe00d7e89dd3bf6643986eb6e8fd86c7664aeb8c5bc0bed88d0`
- 2023-es.1.json: `e4c1e1a958f224ba3c815c898982ab495b9577315cc58ee7a5e7b532960f738b`
- 2023-fr.1.json: `fa328cecf4c12232ac77a5d477059eebe16b68b3712ec87800b89efda8ddfb70`
- 2023-it.1.json: `47734fc8d2ec34c5529ca814c97d1c86ecddc4a2c8095506d9b12f29cb283308`
- 2024-de.1.json: `f473d6595e6c29ebedc08b09177aed6a6b2ff0fa8378b82f51dea469139f44c3`
- 2024-en.1.json: `c3d18f552d83382cd4b6b21127adbbfe38e7f8618ddc979fb5404f2df07d0a75`
- 2024-es.1.json: `3434ca36516f4d348271d38e03162600b9f2e0c8ed468b742f283b7d68d07b33`
- 2024-fr.1.json: `90e9974afe6597452622387ad218f6b0011a5f91f1b426f05152f5b9c105e355`
- 2024-it.1.json: `7d9bb936de3ccaeec54d57371512a58a5eeb21277e7d5f0882911a834d22b659`
- 2025-de.1.json: `17d0999db6281e6365823acdbce41a4f01dd469eac63e1f897e4e47c02906672`
- 2025-en.1.json: `d6070bdf731546ccf97767f062e8af4bd26dd309dee69f6092025bf9c78f43c1`
- 2025-es.1.json: `b40397d8e62c640138548d57a1a9f76150549213d2a07fcbbb90ed0eabc6ccea`
- 2025-fr.1.json: `3e9403445dd96f4bb7f740de22d4ea7e3ea7d640777a12eab621ae4d4dbf3bc7`
- 2025-it.1.json: `28f7773dea86345aeb0cbb4aff2f90231033f7ed855219e70fdd1cf45d4d7e7f`

