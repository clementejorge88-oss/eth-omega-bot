import os
from dotenv import load_dotenv
import ccxt

load_dotenv()

def debug_urls():
    print("--- Debugging Binance CCXT Endpoints ---")
    api_key = os.getenv("BINANCE_API_KEY")
    secret = os.getenv("BINANCE_SECRET")
    
    # 1. Probar Futuros Testnet (Modo nativo)
    print("\n[1] Probando Futures Testnet (default custom)...")
    exchange = ccxt.binance({
        "apiKey": api_key,
        "secret": secret,
        "options": {"defaultType": "future"},
    })
    exchange.set_sandbox_mode(True)
    print(f"URL Public: {exchange.urls['api']['public']}")
    print(f"URL Private: {exchange.urls['api']['private']}")
    try:
        ticker = exchange.fetch_ticker("ETH/USDT")
        print(">> Exito en Futures Testnet!")
    except Exception as e:
        print(f">> Fallo: {e}")

    # 2. Probar Spot Testnet
    print("\n[2] Probando Spot Testnet...")
    exchange_spot = ccxt.binance({
        "apiKey": api_key,
        "secret": secret,
    })
    exchange_spot.set_sandbox_mode(True)
    print(f"URL Public: {exchange_spot.urls['api']['public']}")
    try:
        ticker = exchange_spot.fetch_ticker("BTC/USDT")
        print(">> Exito en Spot Testnet!")
    except Exception as e:
        print(f">> Fallo: {e}")

    # 3. Probar URLs de Demo Trading actuales
    print("\n[3] Probando URLs de Demo Trading (fapi)...")
    exchange_demo = ccxt.binance({
        "apiKey": api_key,
        "secret": secret,
    })
    # URLs manuales para el nuevo Demo Trading de Binance
    exchange_demo.urls['api']['public'] = 'https://testnet.binancefuture.com/fapi/v1'
    exchange_demo.urls['api']['private'] = 'https://testnet.binancefuture.com/fapi/v1'
    
    try:
        # En demo trading a veces se usa fapi directamente
        ticker = exchange_demo.fapiPublicGetTickerPrice({"symbol": "ETHUSDT"})
        print(f">> Exito en Demo Trading! Precio: {ticker['price']}")
    except Exception as e:
        print(f">> Fallo: {e}")

if __name__ == "__main__":
    debug_urls()
