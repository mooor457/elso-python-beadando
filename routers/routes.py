from json import JSONDecodeError
from typing import Literal
from schemas.schema import Guest, Tab, Dish, Bill, DataStore, ReloadResult, MAX_DISCOUNT_PERCENT, MAX_TABLE_NO
from fastapi.responses import JSONResponse
from fastapi import HTTPException, APIRouter
from fastapi import Query
from pydantic import ValidationError
from data.filehandler import add_guest, add_tab, add_dish_to_tab, update_dish_in_tab, remove_dish_from_tab, \
    load_json_file, load_json_file_or_empty, save_json_file, merge_data, diff_counts, get_file_path
from data.filereader import get_guest_by_id, get_tab_by_guest_id, get_dishes_by_guest_id, get_all_guests, get_bill, load_json

'''

Útmutató a fájl használatához:

- Minden route esetén adjuk meg a response_modell értékét (típus)
- Ügyeljünk a típusok megadására
- A függvények visszatérési értéke JSONResponse() legyen
- Minden függvény tartalmazzon hibakezelést, hiba esetén dobjon egy HTTPException-t
- Az adatokat a data.json fájlba kell menteni.
- A HTTP válaszok minden esetben tartalmazzák a
  megfelelő Státus Code-ot, pl. 201 - Created, 200 - OK, 400 - Bad Request,
  404 - Not Found, 409 - Conflict, 422 - Unprocessable Entity
- Az Enum mezőt tartalmazó modelleket model_dump(mode="json") hívással
  alakítsuk JSON-ná, így a kategória szövegként ("leves") kerül a fájlba.

'''

routers = APIRouter()

@routers.post('/addguest', response_model=Guest, status_code=201)
def addguest(guest: Guest) -> Guest:
    data = load_json()
    if any(g["id"] == guest.id for g in data["Guests"]):
        raise HTTPException(status_code=409, detail=f"Már létezik vendég a megadott ID-val: {guest.id}")
    g = guest.model_dump(mode="json")
    add_guest(g)
    return JSONResponse(content=g, status_code=201)


@routers.post('/opentab', response_model=str, status_code=201)
def opentab(guestid: int, tableno: int = Query(..., ge=1, le=MAX_TABLE_NO)) -> str:
    try:
        get_guest_by_id(guestid)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Nem található vendég a megadott ID-val: {guestid}")

    data = load_json()
    if any(t["guest_id"] == guestid for t in data["Tabs"]):
        raise HTTPException(status_code=409, detail="A vendégnek már van számlája")
    if any(t["table_no"] == tableno for t in data["Tabs"]):
        raise HTTPException(status_code=409, detail=f"A(z) {tableno}. asztal már foglalt")

    new_id = max((t["id"] for t in data["Tabs"]), default=0) + 1
    add_tab({"id": new_id, "guest_id": guestid, "table_no": tableno, "dishes": []})
    return JSONResponse(content="Sikeres asztalnyitás.", status_code=201)


@routers.post('/orderdish', response_model=Tab, status_code=201)
def orderdish(guestid: int, dish: Dish) -> Tab:
    data = load_json()
    t = next((x for x in data["Tabs"] if x["guest_id"] == guestid), None)
    if t is None:
        raise HTTPException(status_code=404, detail=f"Nincs számla a megadott vendéghez: {guestid}")

    new = dish.model_dump(mode="json")
    existing = next((d for d in t["dishes"] if d["dish_id"] == dish.dish_id), None)

    if existing is None:                                   # új étel
        updated = add_dish_to_tab(guestid, new)
        return JSONResponse(content=updated, status_code=201)

    if any(existing[k] != new[k] for k in ("name", "category", "price")):
        raise HTTPException(status_code=409, detail=f"A(z) {dish.dish_id} azonosító már másik ételhez tartozik")

    try:                                                   # ugyanaz az étel: adagszám összeadás
        merged = Dish.model_validate({**existing, "portions": existing["portions"] + dish.portions})
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=e.errors()[0]["msg"])
    updated = update_dish_in_tab(guestid, dish.dish_id, merged.model_dump(mode="json"))
    return JSONResponse(content=updated, status_code=200)


@routers.put('/updatedish', response_model=Tab)
def updatedish(guestid: int, dishid: int, dish: Dish) -> Tab:
    if dish.dish_id != dishid:
        raise HTTPException(status_code=400, detail="Az étel azonosítója nem egyezik a megadott azonosítóval")
    try:
        t = update_dish_in_tab(guestid, dishid, dish.model_dump(mode="json"))
    except ValueError:
        raise HTTPException(status_code=404, detail="Nem található a számla vagy az étel")
    return JSONResponse(content=t, status_code=200)


