# bot.py
import logging
import sqlite3
import csv
import os
from aiogram import Bot, Dispatcher, types
from aiogram.utils import executor
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from dotenv import load_dotenv

load_dotenv()

API_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")  # Bot tokenni .env ga qo'ying
ADMIN_IDS = os.getenv("ADMIN_IDS", "")  # Masalan: "12345678,87654321"

if not API_TOKEN:
    raise SystemExit("Iltimos .env faylida TELEGRAM_BOT_TOKEN o'rnating.")

# parse admin ids to int list
ADMIN_IDS = [int(x.strip()) for x in ADMIN_IDS.split(",") if x.strip().isdigit()]

# Logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Bot va dispatcher
bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# DB init
DB_PATH = "registrations.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE,
            first_name TEXT,
            last_name TEXT,
            klass TEXT,
            phone TEXT,
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()

def save_user(telegram_id, first_name, last_name, klass, phone):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT OR REPLACE INTO users (telegram_id, first_name, last_name, klass, phone) VALUES (?, ?, ?, ?, ?)",
            (telegram_id, first_name, last_name, klass, phone),
        )
        conn.commit()
    finally:
        conn.close()

def fetch_all_users():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT telegram_id, first_name, last_name, klass, phone, registered_at FROM users ORDER BY registered_at DESC")
    rows = cur.fetchall()
    conn.close()
    return rows

def export_users_csv(path="registrations_export.csv"):
    rows = fetch_all_users()
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["telegram_id","first_name","last_name","klass","phone","registered_at"])
        writer.writerows(rows)
    return path

# FSM States
class Registration(StatesGroup):
    first_name = State()
    last_name = State()
    klass = State()
    phone = State()

# Helpers
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

# Handlers
@dp.message_handler(commands=["start", "register"])
async def cmd_start(message: types.Message):
    """
    Boshlang'ich registratsiya komandasi. Agar foydalanuvchi avvaldan ro'yxatda bo'lsa,
    ma'lumotlarini ko'rsatadi va xohlasalar yangilashni taklif qiladi.
    """
    telegram_id = message.from_user.id
    # Tekshirib ko'ramiz: foydalanuvchi DBda bormi
    all_users = fetch_all_users()
    exists = any(r[0] == telegram_id for r in all_users)
    if exists:
        await message.answer("Siz allaqachon ro'yxatdan o'tgansiz. Agar ma'lumotlarni yangilamoqchi bo'lsangiz /update buyrug'idan foydalaning.")
        return

    await message.answer("Ro'yxatdan o'tish boshlanadi.\nBirinchi ismingizni kiriting:")
    await Registration.first_name.set()

@dp.message_handler(state=Registration.first_name, content_types=types.ContentTypes.TEXT)
async def process_first_name(message: types.Message, state: FSMContext):
    await state.update_data(first_name=message.text.strip())
    await Registration.next()
    await message.answer("Familiyangizni kiriting:")

@dp.message_handler(state=Registration.last_name, content_types=types.ContentTypes.TEXT)
async def process_last_name(message: types.Message, state: FSMContext):
    await state.update_data(last_name=message.text.strip())
    await Registration.next()
    await message.answer("Sinf (masalan: 10-A yoki 11) kiriting:")

@dp.message_handler(state=Registration.klass, content_types=types.ContentTypes.TEXT)
async def process_klass(message: types.Message, state: FSMContext):
    await state.update_data(klass=message.text.strip())
    await Registration.next()
    await message.answer("Telefon raqamingizni yuboring (masalan +998901234567 yoki 998901234567):")

@dp.message_handler(state=Registration.phone, content_types=types.ContentTypes.TEXT)
async def process_phone(message: types.Message, state: FSMContext):
    phone = message.text.strip()
    # oddiy validatsiya
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 9:
        await message.answer("Telefon raqami noto'g'ri ko'rinadi. Iltimos qaytadan kiriting (masalan +998901234567).")
        return

    data = await state.get_data()
    first_name = data.get("first_name")
    last_name = data.get("last_name")
    klass = data.get("klass")

    # saqlash
    save_user(message.from_user.id, first_name, last_name, klass, phone)
    await message.answer("Ro'yxatdan muvaffaqiyatli o'tdingiz! ✅\nSizning ma'lumotlaringiz saqlandi.")
    await state.finish()

@dp.message_handler(commands=["cancel"], state="*")
async def cmd_cancel(message: types.Message, state: FSMContext):
    await state.finish()
    await message.answer("Registratsiya bekor qilindi.")

# Admin: ro'yxatni ko'rish
@dp.message_handler(commands=["list"])
async def cmd_list(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("Bu buyruq faqat adminlar uchun.")
        return
    rows = fetch_all_users()
    if not rows:
        await message.answer("Hech kim ro'yxatdan o'tmagan.")
        return

    text_lines = []
    for r in rows:
        telegram_id, first_name, last_name, klass, phone, registered_at = r
        text_lines.append(f"{first_name} {last_name} | {klass} | {phone} | @{telegram_id if telegram_id else ''} | {registered_at}")
    # agar juda uzun bo'lsa, bo'lib yuborish
    CHUNK = 4000
    text = "\n".join(text_lines)
    for i in range(0, len(text), CHUNK):
        await message.answer(text[i:i+CHUNK])

# Admin: export
@dp.message_handler(commands=["export"])
async def cmd_export(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("Bu buyruq faqat adminlar uchun.")
        return
    path = export_users_csv()
    with open(path, "rb") as f:
        await bot.send_document(message.chat.id, f, caption="Ro'yxat CSV faylda.")
    # optionally remove file
    try:
        os.remove(path)
    except Exception:
        pass

# Foydalanuvchiga yordam
@dp.message_handler(commands=["help"])
async def cmd_help(message: types.Message):
    text = (
        "Bot yordamchisi:\n"
        "/start yoki /register - ro'yxatdan o'tish\n"
        "/cancel - registratsiyani bekor qilish\n"
        "/help - yordam\n\n"
        "Admin buyruqlari:\n"
        "/list - ro'yxatni ko'rish\n"
        "/export - ro'yxatni CSV formatda olish\n"
    )
    await message.answer(text)

# Fallback (matnli xabarlar)
@dp.message_handler(content_types=types.ContentTypes.TEXT)
async def fallback(message: types.Message):
    await message.answer("Men faqat ro'yxatdan o'tish vazifasini bajarayapman. /register bilan boshlang yoki /help ni bosing.")

if __name__ == "__main__":
    init_db()
    logger.info("Bot ishga tushmoqda...")
    executor.start_polling(dp, skip_updates=True)
