# Tárgyaló-foglaló

Multi-paradigmás Python beadandó, amely tárgyalók félnyílt, `UTC` időintervallumú foglalásait kezeli. A rendszer megakadályozza az azonos tárgyalóra eső átfedéseket, és külön, újraindítható vezérlővel támogatja a Render PostgreSQL példány tervezett cseréjét.

## Fő komponensek és adatút

- `frontend/app.py`: külön indítható Streamlit alkalmazás, felhasználói űrlap, szűrés és oszlopdiagram.
- `frontend/api_client.py`: időkorlátos HTTP-kliens, értelmezhető hálózati és HTTP-hibakezeléssel.
- `backend/main.py`: FastAPI végpontok és alkalmazásindítás.
- `backend/services.py`: `ReservationService`, amely koordinálja az alkalmazási szabályt és az adatbázist.
- `backend/rules.py`: mellékhatásmentes ütközési és statisztikai függvények.
- `backend/database.py`, `backend/models.py`: SQLAlchemy motor, tranzakció és saját `Reservation` modell.
- `maintenance/`: APScheduler-ütemező, aszinkron Render API kliens, `pg_dump`/`pg_restore`, tartós állapot és eljárásrend.

Egy követhető műveleti adatút: a Streamlit űrlap → `POST /reservations` → `ReservationService.create()` → `has_reservation_conflict()` → SQLAlchemy `INSERT/COMMIT` → Pydantic válasz → Streamlit visszajelzés. A frontend nem nyit adatbázis-kapcsolatot.

## Feldolgozási szabály

Két időszak átfedi egymást, ha `start_a < end_b` és `start_b < end_a`. A foglalások `[kezdet, vég)` félnyílt intervallumok, ezért az egyik foglalás pontos végpontján közvetlenül indulhat a következő. A bemenet két érvényes, időzónával rendelkező végpont; hibás tartományt a Pydantic és a tiszta szabály is elutasít. A rendszer csak azonos tárgyaló foglalásait hasonlítja össze. Nem optimalizál termeket, és nincs végtelenül ismétlődő foglalás.

Példa: `Aqua`, 9:00–10:00 után egy 10:00–11:00 foglalás megengedett; egy 9:30–10:30 foglalás `409 Conflict` státuszt kap.

## Paradigmák

- **Procedurális:** `RotationController.rotate()` és `main()` követhető lépésekre bontja az előfeltétel-, mentési, létrehozási, visszaállítási, átállási és ellenőrzési munkafolyamatot.
- **Funkcionális:** az `intervals_overlap()`, `has_reservation_conflict()` és `summarize_reservations()` tiszta függvények. Azonos bemenetből azonos eredményt adnak, a bemenetet nem módosítják, és nincs bennük I/O.
- **Objektumorientált:** a `ReservationService` érdemi alkalmazási koordinációt végez, a `RenderProvider` pedig a szolgáltatói műveleteket, időkorlátot és újrapróbálkozást egységbe foglalja.

## Követelmények és helyi telepítés

Tesztelt Python: **3.11.x** (Windows 11). Az összes könyvtár verziója a `requirements.txt`-ben rögzített. PostgreSQL mentéshez és visszaállításhoz a használni kívánt `pg_dump` és `pg_restore` kliens verziójának egyeznie kell a választott PostgreSQL főverziójával; azokat telepítés után a `PATH`-ba kell helyezni. Az alkalmazás helyi bemutató- és tesztüzemben SQLite-ot használ.

```powershell
cd E:\C_Sharp\Multi_Paradigma
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m scripts.init_database
python -m pytest
```

Három folyamat külön terminálban:

```powershell
uvicorn backend.main:app --reload
streamlit run frontend/app.py
python -m maintenance.main
```

A teljes helyi rendszer indítása és leállítása:

```powershell
python start.py
# Leállítás: Ctrl+C
```

A `start.py` normál környezetben a Streamlit, FastAPI és karbantartó folyamatot külön indítja, majd megszünteti őket. Önmagában nem törölhet és nem cserélhet adatbázist.

## Konfiguráció

Másolja le az `.env.example` fájlt `.env` néven. A `.env`, `venv`, futási naplók, állapot és mentések nem kerülnek Gitbe. A felhőben az értékeket a Streamlit és Render titokkezelőjében kell beállítani, fájlba csomagolt kulcs helyett.

Alkalmazás:

