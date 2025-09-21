import os
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.utils import executor
import sqlite3
from datetime import datetime

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(token="8013188628:AAGogF8uwhhW5TumSd0ogkgXLSaAELfS5sY")
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# ID администратора (замените на ваш Telegram ID)
ADMIN_ID = 1530824311  # Замените на ваш ID

# Состояния для FSM
class VideoStates(StatesGroup):
    waiting_for_video = State()
    waiting_for_description = State()
    waiting_for_search = State()

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect('videos.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS videos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_id TEXT NOT NULL,
        file_name TEXT,
        description TEXT,
        tags TEXT,
        added_by INTEGER,
        added_date TIMESTAMP,
        group_id INTEGER DEFAULT NULL
    )
    ''')
    
    conn.commit()
    conn.close()

# Функция для добавления видео в базу
def add_video_to_db(file_id, file_name, description, tags, user_id, group_id=None):
    conn = sqlite3.connect('videos.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT INTO videos (file_id, file_name, description, tags, added_by, added_date, group_id)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (file_id, file_name, description, tags, user_id, datetime.now(), group_id))
    
    conn.commit()
    conn.close()

# Функция для поиска видео
def search_videos(query, group_id=None):
    conn = sqlite3.connect('videos.db')
    cursor = conn.cursor()
    
    if group_id:
        cursor.execute('''
        SELECT * FROM videos 
        WHERE (description LIKE ? OR tags LIKE ? OR file_name LIKE ?) 
        AND (group_id IS NULL OR group_id = ?)
        ''', (f'%{query}%', f'%{query}%', f'%{query}%', group_id))
    else:
        cursor.execute('''
        SELECT * FROM videos 
        WHERE description LIKE ? OR tags LIKE ? OR file_name LIKE ?
        ''', (f'%{query}%', f'%{query}%', f'%{query}%'))
    
    results = cursor.fetchall()
    conn.close()
    return results

# Проверка является ли пользователь администратором
def is_admin(user_id):
    return user_id == ADMIN_ID

# Команда старт
@dp.message_handler(commands=['start'])
async def cmd_start(message: types.Message):
    if is_admin(message.from_user.id):
        keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add(types.KeyboardButton("📤 Загрузить видео"))
        keyboard.add(types.KeyboardButton("🔍 Поиск видео"))
        keyboard.add(types.KeyboardButton("📋 Все видео"))
        keyboard.add(types.KeyboardButton("📊 Статистика"))
    else:
        keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add(types.KeyboardButton("🔍 Поиск видео"))
        keyboard.add(types.KeyboardButton("📋 Последние видео"))
    
    await message.answer(
        "🎬 Добро пожаловать в VideoBot!\n\n"
        "Здесь вы можете найти полезные видео материалы.\n"
        "Используйте кнопки ниже для навигации:",
        reply_markup=keyboard
    )

# Обработчик кнопки "Загрузить видео" (только для админа)
@dp.message_handler(lambda message: message.text == "📤 Загрузить видео" and is_admin(message.from_user.id))
async def start_upload(message: types.Message):
    await VideoStates.waiting_for_video.set()
    await message.answer("📤 Пожалуйста, отправьте видео файлом (не как видео сообщение)")

# Обработчик получения видео (только для админа)
@dp.message_handler(content_types=types.ContentType.VIDEO, state=VideoStates.waiting_for_video)
async def process_video(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.finish()
        return
    
    async with state.proxy() as data:
        data['file_id'] = message.video.file_id
        data['file_name'] = message.video.file_name or "video.mp4"
    
    await VideoStates.next()
    await message.answer("📝 Теперь отправьте описание для видео и теги через запятую\n\nПример: 'Обучение Python, программирование, урок'")

# Обработчик описания видео (только для админа)
@dp.message_handler(state=VideoStates.waiting_for_description)
async def process_description(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.finish()
        return
    
    async with state.proxy() as data:
        file_id = data['file_id']
        file_name = data['file_name']
        description = message.text
        tags = description
        
        group_id = message.chat.id if message.chat.type != 'private' else None
        
        add_video_to_db(file_id, file_name, description, tags, message.from_user.id, group_id)
    
    await state.finish()
    await message.answer("✅ Видео успешно добавлено в базу!")

# Обработчик кнопки "Поиск видео" (для всех)
@dp.message_handler(lambda message: message.text == "🔍 Поиск видео")
async def start_search(message: types.Message):
    await VideoStates.waiting_for_search.set()
    await message.answer("🔍 Введите поисковый запрос (название, описание или теги):")

# Обработчик поискового запроса (для всех)
@dp.message_handler(state=VideoStates.waiting_for_search)
async def process_search(message: types.Message, state: FSMContext):
    search_query = message.text
    group_id = message.chat.id if message.chat.type != 'private' else None
    
    results = search_videos(search_query, group_id)
    
    if not results:
        await message.answer("❌ По вашему запросу ничего не найдено")
    else:
        await message.answer(f"🎯 Найдено видео: {len(results)}")
        
        for video in results[:5]:  # Показываем первые 5 результатов
            video_id, file_id, file_name, description, tags, added_by, added_date, group_id = video
            
            await message.answer_video(
                file_id,
                caption=f"📹 {file_name}\n\n📝 {description}\n\n🏷️ Теги: {tags}\n\n📅 Добавлено: {added_date.split()[0]}"
            )
    
    await state.finish()

# Обработчик кнопки "Последние видео" (для всех)
@dp.message_handler(lambda message: message.text == "📋 Последние видео")
async def show_recent_videos(message: types.Message):
    conn = sqlite3.connect('videos.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM videos ORDER BY added_date DESC LIMIT 5')
    videos = cursor.fetchall()
    conn.close()
    
    if not videos:
        await message.answer("📭 В базе пока нет видео")
    else:
        await message.answer("📋 Последние добавленные видео:")
        
        for video in videos:
            video_id, file_id, file_name, description, tags, added_by, added_date, group_id = video
            
            await message.answer_video(
                file_id,
                caption=f"📹 {file_name}\n\n📝 {description}\n\n📅 Добавлено: {added_date.split()[0]}"
            )

# Обработчик кнопки "Все видео" (только для админа)
@dp.message_handler(lambda message: message.text == "📋 Все видео" and is_admin(message.from_user.id))
async def show_all_videos(message: types.Message):
    conn = sqlite3.connect('videos.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM videos')
    total_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT * FROM videos ORDER BY added_date DESC LIMIT 10')
    videos = cursor.fetchall()
    conn.close()
    
    if not videos:
        await message.answer("📭 В базе пока нет видео")
    else:
        await message.answer(f"📊 Всего видео в базе: {total_count}\n\nПоследние 10 видео:")
        
        for video in videos:
            video_id, file_id, file_name, description, tags, added_by, added_date, group_id = video
            
            await message.answer_video(
                file_id,
                caption=f"📹 {file_name}\n\n📝 {description}\n\n📅 Добавлено: {added_date.split()[0]}"
            )

# Обработчик кнопки "Статистика" (только для админа)
@dp.message_handler(lambda message: message.text == "📊 Статистика" and is_admin(message.from_user.id))
async def show_stats(message: types.Message):
    conn = sqlite3.connect('videos.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM videos')
    total_videos = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(DISTINCT added_by) FROM videos')
    unique_uploaders = cursor.fetchone()[0]
    
    cursor.execute('SELECT MAX(added_date) FROM videos')
    last_added = cursor.fetchone()[0]
    
    conn.close()
    
    stats_text = (
        f"📊 Статистика базы видео:\n\n"
        f"• Всего видео: {total_videos}\n"
        f"• Загружено пользователями: {unique_uploaders}\n"
        f"• Последнее добавление: {last_added.split()[0] if last_added else 'Н/Д'}"
    )
    
    await message.answer(stats_text)

# Обработчик для поиска через хэштеги в группах (для всех)
@dp.message_handler(lambda message: message.text and message.text.startswith('#'))
async def handle_hashtag_search(message: types.Message):
    if message.chat.type != 'private':
        search_query = message.text[1:]  # Убираем решетку
        results = search_videos(search_query, message.chat.id)
        
        if results:
            await message.answer(f"🎯 По запросу #{search_query} найдено видео: {len(results)}")
            
            for video in results[:3]:  # Показываем первые 3 результата
                video_id, file_id, file_name, description, tags, added_by, added_date, group_id = video
                
                await message.answer_video(
                    file_id,
                    caption=f"📹 {file_name}\n\n📝 {description}"
                )
        else:
            await message.answer(f"❌ По запросу #{search_query} ничего не найдено")

# Запуск бота
if __name__ == '__main__':
    init_db()
    executor.start_polling(dp, skip_updates=True)