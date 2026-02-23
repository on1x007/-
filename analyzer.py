# analyzer.py
from collections import deque
from utils import calculate_percentage_change, format_time
from config import CRITERIA, NOTIFICATION_COOLDOWN, MIN_VOLUME_USDT

class Analyzer:
    def __init__(self, bot):
        self.bot = bot
        self.chart_generator = None
        self.trades = {}
        self.price_history = {}
        self.last_prices = {}
        self.last_notification_time = {}
        self.last_debug_print = {}

    def set_chart_generator(self, chart_generator):
        self.chart_generator = chart_generator

    def _get_key(self, exchange, symbol):
        return f"{exchange}_{symbol}"

    def register_symbol(self, exchange, symbol):
        key = self._get_key(exchange, symbol)
        if key not in self.trades:
            self.trades[key] = deque(maxlen=2000)
            self.price_history[key] = deque(maxlen=500)
            self.last_prices[key] = None
            self.last_notification_time[key] = 0
            self.last_debug_print[key] = 0

    async def process_trade(self, exchange, symbol, price, volume, side, timestamp):
        key = self._get_key(exchange, symbol)
        self.register_symbol(exchange, symbol)

        self.trades[key].append({
            'price': price,
            'volume': volume,
            'side': side,
            'timestamp': timestamp
        })
        self.price_history[key].append((timestamp, price))
        self.last_prices[key] = price

        await self._check_price_move(exchange, symbol, key, timestamp)

    def _find_oldest_price_in_window(self, key, current_time, window_sec):
        history = self.price_history[key]
        if len(history) < 2:
            return None
        oldest_ts = None
        oldest_price = None
        for ts, price in reversed(history):
            if current_time - ts <= window_sec:
                oldest_ts = ts
                oldest_price = price
            else:
                break
        if oldest_ts is None:
            oldest_ts, oldest_price = history[0]
        return (oldest_ts, oldest_price)

    def _format_duration(self, seconds):
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        if minutes > 0:
            return f"{minutes}m {secs}s"
        else:
            return f"{secs}s"

    async def _check_price_move(self, exchange, symbol, key, current_time):
        for window, min_pct, max_pct, criterion_name in CRITERIA:
            result = self._find_oldest_price_in_window(key, current_time, window)
            if result is None:
                continue
            ts_old, price_old = result
            change = calculate_percentage_change(price_old, self.last_prices[key])
            abs_change = abs(change)
            time_delta = current_time - ts_old

            if abs_change >= 2.0 and current_time - self.last_debug_print.get(key, 0) > 10:
                print(f"DEBUG {symbol}: change {change:+.2f}% over {time_delta:.1f}s (criterion {criterion_name})")
                self.last_debug_print[key] = current_time

            if min_pct <= abs_change <= max_pct:
                await self._analyze_and_notify(
                    exchange, symbol, key,
                    change, price_old, self.last_prices[key],
                    ts_old, current_time, criterion_name, time_delta
                )
                break

    async def _analyze_and_notify(self, exchange, symbol, key,
                                  change, old_price, new_price,
                                  ts_start, ts_end, criterion_name, time_delta):
        # Отправляем только пампы (рост цены)
        if change <= 0:
            return

        if ts_end - self.last_notification_time.get(key, 0) < NOTIFICATION_COOLDOWN:
            return

        buy_vol = sell_vol = 0.0
        buy_count = sell_count = 0
        for trade in self.trades[key]:
            if ts_start <= trade['timestamp'] <= ts_end:
                if trade['side'] == 'Buy':
                    buy_vol += trade['volume']
                    buy_count += 1
                else:
                    sell_vol += trade['volume']
                    sell_count += 1

        total_vol = buy_vol + sell_vol
        if total_vol == 0 or total_vol < MIN_VOLUME_USDT:
            return

        imbalance = buy_vol / sell_vol if sell_vol > 0 else float('inf')
        move_type = "PUMP"
        emoji = "📈"

        caption = (
            f"{emoji} *{move_type}*  `{symbol}`\n"
            f"Change: {change:+.2f}% ({old_price:.4f} -> {new_price:.4f})\n"
            f"Time window: {criterion_name} (actual: {self._format_duration(time_delta)})\n"
            f"Buy Vol: {buy_vol:.2f} 🔥 ({buy_count} trades)\n"
            f"Sell Vol: {sell_vol:.2f} 🎁 ({sell_count} trades)\n"
            f"Imbalance: {imbalance:.2f}x\n"
            f"Total Vol: {total_vol:.2f} ⚙️\n"
            f"Time: {format_time()}"
        )

        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        url = f"https://www.bybit.com/trade/usdt/{symbol}"
        keyboard = [[InlineKeyboardButton("📊 Торговать на Bybit", url=url)]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        fib_low = min(old_price, new_price)
        fib_high = max(old_price, new_price)

        buf1 = buf2 = None
        if self.chart_generator:
            buf1, buf2 = await self.chart_generator.generate_charts(symbol, exchange, ts_end, fib_low, fib_high)

        if buf1 and buf2:
            msg_id = await self.bot.send_photo(buf1, caption=caption, reply_markup=reply_markup)
            if msg_id:
                print(f"✅ ОТПРАВЛЕНО (1H): {symbol} {move_type} {change:+.2f}%")
                await self.bot.send_photo(buf2, caption=f"{symbol} 1M chart", reply_to_message_id=msg_id)
                print(f"✅ ОТПРАВЛЕНО (1M): {symbol} (reply)")
            else:
                await self.bot.send_message(caption, symbol)
                print(f"✅ ОТПРАВЛЕНО (текст): {symbol}")
        else:
            await self.bot.send_message(caption, symbol)
            print(f"✅ ОТПРАВЛЕНО (текст без графиков): {symbol}")


        self.last_notification_time[key] = ts_end