| Változó | Jelentés |
|---|---|
| `DATABASE_URL` | SQLAlchemy kapcsolat |
| `BACKEND_URL` | A Streamlit által használt telepített FastAPI URL |
| `APP_ENV` | Környezet neve |
| `MAINTENANCE_KEY` | Hosszú, véletlen kulcs a rejtett próbaírás-végponthoz |
| `MAINTENANCE_MODE` | `true` esetén a normál alkalmazási írás le van tiltva |

Karbantartáshoz a Render-hatókörben szükséges `RENDER_API_KEY`, owner, adatbázis- és backend-azonosító is külön változó; lásd `.env.example`. A kulcs nem kerül naplóba, API-válaszba, README-be vagy frontend konfigurációba.

## API

| Metódus és útvonal | Leírás |
|---|---|
| `GET /reservations` | Foglalások, opcionális `room` szűrővel |
| `POST /reservations` | Validált foglalás, ütközés esetén `409` |
| `GET /reservations/{reservation_id}` | Egy foglalás, hiány esetén `404` |
| `GET /statistics` | Rekordszám, összes óra, tárgyaló szerinti szám |
| `GET /health` | Infrastruktúra állapot |

`/internal/maintenance/probe` nincs a nyilvános OpenAPI dokumentációban, kötelező `X-Maintenance-Key` fejlécet vár, és a normál írászár alatt is csak ideiglenes próbaír és törlés engedélyezett rajta.

## Adatforrás és inicializálás

Minden kezdeti adat fiktív, személyes adatot nem tartalmaz. A forrás a `scripts/init_database.py`; a szkript csak teljesen üres adatbázisba tölt három foglalást. A `data/seed.sql` referenciaként ugyanezt az adathalmazt tartalmazza. Felhasználói adat csak a Streamlit űrlapon vagy saját API-kéréssel keletkezik.

## Tesztelés és CI

```powershell
python -m pytest
```

A `tests/` legalább egy paraméterezett, kis, rögzített adatokkal dolgozó szabálytesztet, karbantartási döntési eseteket, hibás mentésellenőrzést, megszakított létrehozás utóállapotát és külön, valódi FastAPI→szolgáltatás→SQLAlchemy integrációs tesztet tartalmaz. A tesztfutás önálló memóriabeli SQLite adatbázist hoz létre, nem használ titkot, nem módosít felhőerőforrást.

A `.github/workflows/tests.yml` Windows 3.11 környezetben `push` és `pull_request` eseményre telepíti a rögzített függőségeket és ugyanazt a `python -m pytest` csomagot futtatja. Az aktuális helyi, dokumentált ellenőrzés eredménye `15 passed`. A GitHubon elvégzendő kötelező „hibával piros, javítással zöld” futás adminisztrációját és bizonyítási formátumát a `docs/CI_HIBAJAVITAS.md` írja le; a futási URL-ek csak a valódi GitHub feltöltés után tölthetők ki, így ez a dokumentum nem állít hamis felhős eredményt.

## Felhős telepítés

### Render backend

