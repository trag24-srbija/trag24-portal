# TRAG 24: direktna isporuka bez Make i AI kredita

Pilot bira najviše jedan svež servisni bilten Puteva Srbije po danu iz javnog izvora „Sve vesti“. Odbija druge izvore, stare vesti i generičke rubrike kao kriterijum; nema preuzimanja fotografija. Kartica TRAG 24 se crta lokalno bez AI-ja. Ne menja Story, Reels, programe, portal ili postojeći Make scenario. GitHub Actions na standardnom javnom runneru i Buffer Free API imaju svoja pravila i ograničenja; protok nema korak koji koristi Make ili plaćeni AI.

## Pre uključivanja
- Proveriti da ista Buffer organizacija ima povezana sva tri tačna kanala (Facebook strana, Instagram sa automatskim objavljivanjem, TikTok koji prihvata foto-objave), da odgovaraju planu i da direktna objava ne traži ručno potvrđivanje.
- Podesiti GitHub repository secret `TRAG24_BUFFER_FREE_KEY` (Buffer ključ sa dozvolama za čitanje kanala, slanje objava i assets:write). Ne kopirati u chat, kod ili log i ne brisati stari ključ koji koristi postojeća integracija.
- Podesiti nepoverljive GitHub variables: `TRAG24_BUFFER_ORG`, `TRAG24_BUFFER_FACEBOOK`, `TRAG24_BUFFER_INSTAGRAM`, `TRAG24_BUFFER_TIKTOK`. Potvrditi identitete sva tri kanala.
- Dok `TRAG24_FREE_SOCIAL_ENABLED` nije `1`, zakazani posao ne šalje ništa. Ručni workflow prikazuje izbor i pokreće lokalne testove, ali nikada ne objavljuje.
- Pri prelasku uskladiti stari Make scenario samo za redovne vesti da ne radi paralelno; ne menjati Story i Reels. Proveriti prvu stvarnu javnu objavu na svakoj mreži; prihvaćena objava u Bufferu nije dokaz izlaska na mreži.

Zakazani posao pokušava u redovnim terminima 08:11, 12:11, 16:11 i 20:11 (Beograd, GitHub može kasniti). Evidencija na posebnoj grani čuva izbor i statuse, ne ključeve ili ID-jeve povezanih naloga. Ako je prethodni ishod nepoznat, proveriti Buffer pre ručnog ponavljanja; automatika ne šalje ponovo. Ako nema prikladne sveže vesti, ne objavljuje ništa.
