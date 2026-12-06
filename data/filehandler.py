import copy
import json
import os
from typing import Dict, Any


'''
Útmutató a fájl függvényeinek a használatához

Új vendég hozzáadása:

new_guest = {
    "id": 4,  # Egyedi vendég azonosító
    "name": "Borász Barbara",
    "email": "barbara@pincesor.hu",
    "phone": "+36301112233"
}

Vendég hozzáadása a JSON fájlhoz:

add_guest(new_guest)

Számla (asztal) nyitása egy meglévő vendégnek:

new_tab = {
    "id": 104,  # Egyedi számla azonosító
    "guest_id": 4,  # Az a vendég, akihez a számla tartozik
    "table_no": 15,  # Az asztal száma
    "dishes": []  # Kezdetben üres számla
}

add_tab(new_tab)

Új étel rendelése egy vendég számlájára:

guest_id = 4
new_dish = {
    "dish_id": 205,
    "name": "Halászlé",
    "category": "leves",
    "price": 3290.0,
    "portions": 1
}

add_dish_to_tab(guest_id, new_dish)

Étel módosítása és törlése a számláról:

update_dish_in_tab(guest_id, 205, {...az étel új adatai...})
remove_dish_from_tab(guest_id, 205)

Mentés és visszatöltés tetszőleges (a data könyvtárban lévő) JSON fájlba/fájlból:

data = load_json_file("data.json")
save_json_file(data, "backup.json")

A get_file_path() csak egyszerű fájlnevet fogadjon el (könyvtárak nélkül),
.json kiterjesztéssel, és a data könyvtáron belüli elérési utat adja vissza.

A load_json_file_or_empty() ugyanaz, mint a load_json_file(), de nem létező fájl
esetén üres adatállományt ad vissza: {"Guests": [], "Tabs": []}

Visszatöltés összefésüléssel (merge):

merged = merge_data(current, backup, keep_extra=True)

 - current: a cél (data.json) jelenlegi tartalma, backup: a mentés tartalma
 - a mentésből csak azok a rekordok kerülnek be, amelyek a célban nincsenek meg:
     vendég: azonosító (id) alapján,
     számla: vendég (guest_id) alapján,
     étel: egy mindkét helyen meglévő számlán a dish_id alapján
 - a mindkét helyen meglévő rekordokból a cél (data.json) változata marad meg
 - keep_extra=True: a csak a célban lévő rekordok (vendég, számla, étel) megmaradnak
   keep_extra=False: a csak a célban lévő rekordok törlődnek
 - a bemenő adatokat a függvény nem módosíthatja (másolatot kell készíteni)

A változások összeszámolása (a visszatöltés előtti és utáni állapot összevetése):

changes = diff_counts(old, new)
# {"added":   {"guests": 1, "tabs": 1, "dishes": 3},
#  "removed": {"guests": 0, "tabs": 0, "dishes": 0},
#  "updated": {"guests": 0, "tabs": 0, "dishes": 1}}

 - added: az új állapotban meglévő, a régiben nem szereplő rekordok száma
 - removed: a régi állapotban meglévő, az újból hiányzó rekordok száma
 - updated: a mindkettőben meglévő, de eltérő tartalmú rekordok száma
   (a számlánál az ételek nélkül, csak az id és a table_no számít)
 - az ételeket a (guest_id, dish_id) pár azonosítja

Hogyan használd a fájlt?

Importáld a függvényeket a filehandler.py modulból:

from data.filehandler import (
    add_guest,
    add_tab,
    add_dish_to_tab,
)

 - Hiba esetén ValuErrort kell dobni, lehetőség szerint ezt a
   kliens oldalon is jelezni kell.

'''

DATA_DIR = os.path.dirname(__file__)
JSON_FILE_PATH = os.path.join(DATA_DIR, "data.json")

def load_json() -> Dict[str, Any]:
    with open(JSON_FILE_PATH, "r", encoding="utf-8") as file:
        return json.load(file)

def save_json(data: Dict[str, Any]) -> None:
    with open(JSON_FILE_PATH, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

def get_file_path(filename: str) -> str:
    # Csak a data könyvtáron belüli .json fájlokat engedjük (pl. ../../main.py nem)
    if "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError(f"Hibás fájlnév: {filename} (könyvtár nem adható meg)")
    if not filename.endswith(".json") or filename == ".json":
        raise ValueError(f"Hibás fájlnév: {filename} (csak .json kiterjesztésű fájl adható meg)")
    return os.path.join(DATA_DIR, filename)

def load_json_file(filename: str) -> Dict[str, Any]:
    path = get_file_path(filename)
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)

def save_json_file(data: Dict[str, Any], filename: str) -> None:
    path = get_file_path(filename)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

EMPTY_DATA = {"Guests": [], "Tabs": []}

def load_json_file_or_empty(filename: str) -> Dict[str, Any]:
    path = get_file_path(filename)
    if not os.path.exists(path):
        return copy.deepcopy(EMPTY_DATA)
    return load_json_file(filename)

