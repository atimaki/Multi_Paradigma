# 15 perces bemutatóterv

1. **4 perc:** Streamlit űrlapon két szomszédos és egy ütköző foglalás létrehozása; a böngésző Network vagy API `curl` nézetben a teljes adatút.
2. **3 perc:** a `backend/rules.py` félnyílt szabály és a `ReservationService` SQLAlchemy koordináció magyarázata.
3. **3 perc:** `python -m pytest`; a hibás időzóna-eset, majd a `ReservationResponse` javítás és a 15 sikeres teszt.
4. **3 perc:** `maintenance/state/rotation.json` tartós állapot, Render API aszinkron ellenőrzés, zárás/mentés/visszaállítás/átállítás és a hibánál aktív maradó írászár.
5. **2 perc:** egy kisebb paramétermódosítás, például a végpont egyezésének módosítása határesetre, előtte a várt eredmény kimondása, utána célzott pytest futtatás.

A bemutatás előtt nem elegendő a kód ismerete: a hallgatónak saját szavaival kell elmagyaráznia, miért tiszta a szabály, hogyan marad meg az azonosítómentés állapota, és miért nem oldódik fel karbantartás sikertelen ellenőrzés után.

