from flask import Flask, request, jsonify
import logging
import asyncio
from queue import Queue
import threading
import time

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Очередь для хранения сообщений, которые нужно отправить
message_queue = Queue()

@app.route('/')
def index():
    return "✅ Telegram Bot is running! Use /start in Telegram."

@app.route('/webhook', methods=['POST'])
def webhook():
    try:
        logger.info("📨 Received webhook request")
        
        # Импортируем здесь чтобы избежать циклических импортов
        from bot import dp, bot
        from aiogram import types
        
        # Устанавливаем текущий инстанс бота
        from aiogram import Bot
        Bot.set_current(bot)
        
        update_data = request.get_json()
        logger.info(f"📊 Update received: {update_data}")
        
        # Обрабатываем update без попыток ответа через API
        async def process_update():
            update = types.Update(**update_data)
            
            # Перехватываем отправку сообщений
            original_send = bot.send_message
            async def mock_send_message(*args, **kwargs):
                logger.info(f"📤 Would send message: {kwargs}")
                # Вместо отправки просто логируем
                return types.Message(
                    message_id=999,
                    date=int(time.time()),
                    chat=kwargs.get('chat_id', {}),
                    text=kwargs.get('text', '')
                )
            
            # Подменяем метод отправки
            bot.send_message = mock_send_message
            
            try:
                await dp.process_update(update)
            finally:
                # Восстанавливаем оригинальный метод
                bot.send_message = original_send
        
        asyncio.run(process_update())
        
        return jsonify({"status": "ok"})
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8345)