# chart_generator.py
import aiohttp
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
import io
import pytz
import ta

class ChartGenerator:
    def __init__(self):
        self.base_url = "https://api.bybit.com"
        self.session = None
        self.msk_tz = pytz.timezone('Europe/Moscow')

    async def _get_session(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        return self.session

    async def fetch_klines(self, symbol, interval, limit=100):
        session = await self._get_session()
        params = {
            "category": "linear",
            "symbol": symbol,
            "interval": interval,
            "limit": limit
        }
        url = f"{self.base_url}/v5/market/kline"
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                print(f"Error fetching klines for {symbol} {interval}: {resp.status}")
                return None
            data = await resp.json()
            if data.get("retCode") != 0:
                print(f"API error: {data}")
                return None
            return data["result"]["list"]

    async def generate_charts(self, symbol, exchange, ts_event, start_price, end_price):
        # Часовой график: 250 свечей
        klines_1h = await self.fetch_klines(symbol, "60", limit=250)
        if not klines_1h or len(klines_1h) < 2:
            print(f"Недостаточно часовых свечей для {symbol}")
            return None, None

        # Минутный график: 200 свечей
        klines_1m = await self.fetch_klines(symbol, "1", limit=200)
        if not klines_1m or len(klines_1m) < 2:
            print(f"Недостаточно минутных свечей для {symbol}")
            return None, None

        df_1h = self._klines_to_df(klines_1h)
        df_1m = self._klines_to_df(klines_1m)

        # Добавляем индикаторы
        df_1h = self._add_indicators(df_1h)
        df_1m = self._add_indicators(df_1m)

        buf1 = self._plot_hourly(df_1h, symbol)
        buf2 = self._plot_minutely(df_1m, symbol)
        return buf1, buf2

    def _klines_to_df(self, klines):
        df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'turnover'])
        df['timestamp'] = pd.to_datetime(df['timestamp'].astype(float), unit='ms')
        df['timestamp'] = df['timestamp'].dt.tz_localize('UTC').dt.tz_convert(self.msk_tz).dt.tz_localize(None)
        df[['open','high','low','close','volume']] = df[['open','high','low','close','volume']].astype(float)
        df.set_index('timestamp', inplace=True)
        return df

    def _add_indicators(self, df):
        # RSI
        df['rsi'] = ta.momentum.RSIIndicator(close=df['close'], window=14).rsi()
        # MACD
        macd = ta.trend.MACD(close=df['close'], window_slow=26, window_fast=12, window_sign=9)
        df['macd'] = macd.macd()          # линия MACD (DIF)
        df['macd_signal'] = macd.macd_signal()  # сигнальная линия (DEA)
        df['macd_diff'] = macd.macd_diff()      # гистограмма
        return df

    def _plot_hourly(self, df, symbol):
        """Часовой график: свечи + гистограмма MACD с линиями MACD и Signal, текст над нижней панелью"""
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True,
                                        gridspec_kw={'height_ratios': [3, 1], 'hspace': 0.15})
        fig.patch.set_facecolor('white')
        ax1.set_facecolor('white')
        ax2.set_facecolor('white')

        # --- Расчёт ширины свечи ---
        if len(df) > 1:
            time_diff = (df.index[-1] - df.index[0]) / len(df)
            candle_width = time_diff * 0.6
        else:
            candle_width = 0.0006

        # --- Рисуем свечи на ax1 ---
        for t, row in df.iterrows():
            color = 'limegreen' if row['close'] >= row['open'] else 'red'
            # Фитиль
            ax1.plot([t, t], [row['low'], row['high']], color='black', linewidth=0.8, zorder=1)
            # Тело
            body_bottom = min(row['open'], row['close'])
            body_height = abs(row['close'] - row['open'])
            rect = plt.Rectangle(
                (t - candle_width/2, body_bottom),
                candle_width,
                body_height,
                facecolor=color,
                edgecolor='black',
                linewidth=0.5,
                zorder=2
            )
            ax1.add_patch(rect)

        # Последние значения индикаторов
        last_close = df['close'].iloc[-1]
        last_rsi = df['rsi'].iloc[-1]
        last_macd = df['macd'].iloc[-1]
        last_signal = df['macd_signal'].iloc[-1]

        # Заголовок (включает RSI и цену)
        ax1.set_title(f"{symbol} (1 час), RSI: {last_rsi:.1f}%, последняя цена: {last_close:.4f}",
                      fontsize=14, fontweight='bold')
        ax1.set_ylabel('Price', fontsize=10)
        ax1.grid(True, linestyle='--', alpha=0.5)
        ax1.yaxis.set_major_locator(plt.MaxNLocator(8))
        ax1.tick_params(axis='y', labelsize=9)

        # --- Нижняя панель: гистограмма MACD и линии MACD, Signal ---
        # Гистограмма
        colors = ['green' if val >= 0 else 'red' for val in df['macd_diff']]
        ax2.bar(df.index, df['macd_diff'], color=colors, alpha=0.5, width=candle_width*0.8, align='center')
        # Линии MACD и Signal
        ax2.plot(df.index, df['macd'], color='blue', linewidth=1, label='MACD (DIF)')
        ax2.plot(df.index, df['macd_signal'], color='gold', linewidth=1, label='Signal (DEA)')
        ax2.axhline(y=0, color='black', linewidth=0.5)
        ax2.set_ylabel('MACD', fontsize=10)
        ax2.grid(True, linestyle='--', alpha=0.5)
        ax2.tick_params(axis='y', labelsize=8)
        ax2.legend(loc='upper left', fontsize=8)

        # --- Текст с MACD, DIF, DEA строго над нижней панелью ---
        bbox = ax2.get_position()  # позиция нижней панели в координатах фигуры
        x_text = 0.5                # центр по горизонтали
        y_text = bbox.y1 + 0.03     # выше на 3 мм (подобрано для чёткого разделения)
        fig.text(x_text, y_text, f"MACD: {last_macd:.4f}  DIF: {last_macd:.4f}  DEA: {last_signal:.4f}",
                 fontsize=11, ha='center', va='bottom',
                 color='black')  # без рамки

        # --- Настройка оси X (время) с интервалом 20 часов ---
        locator = mdates.HourLocator(interval=20)
        formatter = mdates.DateFormatter('%m/%d/%y %H:%M')
        ax2.xaxis.set_major_locator(locator)
        ax2.xaxis.set_major_formatter(formatter)
        ax2.xaxis.set_tick_params(labelsize=8, rotation=45)

        fig.autofmt_xdate()
        plt.subplots_adjust(bottom=0.15)

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=120, bbox_inches='tight')
        buf.seek(0)
        plt.close(fig)
        return buf

    def _plot_minutely(self, df, symbol):
        """Минутный график: только свечи, ось X с шагом 5 минут"""
        fig, ax = plt.subplots(figsize=(12, 6))
        fig.patch.set_facecolor('white')
        ax.set_facecolor('white')

        if len(df) > 1:
            time_diff = (df.index[-1] - df.index[0]) / len(df)
            candle_width = time_diff * 0.6
        else:
            candle_width = 0.0006

        for t, row in df.iterrows():
            color = 'limegreen' if row['close'] >= row['open'] else 'red'
            ax.plot([t, t], [row['low'], row['high']], color='black', linewidth=0.8, zorder=1)
            body_bottom = min(row['open'], row['close'])
            body_height = abs(row['close'] - row['open'])
            rect = plt.Rectangle(
                (t - candle_width/2, body_bottom),
                candle_width,
                body_height,
                facecolor=color,
                edgecolor='black',
                linewidth=0.5,
                zorder=2
            )
            ax.add_patch(rect)

        last_close = df['close'].iloc[-1]
        last_rsi = df['rsi'].iloc[-1]

        ax.set_title(f"{symbol} (1 минута), RSI: {last_rsi:.1f}%, последняя цена: {last_close:.4f}",
                     fontsize=14, fontweight='bold')
        ax.set_ylabel('Price', fontsize=10)
        ax.grid(True, linestyle='--', alpha=0.5)
        ax.yaxis.set_major_locator(plt.MaxNLocator(8))
        ax.tick_params(axis='y', labelsize=9)

        # Ось X с интервалом 5 минут
        locator = mdates.MinuteLocator(interval=5)
        formatter = mdates.DateFormatter('%H:%M')
        ax.xaxis.set_major_locator(locator)
        ax.xaxis.set_major_formatter(formatter)
        ax.xaxis.set_tick_params(labelsize=8, rotation=45)

        fig.autofmt_xdate()
        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=120, bbox_inches='tight')
        buf.seek(0)
        plt.close(fig)
        return buf

    async def close(self):
        if self.session:
            await self.session.close()