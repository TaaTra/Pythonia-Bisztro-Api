import re
from enum import Enum
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from typing import List, Literal

'''

Útmutató a fájl használatához:

Az osztályokat a schema alapján ki kell dolgozni.

A schema.py az adatok küldésére és fogadására készített osztályokat tartalmazza.
Az osztályokban az adatok legyenek validálva.
 - az int adatok nem lehetnek negatívak.
 - az email mező csak e-mail formátumot fogadhat el.
 - a telefonszám formátuma: +36 és utána 9 számjegy (pl. +36301234567);
   a szóközöket és kötőjeleket a validálás előtt el kell távolítani.
 - az ár pozitív szám, az adag 1 és 20 közötti egész szám.
 - az asztalszám 1 és 30 közötti egész szám.
 - az étel kategóriája csak a következő értékek egyike lehet:
   "leves", "előétel", "főétel", "desszert", "ital"
   -> készíts hozzá egy Category nevű Enum osztályt (lásd a feladatleírást),
      és a Dish.category mező típusa ez legyen.
 - egy számlán egy étel (dish_id) csak egyszer szerepelhet (modell szintű
   validáció, lásd: @model_validator a feladatleírásban).
 - a teljes adatállomány (DataStore) legyen ellentmondásmentes (modell szintű validáció):
   egyedi vendég- és számla-azonosítók, egy vendégnek legfeljebb egy számlája van, egy
   asztalhoz legfeljebb egy számla tartozik, és minden számla létező vendéghez tartozik.
 - Hiba esetén ValueErrort kell dobni, lehetőség szerint ezt a
   kliens oldalon is jelezni kell.

'''

RestaurantName = 'Pythonia Bisztró'

SERVICE_CHARGE_PERCENT = 12
MAX_TABLE_NO = 30
MAX_PORTIONS = 20
MAX_DISCOUNT_PERCENT = 50


class Category(str, Enum):
    LEVES = "leves"
    ELOETEL = "előétel"
    FOETEL = "főétel"
    DESSZERT = "desszert"
    ITAL = "ital"


class Dish(BaseModel):
    dish_id: int = Field(ge=0)
    name: str
    category: Category
    price: float = Field(gt=0)
    portions: int = Field(ge=1, le=MAX_PORTIONS)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("Az étel neve nem lehet üres")
        return value


class Tab(BaseModel):
    id: int = Field(ge=0)
    guest_id: int = Field(ge=0)
    table_no: int = Field(ge=1, le=MAX_TABLE_NO)
    dishes: List[Dish]

    @model_validator(mode="after")
    def validate_dishes(self) -> "Tab":
        seen_ids = []
        for dish in self.dishes:
            if dish.dish_id in seen_ids:
                raise ValueError(f"A(z) {dish.dish_id} azonosítójú étel többször szerepel a számlán")
            seen_ids.append(dish.dish_id)
        return self


class Guest(BaseModel):
    id: int = Field(ge=0)
    name: str
    email: EmailStr
    phone: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("A vendég neve nem lehet üres")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        value = value.replace(" ", "").replace("-", "")
        if not re.fullmatch(r"\+36\d{9}", value):
            raise ValueError("A telefonszám formátuma: +36 és utána 9 számjegy (pl. +36301234567)")
        return value


class Bill(BaseModel):
    guest_id: int = Field(ge=0)
    table_no: int = Field(ge=1, le=MAX_TABLE_NO)
    subtotal: float = Field(ge=0)
    service_charge: float = Field(ge=0)
    discount_percent: int = Field(ge=0, le=MAX_DISCOUNT_PERCENT)
    discount_amount: float = Field(ge=0)
    total: float = Field(ge=0)


class DataStore(BaseModel):
    '''A data.json teljes tartalma - a mentés és visszatöltés ellenőrzéséhez.'''
    Guests: List[Guest]
    Tabs: List[Tab]

    @model_validator(mode="after")
    def validate_store(self) -> "DataStore":
        guest_ids = []
        for guest in self.Guests:
            if guest.id in guest_ids:
                raise ValueError(f"A(z) {guest.id} vendég-azonosító többször szerepel")
            guest_ids.append(guest.id)

        tab_ids = []
        tab_guest_ids = []
        table_numbers = []
        for tab in self.Tabs:
            if tab.id in tab_ids:
                raise ValueError(f"A(z) {tab.id} számla-azonosító többször szerepel")
            tab_ids.append(tab.id)

            if tab.guest_id not in guest_ids:
                raise ValueError(f"A(z) {tab.id} számla nem létező vendéghez tartozik ({tab.guest_id})")

            if tab.guest_id in tab_guest_ids:
                raise ValueError(f"A(z) {tab.guest_id} vendégnek több számlája is van")
            tab_guest_ids.append(tab.guest_id)

            if tab.table_no in table_numbers:
                raise ValueError(f"A(z) {tab.table_no}. asztalhoz több számla is tartozik")
            table_numbers.append(tab.table_no)

        return self


class ChangeCount(BaseModel):
    '''A visszatöltés során megváltozott rekordok száma fajtánként.'''
    guests: int = Field(ge=0)
    tabs: int = Field(ge=0)
    dishes: int = Field(ge=0)


class ReloadResult(BaseModel):
    '''A /reload végpont válasza.'''
    message: str
    source: str
    dest: str
    mode: Literal["replace", "merge"]
    keep_extra: bool
    added: ChangeCount
    removed: ChangeCount
    updated: ChangeCount
