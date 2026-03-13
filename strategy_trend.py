# ================================================
# ETH-OMEGA - Estrategia A: Trend Hunter
# ================================================
# Timeframe: 15m | Win Rate objetivo: 33% | RR 1:3
# Indicadores: EMA 200 + Supertrend (10, 3)
# ================================================

from config import Config
from indicators import calculate_ema, calculate_supertrend
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class TrendHunter:
    """
    Estrategia de seguimiento de tendencia.

    Señal LONG:  Precio > EMA200 AND Supertrend cambia a alcista
    Señal SHORT: Precio < EMA200 AND Supertrend cambia a bajista
    SL: Nivel del Supertrend
    TP: 3x la distancia del SL (ratio 1:3)
    """

    def __init__(self):
        self.name = "TREND_HUNTER"
        self.cfg = Config.TrendHunter
        self.enabled = self.cfg.ENABLED
        self.sl_tightening = 1.0  # Factor de ajuste del SL (1.0 = normal)

    def evaluate(self, df) -> dict | None:
        """
        Evalúa si hay señal de trading en los datos.

        Args:
            df: DataFrame con columnas OHLCV

        Returns:
            dict con señal o None si no hay señal válida
            {
                'strategy': str,
                'direction': 'LONG' | 'SHORT',
                'entry': float,
                'sl': float,
                'tp': float,
                'confidence': float,
                'reason': str
            }
        """
        if not self.enabled:
            return None

        # Calcular indicadores
        df = calculate_ema(df.copy(), self.cfg.EMA_PERIOD)
        df = calculate_supertrend(
            df, self.cfg.SUPERTREND_PERIOD, self.cfg.SUPERTREND_MULTIPLIER
        )

        # Necesitamos al menos 2 velas para detectar cambio de dirección
        if len(df) < self.cfg.EMA_PERIOD + 2:
            return None

        # Últimas dos velas
        current = df.iloc[-1]
        previous = df.iloc[-2]

        ema_col = f"ema_{self.cfg.EMA_PERIOD}"
        price = current["close"]
        ema_val = current[ema_col]
        st_val = current["supertrend"]
        st_dir = current["supertrend_direction"]
        prev_dir = previous["supertrend_direction"]

        # Detectar cambio de dirección del Supertrend
        direction_changed = (st_dir != prev_dir) and (prev_dir != 0)

        if not direction_changed:
            return None

        signal = None

        # ── SEÑAL LONG ──────────────────────────────────
        if st_dir == 1 and price > ema_val:
            sl_distance = abs(price - st_val) * self.sl_tightening
            tp_distance = sl_distance * self.cfg.RR_RATIO

            # Confianza basada en distancia al EMA
            ema_distance_pct = abs(price - ema_val) / price
            confidence = min(0.9, 0.5 + ema_distance_pct * 10)

            signal = {
                "strategy": self.name,
                "direction": "LONG",
                "entry": price,
                "sl": price - sl_distance,
                "tp": price + tp_distance,
                "confidence": round(confidence, 2),
                "reason": (
                    f"Supertrend giró alcista | Precio ({price:.2f}) > "
                    f"EMA{self.cfg.EMA_PERIOD} ({ema_val:.2f}) | "
                    f"SL: {price - sl_distance:.2f} | "
                    f"TP: {price + tp_distance:.2f}"
                ),
            }

        # ── SEÑAL SHORT ─────────────────────────────────
        elif st_dir == -1 and price < ema_val:
            sl_distance = abs(price - st_val) * self.sl_tightening
            tp_distance = sl_distance * self.cfg.RR_RATIO

            ema_distance_pct = abs(price - ema_val) / price
            confidence = min(0.9, 0.5 + ema_distance_pct * 10)

            signal = {
                "strategy": self.name,
                "direction": "SHORT",
                "entry": price,
                "sl": price + sl_distance,
                "tp": price - tp_distance,
                "confidence": round(confidence, 2),
                "reason": (
                    f"Supertrend giró bajista | Precio ({price:.2f}) < "
                    f"EMA{self.cfg.EMA_PERIOD} ({ema_val:.2f}) | "
                    f"SL: {price + sl_distance:.2f} | "
                    f"TP: {price - tp_distance:.2f}"
                ),
            }

        if signal:
            LoggerSystem.trade_log(
                self.name, signal["direction"], "PENDING",
                signal["confidence"], signal["reason"]
            )

        return signal

    def tighten_stop_loss(self, factor: float = 0.7):
        """
        Ajusta el SL más cerca del precio (para eventos macro RED).
        factor < 1.0 = SL más ajustado.
        """
        self.sl_tightening = max(0.3, min(1.0, factor))
        logger.info(f"[TREND_HUNTER] SL tightening ajustado a {self.sl_tightening:.2f}")

    def reset_stop_loss(self):
        """Restaura el SL a su valor normal."""
        self.sl_tightening = 1.0
        logger.info("[TREND_HUNTER] SL tightening restaurado a 1.0")
