# ================================================
# ETH-OMEGA - Configuración Central
# ================================================

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Configuración centralizada del sistema ETH-OMEGA."""

    # ── Binance ──────────────────────────────────────────
    BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
    BINANCE_SECRET = os.getenv("BINANCE_SECRET", "")
    TESTNET_MODE = os.getenv("TESTNET_MODE", "true").lower() == "true"

    # ── Perplexity ───────────────────────────────────────
    PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY", "")

    # ── General ──────────────────────────────────────────
    SYMBOL = "ETH/USDT"
    CAPITAL_PER_TRADE_PCT = 2.0          # % del capital por operación
    MAX_OPEN_POSITIONS = 3               # Posiciones simultáneas máximas
    MACRO_SCAN_INTERVAL_MIN = 15         # Minutos entre escaneos macro
    SELF_AUDIT_INTERVAL_HOURS = 24       # Horas entre auto-auditorías

    # ── Estrategia A: Trend Hunter (15m) ─────────────────
    class TrendHunter:
        TIMEFRAME = "15m"
        EMA_PERIOD = 200
        SUPERTREND_PERIOD = 10
        SUPERTREND_MULTIPLIER = 3.0
        RR_RATIO = 3.0                   # Riesgo:Recompensa 1:3
        WIN_RATE_TARGET = 0.33           # 33%
        ENABLED = True

    # ── Estrategia B: Mean Sniper (5m) ───────────────────
    class MeanSniper:
        TIMEFRAME = "5m"
        BB_PERIOD = 20
        BB_STD = 2.0
        RSI_PERIOD = 14
        RSI_OVERSOLD = 30
        RSI_OVERBOUGHT = 70
        RR_RATIO = 1.0                   # Riesgo:Recompensa 1:1
        WIN_RATE_TARGET = 0.66           # 66%
        ENABLED = True

    # ── Rutas de Archivos ────────────────────────────────
    LOG_DIR = "logs"
    DATA_DIR = "data"
    TRADE_HISTORY_FILE = "data/trade_history.csv"
    LOG_FILE = "logs/eth_omega.log"
    OPTIMIZER_LOG = "logs/optimizer.log"

    @classmethod
    def ensure_directories(cls):
        """Crea los directorios necesarios si no existen."""
        os.makedirs(cls.LOG_DIR, exist_ok=True)
        os.makedirs(cls.DATA_DIR, exist_ok=True)

    @classmethod
    def display(cls):
        """Muestra la configuración actual del sistema."""
        mode = "TESTNET" if cls.TESTNET_MODE else "PRODUCCION"
        macro = "OK - Activo" if cls.PERPLEXITY_API_KEY else "Sin API Key"
        print("=" * 58)
        print("   ETH-OMEGA - Sistema Hibrido de Trading Autonomo")
        print("=" * 58)
        print(f"   Modo:              {mode}")
        print(f"   Par:               {cls.SYMBOL}")
        print(f"   Capital/Trade:     {cls.CAPITAL_PER_TRADE_PCT}%")
        print(f"   Max Posiciones:    {cls.MAX_OPEN_POSITIONS}")
        print(f"   Intel Macro:       {macro}")
        print("-" * 58)
        print(f"   Trend Hunter:      {cls.TrendHunter.TIMEFRAME} | "
              f"EMA{cls.TrendHunter.EMA_PERIOD} + ST({cls.TrendHunter.SUPERTREND_PERIOD},"
              f"{cls.TrendHunter.SUPERTREND_MULTIPLIER}) | "
              f"RR 1:{cls.TrendHunter.RR_RATIO:.0f}")
        print(f"   Target Mean Sniper:    {cls.MeanSniper.TIMEFRAME} | "
              f"BB({cls.MeanSniper.BB_PERIOD},{cls.MeanSniper.BB_STD}) + "
              f"RSI({cls.MeanSniper.RSI_PERIOD}) | "
              f"RR 1:{cls.MeanSniper.RR_RATIO:.0f}")
        print("=" * 58)
