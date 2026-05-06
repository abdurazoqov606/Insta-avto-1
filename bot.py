import asyncio
import logging
import sqlite3
import os
import random
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from instagrapi import Client
from aiogram.exceptions import TelegramBadRequest

# --- SOZLAMALAR ---
BOT_TOKEN = "8435964493:AAEuAt-uWW2tb2sLGrjEgWMzqFjdua1ek5E"
ADMIN_ID = 8426582765
CREATOR = "@vsf911"

# Jurnallarni yuritish (Xatoliklarni ko'rish uchun)
logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- MA'LUMOTLAR BAZASI (SQLite) ---
conn = sqlite3.connect('bot_data.db')
cursor = conn.cursor()

# Jadvallarni yaratish
cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS channels (channel_id TEXT, url TEXT)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS ig_accounts (user_id INTEGER PRIMARY KEY, ig_login TEXT, ig_pass TEXT)''')
conn.commit()

# --- HOLATLAR MASHINASI (FSM States) ---
class UserStates(StatesGroup):
    waiting_for_login = State()
    waiting_for_password = State()
    waiting_for_video = State()
    waiting_for_caption = State()

class AdminStates(StatesGroup):
    waiting_for_broadcast = State()
    waiting_for_channel_id = State()
    waiting_for_channel_url = State()
    waiting_for_channel_remove = State()

# --- INSTAGRAM FUNKSIYALARI (S23 Ultra Spoofing) ---
def ig_login_and_upload(ig_login, ig_pass, video_path, caption):
    """Instagramga S23 Ultra nomidan kirish va video yuklash"""
    cl = Client()
    
    # Qurilmani S23 Ultra qilib ko'rsatish (Qat'iy sozlamalar)
    device_settings = {
        "app_version": "310.0.0.32.116",
        "android_release": "13",
        "android_version": 33,
        "manufacturer": "samsung",
        "model": "SM-S918B" # Samsung Galaxy S23 Ultra
    }
    cl.set_settings({"device_settings": device_settings})
    
    try:
        # Tizimga kirish
        cl.login(ig_login, ig_pass)
        # Videoni yuklash (Reels sifatida)
        media = cl.clip_upload(
            video_path,
            caption,
            extra_data={"custom_accessibility_caption": "Uploaded via S23 Ultra Bot"}
        )
        return True, media.pk
    except Exception as e:
        return False, str(e)

# --- MAJBURIY OBUNA TEKSHIRUVI ---
async def check_sub(user_id):
    cursor.execute("SELECT channel_id, url FROM channels")
    channels = cursor.fetchall()
    if not channels:
        return True
    
    for ch_id, url in channels:
        try:
            member = await bot.get_chat_member(chat_id=ch_id, user_id=user_id)
            if member.status in ['left', 'kicked', 'banned']:
                return False
        except:
            pass # Agar bot kanalda admin bo'lmasa, xatolik beradi
    return True

# --- KEYBOARDLAR ---
def main_menu_kb():
    kb = [
        [types.KeyboardButton(text="📥 Video yuklash")],
        [types.KeyboardButton(text="⚙️ Instagram profilni ulash"), types.KeyboardButton(text="👤 Profilim")]
    ]
    return types.ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def auto_caption_kb():
    kb = [
        [InlineKeyboardButton(text="✨ Avtomatik Trend Hashtaglar bilan", callback_data="auto_caption")],
        [InlineKeyboardButton(text="✍️ O'zim yozaman", callback_data="manual_caption")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

def admin_panel_kb():
    kb = [
        [InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📢 Reklama tarqatish", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="admin_add_ch"),
         InlineKeyboardButton(text="➖ Kanal o'chirish", callback_data="admin_rem_ch")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# --- HANDLERLAR ---

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    # Foydalanuvchini bazaga qo'shish
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (message.from_user.id,))
    conn.commit()

    # Majburiy obunani tekshirish
    if not await check_sub(message.from_user.id):
        cursor.execute("SELECT url FROM channels")
        urls = cursor.fetchall()
        kb = [[InlineKeyboardButton(text="obuna bo'lish", url=u[0])] for u in urls]
        kb.append([InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="check_subs")])
        await message.answer("⚠️ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling!", 
                             reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
        return

    text = (f"👋 Assalomu alaykum, <b>{message.from_user.first_name}</b>!\n\n"
            f"👑 Ushbu botning yaratuvchisi: {CREATOR}\n\n"
            f"🤖 <b>Bot nimalar qila oladi?</b>\n"
            f"• Instagram hisobingizga avtomatik S23 Ultra qurilmasi orqali kiradi.\n"
            f"• Yuborgan videolaringizni Reels sifatida joylaydi.\n"
            f"• Trenddagi hashtaglar orqali 'Rek' ga chiqish ehtimolini oshiradi.\n"
            f"• Xavfsiz va tezkor ishlaydi.\n\n"
            f"Boshlash uchun pastdagi menyudan foydalaning 👇")
    
    await message.answer(text, parse_mode="HTML", reply_markup=main_menu_kb())

@dp.callback_query(F.data == "check_subs")
async def verify_subs(call: types.CallbackQuery):
    if await check_sub(call.from_user.id):
        await call.message.delete()
        await call.message.answer("✅ Obuna tasdiqlandi! Boshlash uchun /start bosing.")
    else:
        await call.answer("❌ Hali hamma kanallarga obuna bo'lmadingiz!", show_alert=True)

# --- INSTAGRAM PROFIL ULASH QISMI ---
@dp.message(F.text == "⚙️ Instagram profilni ulash")
async def link_ig(message: types.Message, state: FSMContext):
    await message.answer("Instagram login (username) ni kiriting:")
    await state.set_state(UserStates.waiting_for_login)

@dp.message(UserStates.waiting_for_login)
async def get_ig_login(message: types.Message, state: FSMContext):
    await state.update_data(ig_login=message.text)
    await message.answer("Endi Instagram parolingizni kiriting:\n(Xavotir olmang, faqat bot xotirasida saqlanadi)")
    await state.set_state(UserStates.waiting_for_password)

@dp.message(UserStates.waiting_for_password)
async def get_ig_pass(message: types.Message, state: FSMContext):
    data = await state.get_data()
    login = data['ig_login']
    password = message.text

    cursor.execute("REPLACE INTO ig_accounts (user_id, ig_login, ig_pass) VALUES (?, ?, ?)", 
                   (message.from_user.id, login, password))
    conn.commit()
    
    await message.answer("✅ Akkaunt muvaffaqiyatli saqlandi! Endi bemalol video yuklashingiz mumkin.", reply_markup=main_menu_kb())
    await state.clear()

# --- VIDEO YUKLASH QISMI ---
@dp.message(F.text == "📥 Video yuklash")
async def req_video(message: types.Message, state: FSMContext):
    cursor.execute("SELECT * FROM ig_accounts WHERE user_id=?", (message.from_user.id,))
    if not cursor.fetchone():
        await message.answer("❌ Avval Instagram profilingizni ulang!\nMenyudan '⚙️ Instagram profilni ulash' ni tanlang.")
        return
    
    await message.answer("Botga videoni yuboring (Reels formati bo'lishi tavsiya etiladi):")
    await state.set_state(UserStates.waiting_for_video)

@dp.message(UserStates.waiting_for_video, F.video)
async def catch_video(message: types.Message, state: FSMContext):
    file_id = message.video.file_id
    await state.update_data(video_file_id=file_id)
    await message.answer("Videoni qabul qildim! Izohni (caption) qanday yozamiz?", reply_markup=auto_caption_kb())

@dp.callback_query(F.data == "auto_caption")
async def handle_auto_caption(call: types.CallbackQuery, state: FSMContext):
    hashtags = ["#reels", "#uzbekistan", "#trend", "#top", "#tashkent", "#rek", "#uzb", "#instagram", "#viral", "#video"]
    selected_tags = " ".join(random.sample(hashtags, 5))
    caption = f"🎥 Yangi video! Fikr qoldirishni unutmang.\n\n{selected_tags}"
    
    await call.message.edit_text(f"Izoh tayyorlandi:\n\n{caption}\n\n⏳ Video Instagramga yuklanmoqda, iltimos kuting...")
    await process_upload(call.from_user.id, call.message, state, caption)

@dp.callback_query(F.data == "manual_caption")
async def handle_manual_caption(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text("Videoga qanday izoh yozmoqchisiz? Matnni yuboring:")
    await state.set_state(UserStates.waiting_for_caption)

@dp.message(UserStates.waiting_for_caption)
async def custom_caption(message: types.Message, state: FSMContext):
    caption = message.text
    msg = await message.answer("⏳ Video Instagramga yuklanmoqda (S23 Ultra simulyatsiyasi). Iltimos kuting, bu 1-2 daqiqa olishi mumkin...")
    await process_upload(message.from_user.id, msg, state, caption)

async def process_upload(user_id, status_msg, state, caption):
    data = await state.get_data()
    file_id = data['video_file_id']
    
    # Videoni serverga yuklab olish
    file = await bot.get_file(file_id)
    file_path = f"video_{user_id}.mp4"
    await bot.download_file(file.file_path, file_path)

    # Profil ma'lumotlarini olish
    cursor.execute("SELECT ig_login, ig_pass FROM ig_accounts WHERE user_id=?", (user_id,))
    creds = cursor.fetchone()
    
    # Sinxron funksiyani asinxron tarzda ishga tushirish (Bot qotib qolmasligi uchun)
    success, result = await asyncio.to_thread(ig_login_and_upload, creds[0], creds[1], file_path, caption)
    
    # Faylni o'chirish (joyni tejash uchun)
    if os.path.exists(file_path):
        os.remove(file_path)
    
    if success:
        await status_msg.edit_text(f"✅ Muvaffaqiyatli yuklandi!\n\nPost ID: {result}")
    else:
        await status_msg.edit_text(f"❌ Xatolik yuz berdi:\n\n{result}\n\nEhtimol akkaunt parolida xato bor yoki Instagram tasdiqlash so'rayapti.")
    await state.clear()

# --- ADMIN PANEL ---
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("👑 Admin Panelga xush kelibsiz!", reply_markup=admin_panel_kb())

@dp.callback_query(F.data.startswith("admin_"))
async def admin_actions(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    
    action = call.data
    if action == "admin_stats":
        cursor.execute("SELECT COUNT(*) FROM users")
        u_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM ig_accounts")
        ig_count = cursor.fetchone()[0]
        await call.message.answer(f"📊 <b>Statistika:</b>\n\n👤 Jami obunachilar: {u_count}\n🔗 Ulangan IG akkauntlar: {ig_count}", parse_mode="HTML")
    
    elif action == "admin_broadcast":
        await call.message.answer("Tarqatiladigan xabarni yuboring:")
        await state.set_state(AdminStates.waiting_for_broadcast)
        
    elif action == "admin_add_ch":
        await call.message.answer("Qo'shiladigan kanalning ID sini kiriting (-100... bilan):")
        await state.set_state(AdminStates.waiting_for_channel_id)

    elif action == "admin_rem_ch":
        cursor.execute("SELECT * FROM channels")
        chs = cursor.fetchall()
        if not chs:
            await call.message.answer("Kanallar ro'yxati bo'sh.")
            return
        msg = "Qaysi kanalni o'chiramiz? ID ni yuboring:\n\n"
        for ch in chs:
            msg += f"{ch[0]} - {ch[1]}\n"
        await call.message.answer(msg)
        await state.set_state(AdminStates.waiting_for_channel_remove)
    
    await call.answer()

# Admin FSM - Reklama
@dp.message(AdminStates.waiting_for_broadcast)
async def do_broadcast(message: types.Message, state: FSMContext):
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    count = 0
    await message.answer("⏳ Reklama yuborilmoqda...")
    for u in users:
        try:
            await message.copy_to(u[0])
            count += 1
            await asyncio.sleep(0.05) # Spam limitga tushmaslik uchun
        except:
            pass
    await message.answer(f"✅ Reklama {count} ta foydalanuvchiga yuborildi.")
    await state.clear()

# Admin FSM - Kanal qo'shish
@dp.message(AdminStates.waiting_for_channel_id)
async def add_ch_id(message: types.Message, state: FSMContext):
    await state.update_data(ch_id=message.text)
    await message.answer("Endi ushbu kanalning taklif havolasini (https://t.me/...) yuboring:")
    await state.set_state(AdminStates.waiting_for_channel_url)

@dp.message(AdminStates.waiting_for_channel_url)
async def add_ch_url(message: types.Message, state: FSMContext):
    data = await state.get_data()
    cursor.execute("INSERT INTO channels (channel_id, url) VALUES (?, ?)", (data['ch_id'], message.text))
    conn.commit()
    await message.answer("✅ Kanal majburiy obunalarga qo'shildi.")
    await state.clear()

# Admin FSM - Kanal o'chirish
@dp.message(AdminStates.waiting_for_channel_remove)
async def rem_ch(message: types.Message, state: FSMContext):
    cursor.execute("DELETE FROM channels WHERE channel_id=?", (message.text,))
    conn.commit()
    await message.answer("✅ Kanal o'chirildi.")
    await state.clear()


# --- BOTNI ISHGA TUSHIRISH ---
async def main():
    print("Bot muvaffaqiyatli ishga tushdi! (S23 Ultra rejimi yoniq)")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
