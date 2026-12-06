from typing import Literal
from schemas.schema import Guest, Tab, Dish, Bill, DataStore, ReloadResult, MAX_DISCOUNT_PERCENT, MAX_TABLE_NO
from fastapi.responses import JSONResponse
from fastapi import HTTPException, APIRouter
from fastapi import Query
from pydantic import ValidationError
from data.filehandler import add_guest, add_tab, add_dish_to_tab, update_dish_in_tab, remove_dish_from_tab, load_json_file, load_json_file_or_empty, save_json_file, merge_data, diff_counts, get_file_path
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


def find_tab_or_404(guestid: int) -> dict:
    try:
        return get_tab_by_guest_id(guestid)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@routers.post('/addguest', response_model=Guest, status_code=201)
def addguest(guest: Guest) -> Guest:
    exists = True
    try:
        get_guest_by_id(guest.id)
    except ValueError:
        exists = False
    if exists:
        raise HTTPException(status_code=409, detail=f"Már létezik vendég ezzel az azonosítóval: {guest.id}")

    try:
        add_guest(guest.model_dump(mode="json"))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return JSONResponse(content=guest.model_dump(mode="json"), status_code=201)


@routers.post('/opentab', response_model=str, status_code=201)
def opentab(guestid: int, tableno: int = Query(ge=1, le=MAX_TABLE_NO)) -> str:
    try:
        get_guest_by_id(guestid)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    data = load_json()
    for tab in data["Tabs"]:
        if tab["guest_id"] == guestid:
            raise HTTPException(status_code=409, detail="A vendégnek már van nyitott számlája")
        if tab["table_no"] == tableno:
            raise HTTPException(status_code=409, detail=f"A(z) {tableno}. asztalnál már ül valaki")

    new_id = 1
    for tab in data["Tabs"]:
        if tab["id"] >= new_id:
            new_id = tab["id"] + 1

    new_tab = {"id": new_id, "guest_id": guestid, "table_no": tableno, "dishes": []}
    try:
        add_tab(new_tab)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return JSONResponse(content="Sikeres asztalnyitás.", status_code=201)


@routers.post('/orderdish', response_model=Tab, status_code=201)
def orderdish(guestid: int, dish: Dish) -> Tab:
    tab = find_tab_or_404(guestid)
    new_dish = dish.model_dump(mode="json")

    existing = None
    for d in tab["dishes"]:
        if d["dish_id"] == dish.dish_id:
            existing = d

    status = 201
    if existing is not None:
        same_dish = (existing["name"] == new_dish["name"]
                     and existing["category"] == new_dish["category"]
                     and existing["price"] == new_dish["price"])
        if not same_dish:
            raise HTTPException(status_code=409, detail=f"A(z) {dish.dish_id} azonosító már egy másik ételhez tartozik")

        try:
            Dish.model_validate({**existing, "portions": existing["portions"] + dish.portions})
        except ValidationError as e:
            raise HTTPException(status_code=400, detail=e.errors()[0]["msg"])
        status = 200

    try:
        updated_tab = add_dish_to_tab(guestid, new_dish)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return JSONResponse(content=updated_tab, status_code=status)


@routers.put('/updatedish', response_model=Tab)
def updatedish(guestid: int, dishid: int, dish: Dish) -> Tab:
    if dish.dish_id != dishid:
        raise HTTPException(status_code=400, detail="Az étel azonosítója nem változtatható meg (a törzsben lévő dish_id eltér a dishid paramétertől)")

    find_tab_or_404(guestid)

    try:
        updated_tab = update_dish_in_tab(guestid, dishid, dish.model_dump(mode="json"))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return JSONResponse(content=updated_tab, status_code=200)


@routers.delete('/canceldish', response_model=Tab)
def canceldish(guestid: int, dishid: int) -> Tab:
    find_tab_or_404(guestid)

    try:
        updated_tab = remove_dish_from_tab(guestid, dishid)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return JSONResponse(content=updated_tab, status_code=200)


@routers.get('/guest', response_model=Guest)
def guest(guestid: int) -> Guest:
    try:
        found = get_guest_by_id(guestid)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return JSONResponse(content=found, status_code=200)


@routers.get('/guests', response_model=list[Guest])
def guests() -> list[Guest]:
    try:
        all_guests = get_all_guests()
    except (OSError, ValueError) as e:
        raise HTTPException(status_code=500, detail=f"Az adatok nem olvashatók: {e}")

    return JSONResponse(content=all_guests, status_code=200)


@routers.get('/tab', response_model=list[Dish])
def tab(guestid: int) -> list[Dish]:
    try:
        dishes = get_dishes_by_guest_id(guestid)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return JSONResponse(content=dishes, status_code=200)


@routers.get('/getbill', response_model=Bill)
def getbill(guestid: int, discount: int = Query(0, ge=0, le=MAX_DISCOUNT_PERCENT)) -> Bill:
    try:
        bill = get_bill(guestid, discount)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    validated = Bill(**bill)
    return JSONResponse(content=validated.model_dump(mode="json"), status_code=200)


@routers.post('/save', status_code=201)
def save(source: str = "data.json", dest: str = "backup.json") -> dict:
    try:
        get_file_path(source)
        get_file_path(dest)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if source == dest:
        raise HTTPException(status_code=400, detail="A forrás és a cél fájl nem lehet ugyanaz")

    try:
        data = load_json_file(source)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Nem található a forrásfájl: {source}")
    except ValueError:
        raise HTTPException(status_code=422, detail=f"A forrásfájl nem érvényes JSON: {source}")

    try:
        validated = DataStore.model_validate(data)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()[0]["msg"])

    save_json_file(validated.model_dump(mode="json"), dest)

    return JSONResponse(content={"message": "Sikeres mentés.", "source": source, "dest": dest}, status_code=201)


@routers.post('/reload', response_model=ReloadResult)
def reload(source: str = "backup.json", dest: str = "data.json",
           mode: Literal["replace", "merge"] = "replace", keep_extra: bool = True) -> ReloadResult:
    try:
        get_file_path(source)
        get_file_path(dest)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if source == dest:
        raise HTTPException(status_code=400, detail="A forrás és a cél fájl nem lehet ugyanaz")

    try:
        backup = load_json_file(source)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Nem található a forrásfájl: {source}")
    except ValueError:
        raise HTTPException(status_code=422, detail=f"A forrásfájl nem érvényes JSON: {source}")

    try:
        backup = DataStore.model_validate(backup).model_dump(mode="json")
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()[0]["msg"])

    try:
        current = load_json_file_or_empty(dest)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"A célfájl nem érvényes JSON: {dest}")

    if mode == "replace":
        new_data = backup
    else:
        new_data = merge_data(current, backup, keep_extra)
        try:
            new_data = DataStore.model_validate(new_data).model_dump(mode="json")
        except ValidationError as e:
            raise HTTPException(status_code=409, detail=e.errors()[0]["msg"])

    changes = diff_counts(current, new_data)
    save_json_file(new_data, dest)

    result = ReloadResult(
        message="Sikeres visszatöltés.",
        source=source,
        dest=dest,
        mode=mode,
        keep_extra=keep_extra,
        added=changes["added"],
        removed=changes["removed"],
        updated=changes["updated"],
    )
    return JSONResponse(content=result.model_dump(mode="json"), status_code=200)
