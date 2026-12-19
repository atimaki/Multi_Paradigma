# Felhős adatbáziscsere – végrehajtási és bizonyítási jegyzőkönyv

## Bemeneti adatok

Ez a dokumentum az első tényleges, engedélyezett Render-futás titkoktól
megtisztított igazolása.

- futás UTC kezdete: `2026-12-19T16:39:39Z` (első engedélyezett kísérlet)
- forrás `postgresId`: `dpg-dchdukifngtc73cgj05g-a`
- owner azon: `tea-dchdt0q9lscs73c1jlfg`
- Render backend service: `srv-dcim187avr4c73cfat6g`
- terv, régió, PostgreSQL verzió: `free`, `frankfurt`, PostgreSQL `18`
- csere oka és engedélye: tervezett 6.5 felhős cserepróba, kifejezett felhasználói engedéllyel
- mentési fájl neve:
  `dpg-dchdukifngtc73cgj05g-a-20261219T164214Z.dump`
- mentési SHA-256:
  `42c3bfc19609c4e05235f240890ae2f07a9890122ac61d5612d500af9fa4dfef`
- új példány `postgresId`: `dpg-dcjb7qks728c73d1556g-a`
- tartalmi rekordok száma: forrás `4`, visszaállított `4`, API-válasz `4`
- API olvasás eredménye: `GET /reservations` `200`, az eredeti azonosítók és rekordtartalom egyezett
- próbaírás és törlés eredménye: `writable`, ideiglenes azonosító `5`, az alkalmazási rekordtörlés sikeres
- futás UTC vége: `2026-12-19T16:55:47Z`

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

## Aktuális állapot

A következő részek már elkészültek:

- az alkalmazás GitHub-tárhelye és felhős telepítése;
- az élő Render backend és a Render PostgreSQL adatbázis;
- működő Streamlit alkalmazás;
- a helyileg ellenőrzött mentési és állapotkezelési útvonal;
- a teljes helyi tesztcsomag: `24 passed`.

A 6.5 szakasz szerinti teljes, engedélyezett felhős adatbáziscsere megtörtént.
Az alábbi események ugyanazon tartós állapotfájlból, új erőforrás duplikálása
nélkül következtek:

1. a Render forrás állapotának aszinkron lekérése és a tervezett engedély ellenőrzése;
2. a backend `MAINTENANCE_MODE=true` írászáras újratelepítése;
3. végső `pg_dump --format=custom` mentés és SHA-256 készítése;
4. a mentés helyi PostgreSQL 18.7 validációs célra történő visszaállítása és tartalmi ellenőrzése;
5. a régi Free példány engedélyezett törlése és a `404` törlési ellenőrzés;
6. egy új Free, frankfurti PostgreSQL 18 példány létrehozása;
7. a Render `available` állapot után az első SSL-megszakadás biztonságos kezelése;
8. az új példány IP-listájának javítása, majd a tényleges SQL-kapcsolat előírás szerinti várakozása;
9. a dump visszaállítása és a forrás 4 rekordjával való teljes tartalmi egyezés ellenőrzése;
10. a backend `DATABASE_URL` átállítása és sikeres deploy;
11. `GET /reservations` `200`, négy azonos rekord;
12. hitelesített próbaírás és törlés `probe_id=5`;
13. `MAINTENANCE_MODE=false` deploy és `step=complete`;
14. az ideiglenes külső IP-hozzáférés visszazárása, miközben a backend az Internal
    kapcsolatcímet használja.

Az első API-kísérlet során a Render deploy-végpont elutasította a korábbi
boolean `clearCache` értéket. A javítás a dokumentált `"do_not_clear"` értékre
történt. Az új adatbázis kezdeti üres IP-listájából eredő SSL-megszakadást a
vezérlő biztonságosan leállva naplózta, majd ugyanazt a célazonosítót használva,
tényleges SQL-kapcsolati várakozás és IP-lista-javítás után folytatta. Minden
hibafolyam során megmaradt a dump, a forrás-snapshot és a backend írászára; új
adatbázis nem jött létre duplikáltan.