@routers.delete('/canceldish', response_model=Tab)
def canceldish(guestid: int, dishid: int) -> Tab:
    try:
        t = remove_dish_from_tab(guestid, dishid)
    except ValueError:
        raise HTTPException(status_code=404, detail="Nem található a számla vagy az étel")
    return JSONResponse(content=t, status_code=200)


@routers.get('/guest', response_model=Guest)
def guest(guestid: int) -> Guest:
    try:
        g = get_guest_by_id(guestid)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Nem található vendég a megadott ID-val: {guestid}")
    return JSONResponse(content=g, status_code=200)


@routers.get('/guests', response_model=list[Guest])
def guests() -> list[Guest]:
    return JSONResponse(content=load_json()["Guests"], status_code=200)


@routers.get('/tab', response_model=list[Dish])
def tab(guestid: int) -> list[Dish]:
    try:
        dishes = get_dishes_by_guest_id(guestid)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Nincs számla a megadott vendéghez: {guestid}")
    return JSONResponse(content=dishes, status_code=200)


@routers.get('/getbill', response_model=Bill)
def getbill(guestid: int, discount: int = Query(0, ge=0, le=MAX_DISCOUNT_PERCENT)) -> Bill:
    try:
        b = get_bill(guestid, discount)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Nincs számla a megadott vendéghez: {guestid}")
    return JSONResponse(content=b, status_code=200)


@routers.post('/save', status_code=201)
def save(source: str = "data.json", dest: str = "backup.json") -> dict:
    try:
        get_file_path(source)
        get_file_path(dest)
    except ValueError:
        raise HTTPException(status_code=400, detail="Csak a data könyvtárban lévő .json fájl adható meg")
    if source == dest:
        raise HTTPException(status_code=400, detail="A forrás és a cél nem egyezhet meg")

    try:
        data = load_json_file(source)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Nem található a forrásfájl: {source}")
    except JSONDecodeError:
        raise HTTPException(status_code=422, detail="A forrásfájl nem érvényes JSON")

    try:
        validated = DataStore.model_validate(data)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()[0]["msg"])

    save_json_file(validated.model_dump(mode="json"), dest)
    return JSONResponse(content={"message": "Sikeres mentés.", "source": source, "dest": dest},
                        status_code=201)


@routers.post('/reload', response_model=ReloadResult)
def reload(source: str = "backup.json", dest: str = "data.json",
           mode: Literal["replace", "merge"] = "replace", keep_extra: bool = True) -> ReloadResult:
    # 1. Fájlnevek ellenőrzése
    try:
        get_file_path(source)
        get_file_path(dest)
    except ValueError:
        raise HTTPException(status_code=400, detail="Csak a data könyvtárban lévő .json fájl adható meg")
    if source == dest:
        raise HTTPException(status_code=400, detail="A forrás és a cél nem egyezhet meg")

    # 2. Forrás betöltése és validálása (nem létezik: 404, hibás: 422)
    try:
        backup_raw = load_json_file(source)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Nem található a forrásfájl: {source}")
    except JSONDecodeError:
        raise HTTPException(status_code=422, detail="A forrásfájl nem érvényes JSON")
    try:
        backup = DataStore.model_validate(backup_raw).model_dump(mode="json")
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()[0]["msg"])

    # 3. Cél betöltése (nem létező cél = üres adatállomány)
    try:
        current_raw = load_json_file_or_empty(dest)
        current = DataStore.model_validate(current_raw).model_dump(mode="json")
    except JSONDecodeError:
        raise HTTPException(status_code=422, detail="A célfájl nem érvényes JSON")
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()[0]["msg"])

    # 4. Új állapot kiszámítása (memóriában, a fájlhoz még nem nyúlunk)
    if mode == "replace":
        new = backup
    else:
        new = merge_data(current, backup, keep_extra)

    # 5. Az eredmény validálása: ellentmondás esetén 409, a fájl változatlan marad
    try:
        validated = DataStore.model_validate(new).model_dump(mode="json")
    except ValidationError as e:
        raise HTTPException(status_code=409, detail=e.errors()[0]["msg"])

    # 6. Változások összeszámolása, majd csak ezután írás
    changes = diff_counts(current, validated)
    save_json_file(validated, dest)

    return JSONResponse(content={
        "message": "Sikeres visszatöltés.",
        "source": source,
        "dest": dest,
        "mode": mode,
        "keep_extra": keep_extra,
        "added": changes["added"],
        "removed": changes["removed"],
        "updated": changes["updated"],
    }, status_code=200)
