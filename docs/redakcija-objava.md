# TRAG 24: odobrenje i objava
Jedna odobrena redakcijska vest ima jedan ID i prikazuje se u dva prikaza: u redovnim vestima je sažetak, a u Analizama ceo redakcijski tekst. Nema kopiranja u postojeće RSS datoteke i nema izmene automatike na mrežama.

## Pre uključivanja
1. Potvrditi stvarne potpise postojeće baze i testirati migraciju u odvojenom okruženju. Zadržati zaključane kolone na postojećoj tabeli.
2. Povezati poseban produkcijski prijem: server označava samo nove stvarne vesti sa `publication_lane='live'`. Probne prijave ostaju `pilot`. Ne prebacivati prethodne zapise.
3. U produkcijskom panelu samo uredniku uvesti radnju „Odobri i objavi“, koja poziva `trag24_approve_and_publish`. Postojeće „Odobri u probi“ ne menjati i ne povezivati sa javnom objavom.
4. Proveriti da anonimni posetilac ne može čitati prijave i da javni servis vraća isključivo javne kolone. Pregledati naslov i tekst pre odobravanja: kontakt, privatna putanja slike, napomene i ime autora nisu deo automatske javne kopije.
5. U odvojenoj probi proveriti da probna, neodobrena i odbijena vest ne izlaze; da obe rubrike prikažu istu stvarnu odobrenu vest jednom, da upućivanje otvara njenu karticu i da nedostupnost redakcijskog izvora ne obori postojeće liste.
6. U panelu zasebno potvrditi fotografiju pre poziva sa `p_include_photo=true`. Deploy-ovati Edge funkciju `trag24-public-photo` bez provere JWT na ulazu, jer funkcija proverava u bazi da je fotografija javno odobrena. Funkcija na serveru učitava sačuvani kadar i vraća JPEG, ne otkriva privatni prilog, putanju ni potpisani link. Proveriti da je za probnu ili neodobrenu vest odgovor 404 i da obe rubrike prikazuju isti JPEG.
