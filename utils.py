# utils.py

import datetime



def format_time(timestamp=None):

    if timestamp is None:

        timestamp = datetime.datetime.now()

    return timestamp.strftime("%H:%M")



def calculate_percentage_change(old_price, new_price):

    if old_price == 0:

        return 0.0

    return (new_price - old_price) / old_price * 100

