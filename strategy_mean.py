# ================================================
# ETH-OMEGA - Estrategia B: Mean Sniper
# ================================================
# Timeframe: 5m | Win Rate objetivo: 66% | RR 1:1
# Indicadores: Bandas de Bollinger (20,2) + RSI (14)
# ================================================

from config import Config
from indicators import calculate_bollinger_bands, calculate_rsi
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class MeanSniper:
    """
    Estrategia de reversión a la media.

    Señal LONG:  Precio toca BB inferior AND RSI < oversold
    Señal SHORT: Precio toca BB superior AND RSI > overbought
    SL: Distancia = ancho de banda / 2
    TP: Igual al SL (ratio 1:1), objetivo = media de BB
    """

    def __init__(self):
        self.name = "MEAN_SNIPER"
        self.cfg = Config.MeanSniper
        self.enabled = self.cfg.ENABLED
        self.active = True  # Puede ser pausado por inteligencia macro

        # Parámetros dinámicos (pueden ser ajustados por el optimizador)
        self.rsi_oversold = self.cfg.RSI_OVERSOLD
        self.rsi_overbought = self.cfg.RSI_OVERBOUGHT

    def evaluate(self, df) -> dict | None:
        """
        Evalúa si hay señal de reversión a la media.

        Args:
            df: DataFrame con columnas OHLCV

        Returns:
            dict con señal o None
        """
        if not self.enabled or not self.active:
            if not self.active:
                logger.debug("[MEAN_SNIPER] Pausado por filtro macro")
            return None

        # Calcular indicadores
        df = calculate_bollinger_bands(
            df.copy(), self.cfg.BB_PERIOD, self.cfg.BB_STD
        )
        df = calculate_rsi(df, self.cfg.RSI_PERIOD)

        # Necesitamos suficientes datos
        if len(df) < self.cfg.BB_PERIOD + 5:
            return None

        current = df.iloc[-1]
        price = current["close"]
        bb_upper = current["bb_upper"]
        bb_lower = current["bb_lower"]
        bb_middle = current["bb_middle"]
        rsi = current["rsi"]

        # Ancho de banda para cálculo del SL
        band_width = bb_upper - bb_lower
        sl_distance = band_width / 2

        signal = None

        # ── SEÑAL LONG (reversión desde sobreventa) ─────
        if price <= bb_lower and rsi < self.rsi_oversold:
            # Confianza: más baja la RSI, más confianza
            confidence = min(0.95, 0.5 + (self.rsi_oversold - rsi) / 100)

            signal = {
                "strategy": self.name,
                "direction": "LONG",
                "entry": price,
                "sl": price - sl_distance,
                "tp": bb_middle,  # Objetivo = media de BB
                "confidence": round(confidence, 2),
                "reason": (
                    f"Precio ({price:.2f}) en BB inferior ({bb_lower:.2f}) | "
                    f"RSI: {rsi:.1f} < {self.rsi_oversold} | "
                    f"Objetivo: media BB ({bb_middle:.2f})"
                ),
            }

        # ── SEÑAL SHORT (reversión desde sobrecompra) ───
        elif price >= bb_upper and rsi > self.rsi_overbought:
            confidence = min(0.95, 0.5 + (rsi - self.rsi_overbought) / 100)

            signal = {
                "strategy": self.name,
                "direction": "SHORT",
                "entry": price,
                "sl": price + sl_distance,
                "tp": bb_middle,
                "confidence": round(confidence, 2),
                "reason": (
                    f"Precio ({price:.2f}) en BB superior ({bb_upper:.2f}) | "
                    f"RSI: {rsi:.1f} > {self.rsi_overbought} | "
                    f"Objetivo: media BB ({bb_middle:.2f})"
                ),
            }

        if signal:
            LoggerSystem.trade_log(
                self.name, signal["direction"], "PENDING",
                signal["confidence"], signal["reason"]
            )

        return signal

    def pause(self):
        """Pausa la estrategia (llamado por inteligencia macro)."""
        self.active = False
        logger.warning("[MEAN_SNIPER] ⏸️  Estrategia PAUSADA por filtro macro")

    def resume(self):
        """Reanuda la estrategia."""
        self.active = True
        logger.info("[MEAN_SNIPER] ▶️  Estrategia REANUDADA")

    def update_rsi_levels(self, oversold: int, overbought: int):
        """
        Actualiza los niveles de RSI (usado por el optimizador).

        Args:
            oversold:   Nuevo nivel de sobreventa (ej. 25)
            overbought: Nuevo nivel de sobrecompra (ej. 75)
        """
        old_os, old_ob = self.rsi_oversold, self.rsi_overbought
        self.rsi_oversold = max(10, min(45, oversold))
        self.rsi_overbought = max(55, min(90, overbought))
        LoggerSystem.optimizer_log(
            f"RSI actualizado: Oversold {old_os}→{self.rsi_oversold} | "
            f"Overbought {old_ob}→{self.rsi_overbought}"
        )
