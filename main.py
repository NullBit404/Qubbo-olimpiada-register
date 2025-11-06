import json
from aiogram import Bot, Dispatcher, types
from aiogram.utils import executor
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher import FSMContext

# 🔐 Token va admin ID
BOT_TOKEN = "8396729181:AAHomBXC4Zbw8gsKH17HyIVsqBYY4bagGk4"
ADMIN_ID = 1907817961  # o'z Telegram ID'ingizni yozing

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())

DATA_FILE = "users.json"

# 🔧 Fayl mavjud bo'lmasa, yaratamiz
try:
    with open(DATA_FILE, "r") as f:
        users = json.load(f)
except FileNotFoundError:
    users = {}
    with open(DATA_FILE, "w") as f:
        json.dump(users, f, indent=4)


# 🌐 Ro'yxatdan o'tish holatlari
class Registration(StatesGroup):
    name = State()
    surname = State()
    grade = State()
    phone = State()


# 🌐 Yangilash holatlari
class UpdateInfo(StatesGroup):
    choose_field = State()
    new_value = State()


# 📍 /start
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    user_id = str(message.from_user.id)
    if user_id in users:
        keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add("📝 Ma’lumotlarni yangilash")
        await message.answer(
            f"Assalomu alaykum, {users[user_id]['name']}!\n"
            f"Siz allaqachon ro‘yxatdan o‘tgansiz ✅",
            reply_markup=keyboard
        )
    else:
        await message.answer("Assalomu alaykum! Ro‘yxatdan o‘tishni boshlaymiz.\n\nIsmingizni kiriting:")
        await Registration.name.set()


# 📍 Ism
@dp.message_handler(state=Registration.name)
async def get_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("Familiyangizni kiriting:")
    await Registration.next()


# 📍 Familiya
@dp.message_handler(state=Registration.surname)
async def get_surname(message: types.Message, state: FSMContext):
    await state.update_data(surname=message.text)
    await message.answer("Qaysi sinfda o‘qiysiz? (masalan: 9A)")
    await Registration.next()


# 📍 Sinf
@dp.message_handler(state=Registration.grade)
async def get_grade(message: types.Message, state: FSMContext):
    await state.update_data(grade=message.text)
    await message.answer("Telefon raqamingizni kiriting (masalan: +998901234567):")
    await Registration.next()


# 📍 Telefon
@dp.message_handler(state=Registration.phone)
async def get_phone(message: types.Message, state: FSMContext):
    await state.update_data(phone=message.text)
    data = await state.get_data()

    user_id = str(message.from_user.id)
    users[user_id] = {
        "name": data["name"],
        "surname": data["surname"],
        "grade": data["grade"],
        "phone": data["phone"],
        "username": message.from_user.username
    }

    with open(DATA_FILE, "w") as f:
        json.dump(users, f, indent=4)

    await message.answer(
        f"✅ Rahmat, {data['name']}! Siz muvaffaqiyatli ro‘yxatdan o‘tdingiz.\n\n"
        f"📄 Ma’lumotlaringiz:\n"
        f"Ism: {data['name']}\n"
        f"Familiya: {data['surname']}\n"
        f"Sinf: {data['grade']}\n"
        f"Telefon: {data['phone']}"
    )
    await state.finish()


# 📝 Ma’lumotlarni yangilashni boshlash
@dp.message_handler(lambda msg: msg.text == "📝 Ma’lumotlarni yangilash")
async def update_info_start(message: types.Message):
    user_id = str(message.from_user.id)
    if user_id not in users:
        await message.answer("Siz hali ro‘yxatdan o‘tmagansiz. /start ni bosing.")
        return

    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add("Ism", "Familiya")
    keyboard.add("Sinf", "Telefon")
    keyboard.add("❌ Bekor qilish")
    await message.answer("Qaysi ma’lumotni yangilamoqchisiz?", reply_markup=keyboard)
    await UpdateInfo.choose_field.set()


# 📍 Qaysi maydonni yangilash
@dp.message_handler(state=UpdateInfo.choose_field)
async def choose_field_to_update(message: types.Message, state: FSMContext):
    field = message.text.lower()
    if field not in ["ism", "familiya", "sinf", "telefon"]:
        await message.answer("Iltimos, pastdagi tugmalardan birini tanlang.")
        return
    await state.update_data(field=field)
    await message.answer(f"Yangi {field} qiymatini kiriting:")
    await UpdateInfo.next()


# 📍 Yangilangan qiymatni olish
@dp.message_handler(state=UpdateInfo.new_value)
async def get_new_value(message: types.Message, state: FSMContext):
    user_id = str(message.from_user.id)
    data = await state.get_data()
    field = data["field"]

    field_map = {
        "ism": "name",
        "familiya": "surname",
        "sinf": "grade",
        "telefon": "phone"
    }

    users[user_id][field_map[field]] = message.text
    with open(DATA_FILE, "w") as f:
        json.dump(users, f, indent=4)

    await message.answer(f"✅ Sizning {field} ma’lumotingiz yangilandi!", reply_markup=types.ReplyKeyboardRemove())
    await state.finish()


# ❌ Bekor qilish
@dp.message_handler(lambda msg: msg.text == "❌ Bekor qilish", state="*")
async def cancel_update(message: types.Message, state: FSMContext):
    await message.answer("Bekor qilindi.", reply_markup=types.ReplyKeyboardRemove())
    await state.finish()


# 👑 Admin panel
@dp.message_handler(commands=['admin'])
async def admin_panel(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add("👥 Ro‘yxatdan o‘tganlar", "⬅️ Chiqish")
        await message.answer("Admin panelga xush kelibsiz!", reply_markup=keyboard)
    else:
        await message.answer("Siz admin emassiz ❌")


# 👥 Ro‘yxatdan o‘tganlar ro‘yxati
@dp.message_handler(lambda msg: msg.text == "👥 Ro‘yxatdan o‘tganlar")
async def show_users(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return await message.answer("Siz admin emassiz ❌")

    if not users:
        await message.answer("Hozircha hech kim ro‘yxatdan o‘tmagan.")
        return

    text = "📋 Ro‘yxatdan o‘tganlar:\n\n"
    for user_id, info in users.items():
        text += (
            f"👤 {info['name']} {info['surname']}\n"
            f"🏫 Sinf: {info['grade']}\n"
            f"📞 Tel: {info['phone']}\n"
            f"💬 @{info.get('username', 'yo‘q')}\n\n"
        )

    await message.answer(text)


# ⬅️ Chiqish
@dp.message_handler(lambda msg: msg.text == "⬅️ Chiqish")
async def exit_admin(message: types.Message):
    await message.answer("Admin paneldan chiqdingiz.", reply_markup=types.ReplyKeyboardRemove())


# 🚀 Ishga tushurish
if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)
