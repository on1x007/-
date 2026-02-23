# bybit_client.py

import asyncio

import json

import aiohttp

import websockets

import time



class BybitClient:

    def __init__(self, analyzer):

        self.analyzer = analyzer

        self.ws_url = "wss://stream.bybit.com/v5/public/linear"

        self.rest_url = "https://api.bybit.com/v5/market/instruments-info"

        self.running = False

        self.symbols = []

        self.ws = None

        self.ping_interval = 20

        self.trade_count = 0

        self.last_print = time.time()



    async def fetch_symbols(self):

        params = {"category": "linear", "status": "Trading"}

        async with aiohttp.ClientSession() as session:

            async with session.get(self.rest_url, params=params) as resp:

                if resp.status != 200:

                    print(f"Bybit REST error: {resp.status}")

                    return []

                data = await resp.json()

                if data.get("retCode") != 0:

                    print(f"Bybit API error: {data}")

                    return []

                instruments = data["result"]["list"]

                symbols = [item["symbol"] for item in instruments if item["quoteCoin"] == "USDT"]

                print(f"Bybit: получено {len(symbols)} USDT-фьючерсов")

                return symbols



    async def start(self):

        while True:

            try:

                await self.run()

            except Exception as e:

                print(f"Bybit client crashed: {e}, переподключение через 5 секунд...")

                await asyncio.sleep(5)



    async def run(self):

        self.symbols = await self.fetch_symbols()

        if not self.symbols:

            print("Bybit: нет символов для подписки, ждём...")

            await asyncio.sleep(30)

            return



        self.running = True

        async with websockets.connect(self.ws_url) as ws:

            self.ws = ws

            batch_size = 10

            for i in range(0, len(self.symbols), batch_size):

                batch = self.symbols[i:i+batch_size]

                args = [f"publicTrade.{symbol}" for symbol in batch]

                subscribe_msg = {"op": "subscribe", "args": args}

                await ws.send(json.dumps(subscribe_msg))

                print(f"Bybit: подписались на {len(batch)} символов")

                await asyncio.sleep(0.5)



            ping_task = asyncio.create_task(self._ping_loop())

            stats_task = asyncio.create_task(self._stats_loop())



            try:

                while self.running:

                    try:

                        message = await asyncio.wait_for(ws.recv(), timeout=1)

                        await self._handle_message(message)

                    except asyncio.TimeoutError:

                        continue

            except websockets.exceptions.ConnectionClosed as e:

                print(f"Bybit WebSocket закрыт: {e}")

            finally:

                ping_task.cancel()

                stats_task.cancel()

                self.running = False



    async def _ping_loop(self):

        while self.running:

            try:

                if self.ws:

                    await self.ws.ping()

                await asyncio.sleep(self.ping_interval)

            except Exception as e:

                print(f"Ошибка при отправке ping: {e}")

                break



    async def _stats_loop(self):

        while self.running:

            await asyncio.sleep(60)

            now = time.time()

            elapsed = now - self.last_print

            print(f"Статистика: получено {self.trade_count} сделок за последние {elapsed:.0f} сек")

            self.trade_count = 0

            self.last_print = now



    async def _handle_message(self, message):

        data = json.loads(message)

        if 'topic' in data and data['topic'].startswith('publicTrade'):

            if 'data' in data:

                trades = data['data']

                self.trade_count += len(trades)

                for trade in trades:

                    symbol = trade['s']

                    price = float(trade['p'])

                    volume = float(trade['v'])

                    side = trade['S']

                    timestamp = trade['T'] / 1000

                    await self.analyzer.process_trade(

                        exchange='bybit',

                        symbol=symbol,

                        price=price,

                        volume=volume,

                        side=side,

                        timestamp=timestamp

                    )

