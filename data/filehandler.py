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
    with open(JSON_FILE_PATH, encoding="UTF-8") as file:
        return json.load(file)

def save_json(data: Dict[str, Any]) -> None:
    with open(JSON_FILE_PATH, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

def get_file_path(filename: str) -> str:
    # Csak a data könyvtáron belüli .json fájlokat engedjük (pl. ../../main.py nem)
    if '\\' in filename or '/' in filename:
        raise ValueError("Konyvtar van a fajlnevben")
    if not filename.endswith('.json'):
        raise ValueError("Nem json fajl")
    return os.path.join(DATA_DIR, filename)

def load_json_file(filename: str) -> Dict[str, Any]:
    with open(get_file_path(filename), encoding="utf-8") as file:
        return json.load(file)

def save_json_file(data: Dict[str, Any], filename: str) -> None:
    with open(get_file_path(filename), "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

EMPTY_DATA = {"Guests": [], "Tabs": []}

def load_json_file_or_empty(filename: str) -> Dict[str, Any]:
    path = get_file_path(filename)
    if not os.path.isfile(path):
        return copy.deepcopy(EMPTY_DATA)
    with open(path, encoding="utf-8") as file:
        return json.load(file)

def merge_data(current: Dict[str, Any], backup: Dict[str, Any], keep_extra: bool = True) -> Dict[str, Any]:
    # 1. LÉPÉS: vendégek és számlák összefésülése (a merge_lists már megvan)
    merged = {
        "Guests": merge_lists(current["Guests"], backup["Guests"], "id", keep_extra),
        "Tabs":   merge_lists(current["Tabs"], backup["Tabs"], "guest_id", keep_extra),   # melyik kulcs?
    }

    # 2. LÉPÉS: az ételek összefésülése azokon a számlákon, amelyek MINDKÉT fájlban megvannak
    cur_tabs = {t["guest_id"]: t for t in current["Tabs"]}
    bak_tabs = {t["guest_id"]: t for t in backup["Tabs"]}
    for tab in merged["Tabs"]:
        gid = tab["guest_id"]
        if gid in cur_tabs and gid in bak_tabs:
            tab["dishes"] = merge_lists(cur_tabs[gid]["dishes"], bak_tabs[gid]["dishes"], "dish_id", keep_extra)   # melyik két lista?

    # 3. LÉPÉS: ha egy vendég kiesett, a számláját is ki kell venni
    guest_ids = {g["id"] for g in merged["Guests"]}
    merged["Tabs"] = [t for t in merged["Tabs"] if t["guest_id"] in guest_ids]    # mi legyen a feltétel?

    # 4. LÉPÉS
    return merged


def merge_lists(current: list, backup: list, key: str, keep_extra: bool = True) -> list:
    cur_map = {x[key]: x for x in current}
    bak_map = {x[key]: x for x in backup}

    merged = {}
    for k, data in cur_map.items():
        if keep_extra or k in bak_map:
            merged[k] = copy.deepcopy(data)
    for k, data in bak_map.items():
        if k not in cur_map:
            merged[k] = copy.deepcopy(data)

    return list(merged.values())


def diff_counts(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    old_g, old_t, old_d = build_maps(old)
    new_g, new_t, new_d = build_maps(new)

    guests = count_diff(old_g, new_g)
    tabs = count_diff(old_t, new_t)
    dishes = count_diff(old_d, new_d)
    diff = {"added" : {"guests" : guests[0], "tabs" : tabs[0], "dishes" : dishes[0]},
            "removed" : {"guests" : guests[1], "tabs" : tabs[1], "dishes" : dishes[1]},
            "updated" : {"guests" : guests[2], "tabs" : tabs[2], "dishes" : dishes[2]}}
    return diff

def count_diff(old_map: dict, new_map: dict) -> tuple[int, int, int]:
    added = len(new_map.keys() - old_map.keys())
    removed = len(old_map.keys() - new_map.keys())
    updated = sum(1 for k in old_map.keys() & new_map.keys() if old_map[k] != new_map[k])
    return added, removed, updated

def build_maps(data: Dict[str, Any]):
    guests = {g["id"]: g for g in data["Guests"]}
    tabs = {t["guest_id"]: (t["id"], t["table_no"]) for t in data["Tabs"]}
    dishes = {(t["guest_id"], d["dish_id"]): d
              for t in data["Tabs"] for d in t["dishes"]}
    return guests, tabs, dishes

def add_guest(guest: Dict[str, Any]) -> None:
    data = load_json()
    data["Guests"].append(guest)
    save_json(data)

def add_tab(tab: Dict[str, Any]) -> None:
    data = load_json()
    data["Tabs"].append(tab)
    save_json(data)


def add_dish_to_tab(guest_id: int, dish: Dict[str, Any]) -> Dict[str, Any]:
    data = load_json()
    for t in data["Tabs"]:
        if t["guest_id"] == guest_id:
            t["dishes"].append(dish)
            save_json(data)
            return t
    raise ValueError(f"Nincs számla a vendéghez: {guest_id}")

def update_dish_in_tab(guest_id: int, dish_id: int, dish: Dict[str, Any]) -> Dict[str, Any]:
    data = load_json()
    for t in data["Tabs"]:
        if t["guest_id"] == guest_id:
            for i, d in enumerate(t["dishes"]):
                if d["dish_id"] == dish_id:
                    t["dishes"][i] = dish
                    save_json(data)
                    return t
            raise ValueError(f"Nincs ilyen étel a számlán: {dish_id}")

    raise ValueError(f"Nincs számla a vendéghez: {guest_id}")

def remove_dish_from_tab(guest_id: int, dish_id: int) -> Dict[str, Any]:
    data = load_json()
    for t in data["Tabs"]:
        if t["guest_id"] == guest_id:
            for i, d in enumerate(t["dishes"]):
                if d["dish_id"] == dish_id:
                    t["dishes"].pop(i)
                    save_json(data)
                    return t
            raise ValueError(f"Nincs ilyen étel a számlán: {dish_id}")
    raise ValueError(f"Nincs számla a vendéghez: {guest_id}")

