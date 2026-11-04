import json
import os
from typing import Dict, Any, List

from schemas.schema import Tab, Bill

'''
Útmutató a fájl használatához:

Vendég adatainak lekérdezése:

guest_id = 1
guest = get_guest_by_id(guest_id)
print(f"Vendég adatai: {guest}")

Vendég számlájának (teljes rekord) lekérdezése:

tab = get_tab_by_guest_id(guest_id)
print(f"Vendég számlája: {tab}")

Vendég által rendelt ételek lekérdezése:

dishes = get_dishes_by_guest_id(guest_id)
print(f"Rendelt ételek: {dishes}")

Összes vendég lekérdezése:

guests = get_all_guests()
print(f"Összes vendég: {guests}")

Vendég végösszegének (számlájának) kiszámítása 10% kedvezménnyel:

bill = get_bill(guest_id, 10)
print(f"Számla: {bill}")

A számla kiszámítása (minden összeg két tizedesjegyre kerekítve):
 - subtotal: sum(ár * adag) a számlán lévő ételekre
 - service_charge: a subtotal 12%-a
 - discount_amount: (subtotal + service_charge) * kedvezmény% / 100
 - total: subtotal + service_charge - discount_amount

Hogyan futtasd?

Importáld a függvényeket a filereader.py modulból:

from data.filereader import (
    get_guest_by_id,
    get_tab_by_guest_id,
    get_dishes_by_guest_id,
    get_all_guests,
    get_bill
)

 - Hiba esetén ValuErrort kell dobni, lehetőség szerint ezt a
   kliens oldalon is jelezni kell.

'''

# A JSON fájl elérési útja
JSON_FILE_PATH = os.path.join(os.path.dirname(__file__), "data.json")

SERVICE_CHARGE_PERCENT = 12

def load_json() -> Dict[str, Any]:
    with open(JSON_FILE_PATH, encoding="UTF-8") as file:
        return json.load(file)

def get_guest_by_id(guest_id: int) -> Dict[str, Any]:
    data = load_json()
    for guest in data["Guests"]:
        if guest["id"] == guest_id:
            return guest
    raise ValueError(f"guest id: {guest_id} not found")

def get_tab_by_guest_id(guest_id: int) -> Dict[str, Any]:
    data = load_json()
    for tab in data["Tabs"]:
        if tab["guest_id"] == guest_id:
            return tab
    raise ValueError(f"guest id: {guest_id} not found")

def get_dishes_by_guest_id(guest_id: int) -> List[Dict[str, Any]]:
    data = load_json()
    for tab in data["Tabs"]:
        if tab["guest_id"] == guest_id:
            return tab["dishes"]
    raise ValueError(f"guest id: {guest_id} not found")


def get_all_guests() -> List[Dict[str, Any]]:
    data = load_json()
    if data["Guests"]:
        return data["Guests"]
    raise ValueError("No guests found")

def get_bill(guest_id: int, discount_percent: int) -> Dict[str, Any]:
    tab = get_tab_by_guest_id(guest_id)
    subtotal = 0
    if tab["dishes"]:
        for dish in tab["dishes"]:
            subtotal += (dish["price"] * dish["portions"])
    subtotal = round(subtotal, 2)
    service_charge = round(subtotal * (SERVICE_CHARGE_PERCENT/100), 2)
    discount_amount = round((subtotal + service_charge) * (discount_percent / 100), 2)
    total = round(subtotal + service_charge - discount_amount, 2)
    bill = Bill(
        guest_id=guest_id,
        table_no=tab["table_no"],
        subtotal=subtotal,
        service_charge=service_charge,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        total=total
    )
    return bill.model_dump(mode="json")
