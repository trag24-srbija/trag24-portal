# TRAG 24: odobrenje i objava
Jedna odobrena redakcijska vest ima jedan ID i prikazuje se u dva prikaza: u redovnim vestima je sažetak, a u Analizama ceo redakcijski tekst. Nema kopiranja u postojeće RSS datoteke i nema izmene automatike na mrežama.

## Pre uključivanja
1. Potvrditi stvarne potpise postojeće baze i testirati migraciju u odvojenom okruženju. Zadržati zaključane kolone na postojećoj tabeli.
2. Povezati poseban produkcijski prijem: server označava samo nove stvarne vesti sa `publication_lane='live'`. Probne prijave ostaju `pilot`. Ne prebacivati prethodne zapise.
3. U produkcijskom panelu samo uredniku uvesti radnju „Odobri i objavi“, koja poziva `trag24_approve_and_publish`. Postojeće „Odobri u probi“ ne menjati i ne povezivati sa javnom objavom.
4. Proveriti da anonimni posetilac ne može čitati prijave i da javni servis vraća isključivo javne kolone. Pregledati naslov i tekst pre odobravanja: kontakt, slike, napomene i ime autora nisu deo automatske javne kopije.
5. U odvojenoj probi proveriti da probna, neodobrena i odbijena vest ne izlaze; da obe rubrike prikažu istu stvarnu odobrenu vest jednom, da upućivanje otvara njenu karticu i da nedostupnost redakcijskog izvora ne obori postojeće liste.
6. Fotografija nije povezana ovom izmenom. U javnu kopiju kasnije ide samo kadar koji je urednik odobrio za objavu, nikada privatni prilog ili privatni potpisani link.
