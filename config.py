# config.py для второго бота (3h 6%+, 15h 15%+)

TELEGRAM_TOKEN = "8581670201:AAF7fqFLZYs_0ES201mqDTwjvDxFUgS4KhY"          # токен нового бота

TELEGRAM_CHAT_ID = "1913106918"          # ваш chat_id



EXCHANGES = ["bybit"]



CRITERIA = [

    (10800, 6.0, 100.0, "3h 6%+"),        # до 3 часов, от 6%

    (54000, 15.0, 100.0, "15h 15%+"),     # до 15 часов, от 15%

]



NOTIFICATION_COOLDOWN = 60

MIN_VOLUME_USDT = 1000

