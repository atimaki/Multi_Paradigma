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

A `.github/workflows/tests.yml` Windows 3.11 környezetben `push` és `pull_request` eseményre telepíti a rögzített függőségeket és ugyanazt a `python -m pytest` csomagot futtatja. Az aktuális helyi, dokumentált ellenőrzés eredménye `21 passed`. A GitHubon elvégzendő kötelező „hibával piros, javítással zöld” futás adminisztrációját és bizonyítási formátumát a `docs/CI_HIBAJAVITAS.md` írja le; a futási URL-ek csak a valódi GitHub feltöltés után tölthetők ki, így ez a dokumentum nem állít hamis felhős eredményt.

## Felhős telepítés

Ez a rész az első telepítés kézikönyve. A példában az adatbázis neve `booking-db`,
a backend neve pedig a `render.yaml` szerint `booking-api`. Az alábbi lépéseket
ebben a sorrendben kell végrehajtani. A szögletes zárójeles részeket mindig a saját
Render- vagy Streamlit-értékkel kell helyettesíteni.

> **Ingyenes telepítés bankkártya nélkül:** a Render továbbra is kínál `Free`
> Web Service-t és `Free` PostgreSQL adatbázist, de a Blueprint létrehozási
> folyamata bankkártyaadatot kérhet, illetve fizetős alapértelmezett csomagot
> választhat. Ebben az esetben lépjen vissza, és hozza létre a backendet kézzel,
> a következő, 2. lépésben leírt módon. Ne adjon meg bankkártyaadatot és ne
> válasszon fizetős tervet. A jelen projekt `render.yaml` fájljában is
> `plan: free` szerepel, de a kézi, különálló Web Service létrehozása a biztos,
> bankkártya nélküli útvonal.

Az ingyenes korlátok és következmények:

- az ingyenes webszolgáltatás 15 perc bejövő kérés nélküli tétlenség után
  leáll, az első új kérésre körülbelül egy perc alatt indul újra;
- az ingyenes PostgreSQL 30 nap után lejár és munkaterületenként csak egy
  ingyenes példány lehet aktív;
- az ingyenes Web Service fájlrendszere ideiglenes, ezért az adatbázis nem lehet
  SQLite;
- ha nincs fizetési mód és elfogynak a havi keretek, a Render számlázás helyett
  a szolgáltatást felfüggesztheti, illetve az új buildet letilthatja;
- az ingyenes Web Service nem támogatja a Render Dashboard Shellt vagy
  SSH-hozzáférést; az inicializálást ezért helyi PowerShellből kell futtatni.

