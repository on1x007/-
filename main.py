# main.py
import asyncio
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, EXCHANGES
from bybit_client import BybitClient
from analyzer import Analyzer
from telegram_bot import TelegramBot
from chart_generator import ChartGenerator

async def main():
    tg_bot = TelegramBot(TELEGRAM_TOKEN, TELEGRAM_CHAT_ID)
    chart_gen = ChartGenerator()
    analyzer = Analyzer(bot=tg_bot)          # передаём объект бота
    analyzer.set_chart_generator(chart_gen)

    # Тестовое сообщение о запуске
    asyncio.create_task(tg_bot.send_message("🚀 Бот запущен и работает"))

    clients = []
    for exchange in EXCHANGES:
        if exchange == 'bybit':
            client = BybitClient(analyzer)
        else:
            continue
        clients.append(client)

    tasks = [asyncio.create_task(client.start()) for client in clients]
    try:
        await asyncio.gather(*tasks)
    finally:
        await chart_gen.close()

if __name__ == "__main__":
    asyncio.run(main())