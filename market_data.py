# ================================================
# ETH-OMEGA - Motor de Datos de Mercado
# ================================================

import ccxt
import pandas as pd
from config import Config
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class MarketDataEngine:
    """Conexión a Binance y obtención de datos OHLCV."""

    def __init__(self):
        exchange_config = {
            "apiKey": Config.BINANCE_API_KEY,
            "secret": Config.BINANCE_SECRET,
            "enableRateLimit": True,
            "options": {"defaultType": "future"},
        }

        self.exchange = ccxt.binanceusdm(exchange_config)

        if Config.TESTNET_MODE:
            # Sustitución limpia de dominios para Demo Trading
            # Reemplazamos fapi.binance.com por testnet.binancefuture.com preservando rutas
            # CCXT añade automáticamente /fapi/v1 o /v1 según el método
            testnet_domain = 'https://testnet.binancefuture.com'
            for key in self.exchange.urls['api']:
                if isinstance(self.exchange.urls['api'][key], str):
                    self.exchange.urls['api'][key] = self.exchange.urls['api'][key].replace(
                        'https://fapi.binance.com', testnet_domain
                    ).replace(
                        'https://www.binance.com', testnet_domain
                    )
            
            # Desactivar carga de monedas de Spot
            self.exchange.has['fetchCurrencies'] = False

        logger.info("[SYSTEM] MarketDataEngine inicializado — "
                     f"{'TESTNET' if Config.TESTNET_MODE else 'PRODUCCIÓN'}")

    def fetch_ohlcv(self, symbol: str = None, timeframe: str = "15m",
                    limit: int = 300) -> pd.DataFrame:
        """Obtiene datos OHLCV de Binance y los devuelve como DataFrame."""
        symbol = symbol or Config.SYMBOL
        try:
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(
                ohlcv,
                columns=["timestamp", "open", "high", "low", "close", "volume"]
            )
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
            df.set_index("timestamp", inplace=True)
            df = df.astype(float)
            return df
        except Exception as e:
            logger.error(f"[SYSTEM] Error al obtener OHLCV: {e}")
            raise

    def get_ticker(self, symbol: str = None) -> dict:
        """Obtiene el ticker actual (precio bid/ask/last)."""
        symbol = symbol or Config.SYMBOL
        try:
            ticker = self.exchange.fetch_ticker(symbol)
            return {
                "symbol": symbol,
                "last": ticker["last"],
                "bid": ticker["bid"],
                "ask": ticker["ask"],
                "volume_24h": ticker.get("quoteVolume", 0),
            }
        except Exception as e:
            logger.error(f"[SYSTEM] Error al obtener ticker: {e}")
            raise

    def get_balance(self) -> dict:
        """Obtiene el saldo de la cuenta."""
        try:
            if Config.TESTNET_MODE:
                # En Demo Trading fapiPrivateV2GetAccount es lo más fiable
                balance_data = self.exchange.fapiPrivateV2GetAccount()
                usdt_balance = next((b for b in balance_data['assets'] if b['asset'] == 'USDT'), {})
                return {
                    "total": float(usdt_balance.get("walletBalance", 0)),
                    "free": float(usdt_balance.get("availableBalance", 0)),
                    "used": float(usdt_balance.get("walletBalance", 0)) - float(usdt_balance.get("availableBalance", 0)),
                }
            else:
                balance = self.exchange.fetch_balance()
                usdt = balance.get("USDT", {})
                return {
                    "total": usdt.get("total", 0),
                    "free": usdt.get("free", 0),
                    "used": usdt.get("used", 0),
                }
        except Exception as e:
            logger.error(f"[SYSTEM] Error al obtener balance: {e}")
            raise