def merge_data(current: Dict[str, Any], backup: Dict[str, Any], keep_extra: bool = True) -> Dict[str, Any]:
    result = copy.deepcopy(current)
    backup = copy.deepcopy(backup)

    current_guest_ids = [guest["id"] for guest in result["Guests"]]
    backup_guest_ids = [guest["id"] for guest in backup["Guests"]]

    if not keep_extra:
        result["Guests"] = [guest for guest in result["Guests"] if guest["id"] in backup_guest_ids]

    for guest in backup["Guests"]:
        if guest["id"] not in current_guest_ids:
            result["Guests"].append(guest)

    current_tab_guest_ids = [tab["guest_id"] for tab in result["Tabs"]]
    backup_tabs = {tab["guest_id"]: tab for tab in backup["Tabs"]}

    if not keep_extra:
        result["Tabs"] = [tab for tab in result["Tabs"] if tab["guest_id"] in backup_tabs]

    for tab in result["Tabs"]:
        if tab["guest_id"] in backup_tabs:
            backup_dishes = backup_tabs[tab["guest_id"]]["dishes"]
            backup_dish_ids = [dish["dish_id"] for dish in backup_dishes]
            current_dish_ids = [dish["dish_id"] for dish in tab["dishes"]]

            if not keep_extra:
                tab["dishes"] = [dish for dish in tab["dishes"] if dish["dish_id"] in backup_dish_ids]

            for dish in backup_dishes:
                if dish["dish_id"] not in current_dish_ids:
                    tab["dishes"].append(dish)

    for tab in backup["Tabs"]:
        if tab["guest_id"] not in current_tab_guest_ids:
            result["Tabs"].append(tab)

    return result

def count_changes(old: Dict[Any, Any], new: Dict[Any, Any]) -> Dict[str, int]:
    added = 0
    removed = 0
    updated = 0
    for key in new:
        if key not in old:
            added += 1
        elif old[key] != new[key]:
            updated += 1
    for key in old:
        if key not in new:
            removed += 1
    return {"added": added, "removed": removed, "updated": updated}

def index_records(data: Dict[str, Any]):
    guests = {guest["id"]: guest for guest in data["Guests"]}
    tabs = {tab["guest_id"]: {"id": tab["id"], "table_no": tab["table_no"]} for tab in data["Tabs"]}
    dishes = {}
    for tab in data["Tabs"]:
        for dish in tab["dishes"]:
            dishes[(tab["guest_id"], dish["dish_id"])] = dish
    return guests, tabs, dishes

def diff_counts(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    old_guests, old_tabs, old_dishes = index_records(old)
    new_guests, new_tabs, new_dishes = index_records(new)

    guests = count_changes(old_guests, new_guests)
    tabs = count_changes(old_tabs, new_tabs)
    dishes = count_changes(old_dishes, new_dishes)

    result = {}
    for kind in ["added", "removed", "updated"]:
        result[kind] = {"guests": guests[kind], "tabs": tabs[kind], "dishes": dishes[kind]}
    return result

def find_tab(data: Dict[str, Any], guest_id: int) -> Dict[str, Any]:
    for tab in data["Tabs"]:
        if tab["guest_id"] == guest_id:
            return tab
    raise ValueError(f"Nincs nyitott számlája a(z) {guest_id} azonosítójú vendégnek")

def add_guest(guest: Dict[str, Any]) -> None:
    data = load_json()
    for existing in data["Guests"]:
        if existing["id"] == guest["id"]:
            raise ValueError(f"Már létezik vendég ezzel az azonosítóval: {guest['id']}")
    data["Guests"].append(guest)
    save_json(data)

def add_tab(tab: Dict[str, Any]) -> None:
    data = load_json()

    guest_ids = [guest["id"] for guest in data["Guests"]]
    if tab["guest_id"] not in guest_ids:
        raise ValueError(f"Nem található vendég a megadott azonosítóval: {tab['guest_id']}")

    for existing in data["Tabs"]:
        if existing["guest_id"] == tab["guest_id"]:
            raise ValueError("A vendégnek már van nyitott számlája")
        if existing["table_no"] == tab["table_no"]:
            raise ValueError(f"A(z) {tab['table_no']}. asztalnál már ül valaki")

    data["Tabs"].append(tab)
    save_json(data)

def add_dish_to_tab(guest_id: int, dish: Dict[str, Any]) -> Dict[str, Any]:
    data = load_json()
    tab = find_tab(data, guest_id)

    for existing in tab["dishes"]:
        if existing["dish_id"] == dish["dish_id"]:
            same_dish = (existing["name"] == dish["name"]
                         and existing["category"] == dish["category"]
                         and existing["price"] == dish["price"])
            if not same_dish:
                raise ValueError(f"A(z) {dish['dish_id']} azonosító már egy másik ételhez tartozik")
            existing["portions"] += dish["portions"]
            save_json(data)
            return tab

    tab["dishes"].append(dish)
    save_json(data)
    return tab

def update_dish_in_tab(guest_id: int, dish_id: int, dish: Dict[str, Any]) -> Dict[str, Any]:
    data = load_json()
    tab = find_tab(data, guest_id)

    for i in range(len(tab["dishes"])):
        if tab["dishes"][i]["dish_id"] == dish_id:
            tab["dishes"][i] = dish
            save_json(data)
            return tab

    raise ValueError(f"Nincs {dish_id} azonosítójú étel a számlán")

def remove_dish_from_tab(guest_id: int, dish_id: int) -> Dict[str, Any]:
    data = load_json()
    tab = find_tab(data, guest_id)

    for dish in tab["dishes"]:
        if dish["dish_id"] == dish_id:
            tab["dishes"].remove(dish)
            save_json(data)
            return tab

    raise ValueError(f"Nincs {dish_id} azonosítójú étel a számlán")