1. Hozza létre a Render PostgreSQL példányt, és mentse az erőforrás-azonosítót.
2. Importálja a projektet a `render.yaml` Blueprinttel vagy hozzon létre Python Web Service-t.
3. Build: `pip install -r requirements.txt`.
4. Start: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`.
5. Állítsa be a tartós `DATABASE_URL` és véletlen `MAINTENANCE_KEY` értékeket.
6. Az adatbázis nem lehet Render ideiglenes fájlrendszeren lévő SQLite.

### Streamlit Community Cloud

1. App fájl: `frontend/app.py`.
2. Titokként vagy környezeti változóként állítsa a `BACKEND_URL`-t a Render HTTPS-címre.
3. A Streamlit csak az API-t hívja; a `DATABASE_URL` és Render API-kulcs ne legyen itt.

A Render ingyenes webszolgáltatás leállhat, indulási késleltetése lehet. A bemutatás előtt mindkét alkalmazást elő kell melegíteni. Az ingyenes PostgreSQL körülbelül 30 napos korlátját, az egypéldányos kvótát, régiót és jogosultságot csere előtt ellenőrizni kell.

> **Telepítési állapot:** az alkalmazás és karbantartó kód helyben ellenőrzött, de valódi Render/Streamlit URL, fiókhozzáférés, Render API-kulcs és GitHub-tároló nélkül jogszerűen nem telepíthető és a valódi felhős csere sem futtatható. A közzététel és a 6.5 szakasz igazoló naplójának generálása a `docs/FELHOS_CSERE.md` végén felsorolt művelet; eredményt nélküli mezőt a projekt nem talál ki.

## Automatizált adatbázis-karbantartás

Egyszeri ellenőrzés:

```powershell
python -m maintenance.main --once
```

Ütemezett ellenőrzés:

```powershell
python -m maintenance.main
```

Előre jóváhagyott csere:

```powershell
python -m maintenance.main --rotate
```

Csak akkor induljon, ha `ROTATION_APPROVED=true`, a `ROTATION_RESOURCE_CONFIRMATION` pontosan a forrásazonosító, a backend/owner azonosító helyes, és a mentési könyvtár tartós. A vizsgálat aszinkron `httpx.AsyncClient` hívással lekérdezi a Render-erőforrás állapotát és UTC-ben hasonlítja össze a lejáratot a beállított küszöbbel. Átmeneti 429/5xx és időtúllépés korlátozottan újrapróbálható; 401/403/404/422 esetén leáll, és soha nem vált fizetős csomagra.

A sorrend:

1. erőforrás, jogosultság és kvóta előfeltétel;
2. a Render backend `MAINTENANCE_MODE=true` újratelepítése és alkalmazási írászár;
3. `pg_dump --format=custom` végső mentés, időpont és forrásazonosító metaadat;
4. egyetlen példányos kvótánál helyi próba-visszaállítás, tartalmi és szabályellenőrzés, majd csak `ROTATION_DELETE_OLD_ALLOWED=true` mellett régi példány törlése és törlés-ellenőrzés;
5. megadott `ownerId`, plan, region és PostgreSQL-verzió mellett új Render példány létrehozása; időkorlátos állapotvárakozás;
6. `pg_restore`, pontos rekord-, adattípus- és szabályeredmény-ellenőrzés;
7. csak `DATABASE_URL` frissítése, backend deploy;
8. a visszaállított adatot adó API-végpont tartalmi összehasonlítása és hitelesített próbaírás;
9. tartós aktív azonosító rögzítése és az írászár feloldása.

Futási állapot: `maintenance/state/rotation.json`; mentések: `backups/<forrás-id>-<UTC-idő>.dump` és `.json` metaadat. A mentés független az adatbázistól és a backendre. A létrehozás előtt a név és/vagy azonosító el van mentve; bizonytalan időtúllépés után a név alapján egyeztet, több találatnál leáll. Átmeneti hiba után a vezérlő a rögzített lépéstől folytatható, és kész erőforrás esetén nem duplikál.

Sikertelen visszaállítás vagy átállás után a karbantartás aktív marad, a mentés és állapot megmarad. Az automatikus visszagörgetés nincs állítva; a dokumentált mentésből biztonságos kézi folytatás végezhető. A normál `start.py` nem cserél erőforrást, csak a vezérlő ellenőrző ütemezését indítja. Ha a forrás már elérhetetlen és nincs ellenőrzött mentés, a folyamat leáll; nem generál mintaadatot helyette.

## Tervezési döntések

1. **Félnyílt intervallumok.** Lehetne zárt intervallum is, de az egész napos tárgyalóhasználatnál a két szomszédos megbeszélés között gyakori az érintkezés. A `[start, end)` döntésből közvetlen követi egymást a 9:00–10:00 és 10:00–11:00 foglalás; a korlát, hogy másodperc felbontású adatnál sincs rugalmas buffer.
2. **Pontos mentés, nem újra-seedelt adat.** Lehetett volna alkalmazási JSON export is. A PostgreSQL custom dump előnyben részesíti a típusokat, sequence/azonosító állapotot és sémát; cserébe a `pg_dump`/`pg_restore` főverziónak egyeznie kell, és helyileg telepíteni kell őket.
3. **Tartós állapotgép és operator-guard.** Láncolható cserefüggvény helyett minden jelentős lépést külön állapot tart meg. Így a megszakítás vizsgálható, de több manuálisan jóváhagyott változó és titok szükséges; ez az automatizálható kényelmet tudatosan biztonságért adja fel.

## AI-használat és források

A projekt tervezéséhez, megvalósításához és teszteléséhez GitHub Copilot / MAI Code 2 készült felhasználásra. Az előállított kódot a szerzőnek bemutató előtt soronként át kell olvasnia; a tiszta szabályt, hibaválaszokat, adatútat és karbantartási állapotgépet helyi pytest-tel, valamint az API-val ellenőriztem. Külső alkalmazási adat vagy átvett üzleti kód nincs; a dokumentáció forrása a feladatleírás. A függőségek saját nyílt forráskódú licenceiket követik.