A Render hivatalos ingyenes csomagjainak leírása:
[Deploy for Free](https://render.com/docs/free) és
[Render Pricing](https://render.com/pricing).

### 1. Adatbázisadatok összegyűjtése a Render oldalán

1. Nyissa meg a böngészőben a [Render Dashboard](https://dashboard.render.com/)
   oldalt.
2. Válassza ki a korábban létrehozott `booking-db` PostgreSQL adatbázist.
3. Várja meg, amíg a példány állapota `Available`. `Creating`, `Updating` vagy
   hibás állapotban még ne konfigurálja a backendet.
4. Az adatbázis oldalán keresse meg és jegyezze fel, ideiglenesen egy helyi,
   titkos jegyzetbe:
   - az adatbázis-azonosítót, amely általában `dpg-...` kezdetű;
   - a PostgreSQL főverziót;
   - a régiót;
   - az `Internal Database URL` értékét;
   - az `External Database URL` értékét.

Ne töltse fel ezeket GitHubra, ne illessze be dokumentációba, és ne mutassa meg
képernyőmegosztásban. Mindkét URL tartalmazhat felhasználónevet, jelszót és
hoszt. A Renderen belül futó backendre az **Internal Database URL**, helyi
gépről végzett inicializálásra, mentésre vagy visszaállításra az
**External Database URL** szükséges.

SQLAlchemy kapcsolathoz az URL elejének `postgresql://` alakban kell kezdődnie.
Ha a Render `postgres://` kezdetű értéket mutat, csak az elejét írja át:

```text
postgres://felhasznalo:...    rossz/átírandó prefix
postgresql://felhasznalo:...  alkalmazáshoz használandó prefix
```

### 2. Render backend létrehozása

#### Ajánlott: bankkártya nélküli, kézi Web Service

1. A Render Dashboardon válassza a **New** → **Web Service** menüpontot.
   **Ne** válassza a Blueprint menüpontot, ha az bankkártya hozzáadását kéri.
2. Válassza a **Build and deploy from a Git repository** lehetőséget.
3. Kapcsolja hozzá a megfelelő GitHub-fiókot, ha a Render még nem fér hozzá.
4. Válassza ki ezt a repositoryt, majd kattintson a **Connect** gombra.
5. Töltse ki a szolgáltatás beállításait:

   | Mező | Várt érték |
   |---|---|
   | Name | `booking-api` |
   | Language / Runtime | `Python 3` |
   | Branch | a repository használt ága |
   | Region | ugyanaz, mint a `booking-db` régiója, lehetőleg `Frankfurt` |
   | Root Directory | üresen hagyható |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |

6. A **Instance Type / Compute Plan** listán válassza a `$0 / Free` csomagot.
   Ha nem lát `Free` lehetőséget, ne folytassa fizetős csomaggal.
7. A `$PORT` részt ne cserélje ki rögzített számra; azt a Render állítja be
   automatikusan.
8. A környezeti változókat még ne töltse ki ezen a képernyőn, ha a Render
   engedélyezi az üres első létrehozást. A következő lépésben az
   **Environment** menüben beállíthatók.
9. Válassza a **Create Web Service** vagy **Deploy Web Service** gombot.

#### Alternatíva: Blueprint csak akkor, ha bankkártya nélkül működik

1. Csak akkor használja a **New** → **Blueprint** menüt, ha a Render nem kér
   fizetési adatot.
2. Válassza ki a repositoryt és azt az ágat, amelyen a `render.yaml` található.
3. Ellenőrizze, hogy a szolgáltatás csomagja `Free`, és ne `Starter` vagy más
   fizetős terv.
4. A projekt `render.yaml` fájljában a backendnál most `plan: free` van
   megadva. Ha a Blueprint előnézetben mégis fizetős terv jelenik meg, törölje
   az előnézetben létrehozandó szolgáltatást, és használja az előző, kézi
   Web Service útvonalat.

### 3. Backend-kulcsok és kapcsolat beállítása a Renderen

1. Nyissa meg a Renderen a létrehozott `booking-api` szolgáltatást.
2. Válassza az **Environment** menüpontot.
3. Ellenőrizze, vagy szükség esetén adja hozzá az alábbi változókat:

   | Kulcs | Hova jön az érték? |
   |---|---|
   | `DATABASE_URL` | A `booking-db` **Internal Database URL** értéke, `postgresql://` prefixszel |
   | `MAINTENANCE_KEY` | Hosszú, véletlenszerű titkos kulcs; nincs előre meghatározott értéke |
   | `APP_ENV` | `production` |
   | `MAINTENANCE_MODE` | `false` |
   | `PYTHON_VERSION` | `3.11.9` |

4. `MAINTENANCE_KEY`-hez Windows PowerShellben, a helyi projektkönyvtárban
   futtassa:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

5. A kimenetet másolja a Render `MAINTENANCE_KEY` mezőjébe. Mentse el ugyanezt
   biztonságos helyen, mert ezt kell majd a helyi `.env` fájlba is beírni. A kulcs
   nem kerülhet a GitHub repositoryba.
6. Kattintson a Renderen a változók mentésére.
7. Nyissa meg a szolgáltatásnál a **Manual Deploy** → **Deploy latest commit**
   menüpontot.
8. A **Logs** fülön várja meg, amíg a folyamat sikeresen települt. A napló
   elején szerepeljen az `Using Python version 3.11.9`, a végén pedig az, hogy
   az Uvicorn fut.

#### Hibaelhárítás: a Render Python 3.14-et választ a 3.11.9 helyett

Ha a telepítési naplóban `Using Python version 3.14...` látható, a build
megbukhat a `pydantic-core` `maturin`/Cargo fordítása közben. A kézi Web
Service létrehozásakor a `render.yaml` környezeti változói nem feltétlenül
kerülnek át automatikusan.

1. Nyissa meg a Renderen a `booking-api` szolgáltatást.
2. Válassza az **Environment** menüpontot.
3. Adja hozzá vagy javítsa ki a következőt:

   ```dotenv
   PYTHON_VERSION=3.11.9
   ```

4. Mentse el a változót, és várja meg a Render automatikus újratelepítését, vagy
   válassza a **Manual Deploy** → **Deploy latest commit** menüpontot.
5. A projekt gyökerében lévő `.python-version` fájl ugyanezt a verziót rögzíti.
   A változót és ezt a fájlt is GitHubra kell feltölteni a következő
   commitban/pushban.
6. A következő deploy logjának elején ellenőrizze:

   ```text
   ==> Using Python version 3.11.9
   ```

   Ha továbbra is `3.14` látható, törölje vagy javítsa a másik verziómegadást
   a Render Environment oldalán, majd indítson **Clear build cache & deploy**
   műveletet.

### 4. Render backend ellenőrzése

1. A `booking-api` áttekintő oldalán másolja ki a szolgáltatás HTTPS-címét.
   Például:

   ```text
   https://booking-api-xxxx.onrender.com
   ```

2. Nyisson új böngészőfület, és fűzze hozzá:

   ```text
   /health
   ```

   Teljes példacím:

   ```text
   https://booking-api-xxxx.onrender.com/health
   ```

   Várt válasz:

   ```json
   {"status":"ok"}
   ```

3. Ha a Render ingyenes szolgáltatása aludt, az első megnyitás akár egy percig
   is tarthat. Várja meg a választ, és szükség esetén egyszer frissítse az oldalt.
4. Ellenőrizze a táblákhoz rendelt API-t:

   ```text
   https://booking-api-xxxx.onrender.com/reservations
   ```

   Első sikeres indulásnál az üres tömb is megfelelő:

   ```json
   []
   ```

### 5. Kezdeti mintaadatok betöltése

A [scripts/init_database.py](E:/C_Sharp/Multi_Paradigma/scripts/init_database.py)
skript hozza létre a táblákat és csak teljesen üres adatbázisba tölti a három
fiktív foglalást.

#### Futtatás helyi Windows PowerShellből — Free Web Service esetén kötelező

Az ingyenes Web Service nem nyit Render Shellt, és SSH-n keresztül sem érhető
el. Ezért a kezdőadatok betöltését a saját Windows gépéről kell indítani, az
adatbázis **External Database URL** címével.

1. Nyissa meg a **PowerShellt**, nem a Windows Parancssort.
2. Lépjen a projekt mappájába:

   ```powershell
   cd E:\C_Sharp\Multi_Paradigma
   ```

3. Hozzon létre és aktiváljon virtuális környezetet, ha még nincs:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

4. Telepítse a függőségeket:

   ```powershell
   python -m pip install -r requirements.txt
   ```

5. Ha nincs `.env` fájl, másolja le a mintát:

   ```powershell
   Copy-Item .env.example .env
   ```

6. Nyissa meg a projekt gyökerében lévő `.env` fájlt VS Code-ban.
7. Ideiglenesen írja át csak ezt a sort:

   ```dotenv
   DATABASE_URL=<a booking-db External Database URL-je>
   ```

   Ez most szándékosan **External Database URL**, nem a backendhez használt
   Internal URL, mert a helyi számítógép nem része a Render belső hálózatának.
8. Ugyanebben a PowerShell-ablakban futtassa:

   ```powershell
   python -m scripts.init_database
   ```

9. Várt eredmény:

   ```text
   Az adatbázis elkészült, három fiktív foglalás betöltve.
   ```

10. Ha azt kapja, hogy az adatbázis már tartalmaz foglalásokat, ne törölje az
    adatot, hanem ellenőrizze a következő API-címen a meglévő rekordokat:

    ```text
    https://booking-api-xxxx.onrender.com/reservations
    ```

11. A siker után indítson helyileg egy ellenőrzést:

   ```powershell
   python -c "from scripts.init_database import SEED; print('Várt minta rekordok:', len(SEED))"
   ```

12. Ha végzett, a helyi futtatáshoz állítsa vissza a `DATABASE_URL` értékét a
    kívánt helyi SQLite beállításra, hogy a tesztek vagy a helyi alkalmazás ne
    véletlenül a felhős adatbázist módosítsák:

    ```dotenv
    DATABASE_URL=sqlite:///./room_booking.db
    ```

### 6. Feltöltött adatok ellenőrzése

Nyissa meg böngészőben:

```text
https://booking-api-xxxx.onrender.com/reservations
```

Három foglalásnak kell megjelennie. Helyi PowerShellből ugyanez:

```powershell
curl.exe https://booking-api-xxxx.onrender.com/reservations
```

A statisztika ellenőrzése:

```powershell
curl.exe https://booking-api-xxxx.onrender.com/statistics
```

Ha üres választ vagy hibát kap:

1. ellenőrizze a Render `Logs` fület;
2. ellenőrizze, hogy a Render `DATABASE_URL` az Internal URL;
3. ellenőrizze, hogy a Render adatbázis `Available`;
4. ne futtassa újra a manuális csereparancsot — ez az ellenőrzés még az első
   telepítés része.

### 7. Streamlit Community Cloud beállítása

1. Nyissa meg böngészőben a
   [Streamlit Community Cloud](https://share.streamlit.io/) oldalt.
2. Jelentkezzen be, majd válassza a **Create app** vagy **New app** gombot.
3. Válassza ki:
   - a GitHub repositoryt;
   - a megfelelő branchet;
   - Main file pathként: `frontend/app.py`.
4. Telepítés előtt nyissa meg az alkalmazás **Advanced settings** részét, vagy
   telepítés után az alkalmazás **Settings → Secrets** menüjét.
5. A titkos mezőbe pontosan ezt a TOML-formátumú bejegyzést írja:

   ```toml
   BACKEND_URL = "https://booking-api-xxxx.onrender.com"
   ```

6. Cserélje ki a címet a saját Render backend HTTPS-címére. A cím végén ne
   legyen `/`.
7. Mentse a beállítást, majd telepítse vagy indítsa újra az alkalmazást.
8. A Streamlit alkalmazásba **ne** írjon `DATABASE_URL` értéket,
   Render API-kulcsot vagy adatbázisjelszót. A frontend kizárólag a
   `BACKEND_URL` segítségével hívja a FastAPI backendet.

### 8. Teljes rendszer ellenőrzése

1. Nyissa meg a Streamlit alkalmazás címét.
2. Várja meg, amíg a backend és a Streamlit elindulnak.
3. Ellenőrizze:
   - három foglalás látható;
   - a statisztika `3` foglalást mutat;
   - a tárgyalónkénti diagram tartalmaz adatot;
   - egy új, nem ütköző foglalás menthető.
4. Készítsen próbafoglalást a Streamlit űrlapon olyan időpontra, amely nem ütközik
   a mintaadatokkal.
5. Készítsen egy második, az előzővel ugyanarra a tárgyalóra és ugyanarra az
   időszakra eső próbafoglalást. Ennek ütközési hibaüzenetet kell adnia.
6. Ellenőrizze a Render `Logs` és a Streamlit naplóit, ha bármelyik művelet
   hibázik.

### 9. Karbantartási hozzáférés előkészítése a helyi gépen

Ez csak a későbbi, engedélyezett adatbáziscsere előkészítése. Az első
telepítésnél továbbra is csak ellenőrző módot szabad használni.

1. Helyi PowerShellben nyissa meg a projektet:

   ```powershell
   cd E:\C_Sharp\Multi_Paradigma
   .\venv\Scripts\Activate.ps1
   code .env
   ```

2. A VS Code-ban megnyílt projektgyökérbeli `.env` fájlba írja be:

   ```dotenv
   RENDER_API_KEY=<Render API-kulcs>
   RENDER_OWNER_ID=<Render workspace/owner azonosító>
   RENDER_REGION=frankfurt
   RENDER_POSTGRES_PLAN=free
   RENDER_POSTGRES_VERSION=17
   SOURCE_DATABASE_ID=<booking-db dpg-... azonosítója>
   RENDER_BACKEND_SERVICE_ID=<booking-api srv-... azonosítója>
   DATABASE_URL=<booking-db External Database URL-je>
   BACKEND_URL=<booking-api teljes HTTPS-címe>
   MAINTENANCE_KEY=<a Render backendben megadott azonos kulcs>
   ROTATION_APPROVED=false
   ROTATION_RESOURCE_CONFIRMATION=
   ROTATION_DELETE_OLD_ALLOWED=false
   SINGLE_INSTANCE_QUOTA=true
   VALIDATION_DATABASE_URL=
   ```

3. A `RENDER_BACKEND_SERVICE_ID` a backend Render-oldaláról olvasható le, és
   általában `srv-...` kezdetű. Az owner-azonosító a Render workspace/fiók
   erőforrásadatai között vagy a Render API válaszában található.
4. A Render API-kulcs létrehozása: **Account Settings** → **API Keys**. A kulcsot
   csak egyszer mutathatja meg a rendszer; helyezze biztonságosan a helyi `.env`
   fájlba.
5. Továbbra is aktivált PowerShell virtuális környezetben futtassa az egyszeri,
   nem roncsoló ellenőrzést:

   ```powershell
   python -m maintenance.main --once
   ```

6. A kimenet hibája esetén először az azonosítókat és az API-hozzáférést
   javítsa. A `--once` nem csereengedély, és nincs szükség a rotációs
   kapcsolók engedélyezésére.
7. Az adatbázis cseréjéhez szükséges tényleges `--rotate` futtatás részletes,
   kötelező előfeltételei a [docs/FELHOS_CSERE.md](E:/C_Sharp/Multi_Paradigma/docs/FELHOS_CSERE.md)
   fájlban találhatók. Most, az első bekötéskor azt a parancsot **ne futtassa**.

A Render ingyenes webszolgáltatás leállhat, indulási késleltetése lehet. A bemutatás előtt mindkét alkalmazást elő kell melegíteni. Az ingyenes PostgreSQL körülbelül 30 napos korlátját, az egypéldányos kvótát, régiót és jogosultságot csere előtt ellenőrizni kell.

> **Telepítési állapot:** a GitHub-tárhely nyilvános címe
> `https://github.com/atimaki/Multi_Paradigma`, a Render backend tényleges címe
> `https://booking-api-z8sf.onrender.com`, és annak `/health`, illetve
> `/reservations` végpontja működik. A backend adatbázis-újraindítás után is
> megtartotta a PostgreSQL rekordokat. A Streamlit alkalmazás URL-jét leadáskor
> az alkalmazás tényleges Community Cloud-címével kell kitölteni. A teljes 6.5
> felhős adatbáziscsere még külön, engedélyezett futást és a
> `docs/FELHOS_CSERE.md` bizonyítási naplóját igényli; a telepített alkalmazás
> puszta működése ezt nem helyettesíti.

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

Futási állapot: `maintenance/state/rotation.json`; mentések: `backups/<forrás-id>-<UTC-idő>.dump` és `.json` metaadat. A metaadat tartalmazza a létrehozási időt, a forrásazonosítót és a mentés SHA-256 értékét. A mentés független az adatbázistól és a backendre. A PostgreSQL időpontok a JSON-állapotban ISO-formátumban maradnak meg, és folytatáskor újra `datetime` értékké alakulnak. A létrehozás előtt a név és/vagy azonosító el van mentve; bizonytalan időtúllépés után a név alapján egyeztet, több találatnál leáll. Átmeneti hiba után a vezérlő a rögzített lépéstől folytatható, és kész erőforrás esetén nem duplikál. A teljes connection stringet nem írja az állapotfájlba: visszaállításhoz az External, backend-átállításhoz az Internal URL-t újra lekéri. Csak biztonságos olvasó műveleteket próbál újra automatikusan; bizonytalan adatbázislétrehozást azonnal leállít és név szerinti egyeztetésre hagy.

Sikertelen visszaállítás vagy átállás után a karbantartás aktív marad, a mentés és állapot megmarad. Az automatikus visszagörgetés nincs állítva; a dokumentált mentésből biztonságos kézi folytatás végezhető. A normál `start.py` nem cserél erőforrást, csak a vezérlő ellenőrző ütemezését indítja. Ha a forrás már elérhetetlen és nincs ellenőrzött mentés, a folyamat leáll; nem generál mintaadatot helyette.

## Tervezési döntések

1. **Félnyílt intervallumok.** Lehetne zárt intervallum is, de az egész napos tárgyalóhasználatnál a két szomszédos megbeszélés között gyakori az érintkezés. A `[start, end)` döntésből közvetlen követi egymást a 9:00–10:00 és 10:00–11:00 foglalás; a korlát, hogy másodperc felbontású adatnál sincs rugalmas buffer.
2. **Pontos mentés, nem újra-seedelt adat.** Lehetett volna alkalmazási JSON export is. A PostgreSQL custom dump előnyben részesíti a típusokat, sequence/azonosító állapotot és sémát; cserébe a `pg_dump`/`pg_restore` főverziónak egyeznie kell, és helyileg telepíteni kell őket.
3. **Tartós állapotgép és operator-guard.** Láncolható cserefüggvény helyett minden jelentős lépést külön állapot tart meg. Így a megszakítás vizsgálható, de több manuálisan jóváhagyott változó és titok szükséges; ez az automatizálható kényelmet tudatosan biztonságért adja fel.

## AI-használat és források

A projekt tervezéséhez, megvalósításához és teszteléséhez GitHub Copilot / MAI Code 2 készült felhasználásra. Az előállított kódot a szerzőnek bemutató előtt soronként át kell olvasnia; a tiszta szabályt, hibaválaszokat, adatútat és karbantartási állapotgépet helyi pytest-tel, valamint az API-val ellenőriztem. Külső alkalmazási adat vagy átvett üzleti kód nincs; a dokumentáció forrása a feladatleírás. A függőségek saját nyílt forráskódú licenceiket követik.

