import asyncio
import time
import hmac
import hashlib
import json
import websockets
from telegram import Bot

TELEGRAM_TOKEN = ""
CHAT_ID =   
API_KEY = ""
SECRET_KEY = b""
FUTURE_SYMBOLS = ["BTC_USDT", "ETH_USDT", "CARDS_USDT"]  
# =============================================

bot = Bot(token=TELEGRAM_TOKEN)

async def send_message(text):
    try:
        await bot.send_message(chat_id=CHAT_ID, text=text)
    except Exception as e:
        print(f"Ошибка при отправке сообщения: {e}")

def make_signature(api_key, secret_key, req_time):
    """Создаём подпись для авторизации"""
    msg = f"{api_key}{req_time}"
    return hmac.new(secret_key, msg.encode(), hashlib.sha256).hexdigest()

async def listen_private():
    uri = "wss://contract.mexc.com/edge"

    while True: 
        try:
            async with websockets.connect(uri, ping_interval=15, ping_timeout=10) as ws:
                req_time = int(time.time() * 1000)
                signature = make_signature(API_KEY, SECRET_KEY, req_time)

                # Авторизация
                await ws.send(json.dumps({
                    "method": "login",
                    "param": {
                        "apiKey": API_KEY,
                        "reqTime": req_time,
                        "signature": signature
                    }
                }))

                for symbol in FUTURE_SYMBOLS:
                    await ws.send(json.dumps({
                        "method": "sub.personal.order",
                        "param": {"symbol": symbol}
                    }))

                print("Бот подключен. Ожидание сделок...")

                while True: 
                    try:
                        resp = await ws.recv()
                        print(f"Получен ответ: {resp}")
                        
                        try:
                            data = json.loads(resp)
                        except Exception as e:
                            print(f"Ошибка обработки JSON: {e}")

                        if data.get("channel") == "push.personal.order":
                            trade = data.get("data", {})
                            if not trade:
                                continue  

                            print(f"Получены данные сделки: {trade}")

                            side = "SHORT" if trade.get("side") == 2 else "LONG"  
                            symbol = trade.get("symbol")
                            volume = trade.get("vol") or trade.get("size") or trade.get("amount")  
                            price = trade.get("price")
                            liquidation_price = trade.get("liqPrice", "Не указано")
                            leverage = trade.get("leverage", "x1")
                            pl = trade.get("realised", 0) 

                            if price and volume:
                                volume_in_usd = (volume * price) / 10 

                            # Логируем, какой объем мы нашли
                            print(f"Объем сделки в токенах: {volume}")
                            print(f"Объем сделки в долларах: {volume_in_usd}")

                            if symbol and volume_in_usd and price:
                                text = f"#{symbol} {side}\n\n"
                                text += f"Объем: {volume_in_usd:.2f}$\n"  
                                text += f"Точка входа: {price}$\n"
                                text += f"Плечо: {leverage}\n"
                                text += f"Цена ликвидации: {liquidation_price}\n"
                                text += f"P&L: {pl} \n"


                                await send_message(text)
                            else:
                                print(f"Пропущена сделка, недостаточно данных: {trade}")
                                text += f"Пропущена сделка, недостаточно данных: {trade}"

                    except websockets.ConnectionClosed:
                        print("Соединение закрылось, переподключение...")
                        break  
        except Exception as e:
            print(f"Ошибка подключения: {e}, переподключаемся через 5 секунд...")
            await asyncio.sleep(5)

async def main():
    while True:
        await listen_private()

asyncio.run(main())


