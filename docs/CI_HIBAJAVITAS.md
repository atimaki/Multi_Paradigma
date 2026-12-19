# CI hibafeltárás és javítás igazolása

## Helyben ténylegesen előfordult hiba

- **Tünet:** az első API-integrációs futás `ValidationError` hibával állt meg, amikor a létrehozott rekordot válaszmodellel alakítottuk vissza.
- **Ok:** a Pydantic-kérés UTC-tigényes volt, de az SQLite a `DateTime` értékekből a tesztadatbázisban nem őrizte meg az időzóna-metaadatot. A megbízható kérésvalidációt egyválasz-modellel is újrahasználtuk.
- **Javítás:** a `ReservationResponse` válaszoldalon a mentett naïve időpontot explicit UTC-nek minősíti; a `ReservationCreate` továbbra is időzónával ellátott bemenetet követel. A tiszta szabály az ORM-ből érkező régi naïve értékeket is UTC-re normalizálja.
- **Ellenőrzés:** ugyanaz a teljes `python -m pytest` csomag az első futásnál
  `1 failed, 12 passed`, a javítás után a projekt akkori állapotában
  `15 passed`. A későbbi karbantartási regressziós tesztek után az aktuális
  eredmény `23 passed`.

## GitHub-bizonyíték

Az igazolás a telepítéshez nem használt `ci-red-green-proof` ágon készült,
ezért a hibás változat nem került Renderre.

1. A piros commithoz csak a válaszoldali `restore_database_timezone` validátor
   került törlésre; a tesztek változatlanok maradtak.
2. Az integrációs teszt az SQLite-ból visszaolvasott naïve időpontnál jelzett
   hibát, mert a válasz ismét időzónával rendelkező adatot követelt.
3. A javító commit ugyanazt a validátort állította vissza.
4. A zöld futás ugyanazt a teljes `python -m pytest` csomagot futtatta; tesztet
   nem hagytunk ki, és titkot nem adtunk a naplóhoz.

| Állapot | GitHub Actions URL | Eredmény |
|---|---|---|
| Hibás változat | https://github.com/atimaki/Multi_Paradigma/actions/runs/50543015183 | `failure`; a válaszidőzóna integrációs teszt hibát jelzett |
| Javított változat | https://github.com/atimaki/Multi_Paradigma/actions/runs/50543323010 | `success`; minden teszt sikeres, 23 passed |

A két URL nyilvános és közvetlenül megnyitható bizonyíték. A leadott `main` ág
megfelelő, javított állapotú; a hibás változat kizárólag a történeti
bizonyítási ágon marad meg.

