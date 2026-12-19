# Felhős adatbáziscsere – végrehajtási és bizonyítási jegyzőkönyv

## Bemeneti adatok

Ezt a fájlt kizárólag az első tényleges, engedélyezett Render-futás utáni kitöltésre kell beírni.

- futás UTC kezdet:
- forrás `postgresId`:
- owner azon:
- Render backend service:
- terv, régió, PostgreSQL verzió:
- csere oka és engedélye:
- mentési fájl neve és SHA-256:
- új példány `postgresId`:
- tartalmi rekordok száma:
- API olvasás eredménye:
- próbaírás és törlés eredménye:
- futás vége:

## Előfeltételek

Ellenőrizni kell, hogy a Render-csomag kvótája engedi-e a két példányt. Ha nem, `SINGLE_INSTANCE_QUOTA=true`, egy elkülönített helyi PostgreSQL `VALIDATION_DATABASE_URL`-lel, egyező PostgreSQL főverzióval és `pg_dump`/`pg_restore` klienssel kell bizonyítani a mentés visszaállíthatóságát. Csak ez után és a konkrét forrásra szóló `ROTATION_DELETE_OLD_ALLOWED=true` engedéllyel törölhető a régi példány.

Ezeket engedélyezni kell:

```dotenv
ROTATION_APPROVED=true
ROTATION_RESOURCE_CONFIRMATION=<pontos forrás postgresId>
ROTATION_DELETE_OLD_ALLOWED=false
SINGLE_INSTANCE_QUOTA=true
```

Egy- vagy kétdatosbázisos kvóta szerint a `ROTATION_DELETE_OLD_ALLOWED` változó csak a forrás előzetes ellenőrzése után legyen `true`.

## Parancs

```powershell
python -m maintenance.main --rotate
```

A parancs kimenetét és a tisztított állapotfájlt mentsük ide. Ne illesszünk be connection stringet, API-kulcsot, jelszót vagy személyes adatot.

## Igazolás

Egyetlen futás állapotsora legyen:

1. aszinkron Render állapotlekérés és UTC lejárati döntés;
2. Render backend írászár és új deploy;
3. végső custom-format mentés;
4. szükség szerinti elkülönített próba-visszaállítás;
5. új példány létrehozása és rendelkezésre állás;
6. tartalmi és témaszabály szerinti visszaállítás;
7. `DATABASE_URL` átállítás és deploy;
8. adatot visszaadó végponttól visszakapott rekordazonosságok összehasonlítása;
9. hitelesített próbaírás;
10. írászár feloldása és `step=complete`.

Ha bármelyik pont sikertelen, az írászár maradjon aktív. A `backups/` és `maintenance/state/rotation.json` tartalmát meg kell őrizni; a parancs újraindítása a futás azonos nevű, már rögzített erőforrását egyezteti.

## Aktuális becsült állapot

A következő részek már elkészültek:

- az alkalmazás GitHub-tárhelye és felhős telepítése;
- az élő Render backend és a Render PostgreSQL adatbázis;
- működő Streamlit alkalmazás;
- a helyileg ellenőrzött mentési és állapotkezelési útvonal;
- a teljes helyi tesztcsomag: `21 passed`.

A 6.5 szakasz szerinti teljes, engedélyezett felhős adatbáziscsere még nem
történt meg. Ennek végrehajtásához szükséges a Render API-kulcs, az owner-, forrás-
és backendazonosító, egy egyező PostgreSQL főverziójú elkülönített
próbavisszaállítási cél, valamint a karbantartási engedélyek helyi, titokként kezelt
beállítása. Emiatt a fenti bemeneti mezők szándékosan nem tartalmaznak
szimulált eredményt; a valódi futás után kell kitölteni őket.

