import os
from dotenv import load_dotenv
import ccxt
import requests

load_dotenv()

print(f"DEBUG: API Key cargada: {os.getenv('BINANCE_API_KEY')[:10]}...")

def test_binance():
    print("--- Test Binance Testnet ---")
    api_key = os.getenv("BINANCE_API_KEY")
    secret = os.getenv("BINANCE_SECRET")
    
    exchange = ccxt.binance({
        "apiKey": api_key,
        "secret": secret,
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
        "test": True,
    })
    
    try:
        ticker = exchange.fetch_ticker("ETH/USDT")
        print(f"[OK] Conexion a Binance exitosa. Precio ETH/USDT: {ticker['last']}")
        balance = exchange.fetch_balance()
        print(f"[OK] Balance USDT: {balance.get('USDT', {}).get('total', 0)}")
    except Exception as e:
        print(f"[ERROR] Error en Binance: {e}")

def test_perplexity():
    print("\n--- Test Perplexity API ---")
    api_key = os.getenv("PERPLEXITY_API_KEY")
    if not api_key:
        print("[WARN] No se encontro API key de Perplexity.")
        return

    url = "https://api.perplexity.ai/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "sonar",
        "messages": [
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Quick market sentiment for ETH/USD in one sentence."}
        ],
        "max_tokens": 50
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        data = response.json()
        print(f"[OK] Conexion a Perplexity exitosa: {data['choices'][0]['message']['content']}")
    except Exception as e:
        print(f"[ERROR] Error en Perplexity: {e}")

if __name__ == "__main__":
    test_binance()
    test_perplexity()
