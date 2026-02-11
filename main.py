import asyncio
import aiohttp
from typing import Optional, Dict, Tuple

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.client.default import DefaultBotProperties


# =======================
#  TOKEN + WEATHER API KEY
# =======================
BOT_TOKEN = "8454135808:AAFOMl0wkM_UGmEPeTbdtmVsnr4I-gLBdqI"
OPENWEATHER_KEY = "8e5c0d89f5bc9a47decf857c0f0b3c6d"


# =======================
#  O'zbekiston viloyat markazlari (12 ta)
#  (lat, lon)
# =======================
UZ_CITIES: Dict[str, Tuple[float, float]] = {
    "Andijon": (40.7821, 72.3442),          # Andijon vil.
    "Buxoro": (39.7747, 64.4286),           # Buxoro vil.
    "Farg‘ona": (40.3894, 71.7843),         # Farg'ona vil.
    "Jizzax": (40.1158, 67.8422),           # Jizzax vil.
    "Qarshi": (38.8610, 65.7847),           # Qashqadaryo vil.
    "Navoiy": (40.1039, 65.3688),           # Navoiy vil.
    "Namangan": (40.9983, 71.6726),         # Namangan vil.
    "Samarqand": (39.6542, 66.9597),        # Samarqand vil.
    "Termiz": (37.2242, 67.2783),           # Surxondaryo vil.
    "Guliston": (40.4897, 68.7840),         # Sirdaryo vil. (markaz: Guliston)
    "Urganch": (41.5500, 60.6333),          # Xorazm vil. (markaz: Urganch)
    "Nurafshon": (41.0376, 69.3416),        # Toshkent vil. (markaz: Nurafshon)
}


# =======================
#  Keyboards
# =======================
def main_kb() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🌤 Ob-havo (tugmalar)", callback_data="menu_buttons")],
        [InlineKeyboardButton(text="🔎 Shahar nomi bilan qidirish", callback_data="menu_search")],
        [InlineKeyboardButton(text="ℹ️ Yordam", callback_data="menu_help")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Menyuga qaytish", callback_data="menu_back")]
    ])


def cities_kb(page: int = 0, per_page: int = 6) -> InlineKeyboardMarkup:
    city_names = list(UZ_CITIES.keys())
    start = page * per_page
    end = start + per_page
    chunk = city_names[start:end]

    rows = []
    for name in chunk:
        rows.append([InlineKeyboardButton(text=f"📍 {name}", callback_data=f"city:{name}")])

    nav = []
    if start > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"page:{page-1}"))
    nav.append(InlineKeyboardButton(text="🏠 Menyu", callback_data="menu_back"))
    if end < len(city_names):
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"page:{page+1}"))
    rows.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=rows)


# =======================
#  Weather helpers (OpenWeather)
# =======================
async def fetch_json(url: str, params: dict) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params, timeout=20) as r:
            return await r.json()


async def weather_by_coords(lat: float, lon: float) -> dict:
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "lat": lat,
        "lon": lon,
        "appid": OPENWEATHER_KEY,
        "units": "metric",
        "lang": "uz",
    }
    return await fetch_json(url, params)


async def geocode_city(city: str) -> Optional[Tuple[float, float, str]]:
    # Shahar nomidan lat/lon topadi (OpenWeather Geocoding)
    url = "https://api.openweathermap.org/geo/1.0/direct"
    params = {"q": f"{city},UZ", "limit": 1, "appid": OPENWEATHER_KEY}
    data = await fetch_json(url, params)

    if isinstance(data, list) and data:
        item = data[0]
        name = item.get("name", city)
        lat = item.get("lat")
        lon = item.get("lon")
        if lat is not None and lon is not None:
            return float(lat), float(lon), name
    return None


