# CI hibafeltárás és javítás igazolása

## Helyben ténylegesen előfordult hiba

- **Tünet:** az első API-integrációs futás `ValidationError` hibával állt meg, amikor a létrehozott rekordot válaszmodellel alakítottuk vissza.
- **Ok:** a Pydantic-kérés UTC-tigényes volt, de az SQLite a `DateTime` értékekből a tesztadatbázisban nem őrizte meg az időzóna-metaadatot. A megbízható kérésvalidációt egyválasz-modellel is újrahasználtuk.
- **Javítás:** a `ReservationResponse` válaszoldalon a mentett naïve időpontot explicit UTC-nek minősíti; a `ReservationCreate` továbbra is időzónával ellátott bemenetet követel. A tiszta szabály az ORM-ből érkező régi naïve értékeket is UTC-re normalizálja.
- **Ellenőrzés:** ugyanaz a teljes `python -m pytest` csomag az első futásnál
  `1 failed, 12 passed`, a javítás után a projekt akkori állapotában
  `15 passed`. A későbbi karbantartási regressziós tesztek után az aktuális
  eredmény `21 passed`.

## Kötelező GitHub-bizonyíték létrehozása

A leadott GitHub-tárolóval az alábbi lépéseket kell egy erre kijelölt, telepítéshez nem használt ágon elvégezni. A hibás változatot nem szabad Renderre telepíteni:

1. Törölje ideiglenesen csak a válaszoldali `restore_database_timezone` validátort.
2. Töltse fel a commitot a kijelölt ágra, és várja meg a piros `Tests / pytest` futást.
3. Mentse el a futás teljes GitHub Actions URL-jét az alábbi „sikertelen” mezőbe.
4. Állítsa vissza a validátort, tegye közzé a javítást, és várja meg a zöld futást.
5. Mentse el a zöld URL-t, és ne hagyja ki vagy módosítsa a sikert kiváltó tesztet.
6. A nyers naplóban ne jelenjen meg titok; a repository secrets maradjanak GitHubon.

| Állapot | GitHub Actions URL | Eredmény |
|---|---|---|
| Hibás változat | **GitHub-feltöltés után kitöltendő; jelenleg nincs fiktív URL** | a 3.1 hibát jelző integrációs teszt sikertelen |
| Javított változat | **GitHub-feltöltés után kitöltendő; jelenleg nincs fiktív URL** | minden teszt sikeres |

Az ezeknél korábbi helyi futás eredménye bizonyítható a csomagban, de GitHub Actions eredménynek nem minősül. A leadáskor kizárólag a ténylegesen létrejött GitHub URL-ek kerülhetnek a táblázatba.

