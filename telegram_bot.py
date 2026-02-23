# telegram_bot.py
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode

class TelegramBot:
    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = chat_id
        self.bot = Bot(token=token)

    async def send_message(self, text, symbol=None):
        """Отправляет текст с кнопкой и возвращает message_id"""
        reply_markup = None
        if symbol:
            url = f"https://www.bybit.com/trade/usdt/{symbol}"
            keyboard = [[InlineKeyboardButton("📊 Торговать на Bybit", url=url)]]
            reply_markup = InlineKeyboardMarkup(keyboard)

        try:
            sent = await self.bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
            return sent.message_id
        except Exception as e:
            print(f"Telegram send_message error: {e}")
            return None

    async def send_photo(self, photo_bytes, caption=None, reply_markup=None, reply_to_message_id=None):
        """Отправляет фото и возвращает message_id"""
        try:
            sent = await self.bot.send_photo(
                chat_id=self.chat_id,
                photo=photo_bytes,
                caption=caption,
                parse_mode=ParseMode.MARKDOWN if caption else None,
                reply_markup=reply_markup,
                reply_to_message_id=reply_to_message_id
            )
            return sent.message_id
        except Exception as e:
            print(f"Telegram send_photo error: {e}")
            return None