def fmt_weather(city_name: str, w: dict) -> str:
    if w.get("cod") not in (200, "200"):
        # API error chiqsa
        return f"❌ Xatolik: {w.get('message', 'noma’lum')}"
    main = w.get("main", {})
    wind = w.get("wind", {})
    weather_list = w.get("weather", [])
    desc = weather_list[0].get("description") if weather_list else "—"

    temp = main.get("temp", "—")
    feels = main.get("feels_like", "—")
    hum = main.get("humidity", "—")
    pressure = main.get("pressure", "—")
    wind_speed = wind.get("speed", "—")

    return (
        f"🌤 <b>{city_name}</b> ob-havosi\n\n"
        f"🌡 Harorat: <b>{temp}°C</b>\n"
        f"🤍 His qilinadi: {feels}°C\n"
        f"☁️ Holat: {desc}\n"
        f"💧 Namlik: {hum}%\n"
        f"🧭 Bosim: {pressure} hPa\n"
        f"💨 Shamol: {wind_speed} m/s\n"
    )


# =======================
#  Bot init (aiogram 3.7+)
# =======================
bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

# Qidirish rejimi: user_id -> True/False
search_mode: Dict[int, bool] = {}


# =======================
#  Handlers
# =======================
@dp.message(Command("start"))
async def start(message: Message):
    search_mode[message.from_user.id] = False
    await message.answer("🇺🇿 Ob-havo botiga xush kelibsiz!\nMenyudan tanlang:", reply_markup=main_kb())


@dp.callback_query(F.data == "menu_back")
async def menu_back(cb: CallbackQuery):
    search_mode[cb.from_user.id] = False
    await cb.message.answer("🏠 Menyu:", reply_markup=main_kb())
    await cb.answer()


@dp.callback_query(F.data == "menu_help")
async def menu_help(cb: CallbackQuery):
    await cb.message.answer(
        "ℹ️ Yordam:\n"
        "1) 🌤 Tugmalar orqali shahar tanlang\n"
        "2) 🔎 Qidirish orqali shahar nomini yozing (masalan: <code>Toshkent</code>)\n\n"
        "Agar xatolik bo‘lsa, OPENWEATHER_KEY to‘g‘ri kiritilganini tekshiring.",
        reply_markup=back_kb()
    )
    await cb.answer()


@dp.callback_query(F.data == "menu_buttons")
async def menu_buttons(cb: CallbackQuery):
    search_mode[cb.from_user.id] = False
    await cb.message.answer("📍 Shahar tanlang:", reply_markup=cities_kb(page=0))
    await cb.answer()


@dp.callback_query(F.data.startswith("page:"))
async def page_nav(cb: CallbackQuery):
    page = int(cb.data.split(":", 1)[1])
    await cb.message.answer("📍 Shahar tanlang:", reply_markup=cities_kb(page=page))
    await cb.answer()


@dp.callback_query(F.data == "menu_search")
async def menu_search(cb: CallbackQuery):
    search_mode[cb.from_user.id] = True
    await cb.message.answer("🔎 Shahar nomini yozing (masalan: <code>Samarqand</code>):", reply_markup=back_kb())
    await cb.answer()


@dp.callback_query(F.data.startswith("city:"))
async def city_weather(cb: CallbackQuery):
    name = cb.data.split(":", 1)[1]
    lat, lon = UZ_CITIES[name]
    w = await weather_by_coords(lat, lon)
    await cb.message.answer(fmt_weather(name, w), reply_markup=back_kb())
    await cb.answer()


@dp.message()
async def any_text(message: Message):
    user_id = message.from_user.id

    # Agar search mode yoqilgan bo‘lmasa, menyuga yo‘naltiramiz
    if not search_mode.get(user_id):
        await message.answer("Menyudan foydalaning 👇\n/start", reply_markup=main_kb())
        return

    city = (message.text or "").strip()
    if len(city) < 2:
        await message.answer("❗️Shahar nomini to‘liqroq yozing.")
        return

    geo = await geocode_city(city)
    if not geo:
        await message.answer("❌ Shahar topilmadi. Boshqa nom yozing (masalan: Toshkent).")
        return

    lat, lon, fixed_name = geo
    w = await weather_by_coords(lat, lon)
    await message.answer(fmt_weather(fixed_name, w), reply_markup=back_kb())


async def main():
    if "PASTE_" in BOT_TOKEN or not BOT_TOKEN.strip():
        print("❌ BOT_TOKEN kiritilmagan!")
        return
    if "PASTE_" in OPENWEATHER_KEY or not OPENWEATHER_KEY.strip():
        print("❌ OPENWEATHER_KEY kiritilmagan!")
        return

    print("✅ Bot ishga tushdi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
