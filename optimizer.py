# ================================================
# ETH-OMEGA - Auto-Optimización (Self-Audit)
# ================================================

import json
import os
from datetime import datetime
from config import Config
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class SelfOptimizer:
    """
    Bucle de auto-optimización cada 24 horas.

    1. Analiza trades perdedores del día
    2. Cruza fallos con contexto macro
    3. Propone ajustes de parámetros
    4. Aplica cambios dinámicamente (sin romper estructura)
    """

    # Límites de ajuste por ciclo (±20% máximo)
    MAX_ADJUSTMENT_PCT = 0.20

    def __init__(self, trend_hunter, mean_sniper, metrics):
        """
        Args:
            trend_hunter:  Instancia de TrendHunter
            mean_sniper:   Instancia de MeanSniper
            metrics:       Instancia de HedgeFundMetrics
        """
        self.trend = trend_hunter
        self.mean = mean_sniper
        self.metrics = metrics
        self.adjustment_log = []  # Historial de ajustes

        # Log de optimización
        Config.ensure_directories()

    def self_audit(self) -> dict:
        """
        Ejecuta el ciclo completo de auto-auditoría.

        Returns:
            dict con análisis y ajustes propuestos/aplicados
        """
        LoggerSystem.optimizer_log("═" * 40)
        LoggerSystem.optimizer_log("Iniciando Self-Audit de 24h...")
        LoggerSystem.optimizer_log("═" * 40)

        # 1. Cargar trades de las últimas 24h
        df = self.metrics.load_trades(last_n_hours=24)

        if df.empty:
            LoggerSystem.optimizer_log("No hay trades en las últimas 24h. "
                                       "Sin ajustes necesarios.")
            return {"status": "no_trades", "adjustments": []}

        # 2. Analizar trades perdedores
        losers = df[df["pnl"] < 0] if "pnl" in df.columns else df.head(0)
        winners = df[df["pnl"] > 0] if "pnl" in df.columns else df.head(0)

        analysis = {
            "total_trades": len(df),
            "winners": len(winners),
            "losers": len(losers),
            "total_pnl": df["pnl"].sum() if "pnl" in df.columns else 0,
            "avg_loss": losers["pnl"].mean() if len(losers) > 0 else 0,
            "avg_win": winners["pnl"].mean() if len(winners) > 0 else 0,
        }

        LoggerSystem.optimizer_log(
            f"Análisis: {analysis['total_trades']} trades | "
            f"✅ {analysis['winners']} wins | "
            f"❌ {analysis['losers']} losses | "
            f"PnL: {analysis['total_pnl']:+.4f} USDT"
        )

        # 3. Análisis por estrategia y contexto macro
        adjustments = []

        # ── Análisis TREND HUNTER ───────────────────────
        trend_df = df[df["strategy"] == "TREND_HUNTER"] if "strategy" in df.columns else df.head(0)
        if len(trend_df) > 0:
            trend_adj = self._analyze_trend_losses(trend_df)
            if trend_adj:
                adjustments.extend(trend_adj)

        # ── Análisis MEAN SNIPER ────────────────────────
        mean_df = df[df["strategy"] == "MEAN_SNIPER"] if "strategy" in df.columns else df.head(0)
        if len(mean_df) > 0:
            mean_adj = self._analyze_mean_losses(mean_df)
            if mean_adj:
                adjustments.extend(mean_adj)

        # 4. Aplicar ajustes
        applied = self._apply_adjustments(adjustments)

        # 5. Registrar en log
        audit_result = {
            "timestamp": datetime.now().isoformat(),
            "analysis": analysis,
            "adjustments_proposed": len(adjustments),
            "adjustments_applied": len(applied),
            "details": applied,
        }

        self._save_audit_log(audit_result)

        LoggerSystem.optimizer_log(
            f"Self-Audit completado: {len(applied)} ajustes aplicados"
        )
        LoggerSystem.optimizer_log("═" * 40)

        return audit_result

    def _analyze_trend_losses(self, df) -> list:
        """Analiza pérdidas del Trend Hunter y propone ajustes."""
        adjustments = []
        losers = df[df["pnl"] < 0] if "pnl" in df.columns else df.head(0)

        if len(losers) == 0:
            return adjustments

        total = len(df)
        loss_rate = len(losers) / total

        # Si el win rate es mucho peor que el objetivo
        if loss_rate > (1 - Config.TrendHunter.WIN_RATE_TARGET + 0.15):
            # Verificar si las pérdidas fueron en contexto macro RED
            macro_losses = 0
            if "macro_context" in losers.columns:
                macro_losses = len(
                    losers[losers["macro_context"].isin(["RED", "YELLOW"])]
                )

            if macro_losses > len(losers) * 0.5:
                # Más del 50% de las pérdidas en contexto macro adverso
                adjustments.append({
                    "strategy": "TREND_HUNTER",
                    "parameter": "sl_tightening",
                    "old_value": self.trend.sl_tightening,
                    "new_value": max(0.5, self.trend.sl_tightening * 0.85),
                    "reason": (
                        f"{macro_losses}/{len(losers)} pérdidas en contexto macro "
                        f"adverso — ajustando SL más cerca"
                    ),
                })
            else:
                LoggerSystem.optimizer_log(
                    f"[TREND] Loss rate alto ({loss_rate:.1%}) pero sin "
                    f"correlación macro clara. Monitoreando."
                )

        return adjustments

    def _analyze_mean_losses(self, df) -> list:
        """Analiza pérdidas del Mean Sniper y propone ajustes."""
        adjustments = []
        losers = df[df["pnl"] < 0] if "pnl" in df.columns else df.head(0)

        if len(losers) == 0:
            return adjustments

        total = len(df)
        win_rate = 1 - (len(losers) / total)

        # Si el win rate es mucho peor que el objetivo (66%)
        if win_rate < Config.MeanSniper.WIN_RATE_TARGET - 0.1:
            # Verificar contexto macro
            macro_losses = 0
            if "macro_context" in losers.columns:
                macro_losses = len(
                    losers[losers["macro_context"].isin(["RED", "YELLOW"])]
                )

            if macro_losses > len(losers) * 0.4:
                # Falsos positivos de RSI por volatilidad macro
                # Ajustar RSI oversold más abajo y overbought más arriba
                new_oversold = max(
                    15,
                    int(self.mean.rsi_oversold * (1 - self.MAX_ADJUSTMENT_PCT))
                )
                new_overbought = min(
                    85,
                    int(self.mean.rsi_overbought * (1 + self.MAX_ADJUSTMENT_PCT))
                )

                adjustments.append({
                    "strategy": "MEAN_SNIPER",
                    "parameter": "rsi_oversold",
                    "old_value": self.mean.rsi_oversold,
                    "new_value": new_oversold,
                    "reason": (
                        f"RSI en {self.mean.rsi_oversold} dando falsos positivos "
                        f"por volatilidad macro — bajando a {new_oversold}"
                    ),
                })
                adjustments.append({
                    "strategy": "MEAN_SNIPER",
                    "parameter": "rsi_overbought",
                    "old_value": self.mean.rsi_overbought,
                    "new_value": new_overbought,
                    "reason": (
                        f"RSI en {self.mean.rsi_overbought} dando falsos positivos "
                        f"— subiendo a {new_overbought}"
                    ),
                })
            else:
                LoggerSystem.optimizer_log(
                    f"[MEAN] Win rate bajo ({win_rate:.1%}) sin correlación "
                    f"macro. Revisión manual recomendada."
                )

        return adjustments

    def _apply_adjustments(self, adjustments: list) -> list:
        """Aplica los ajustes propuestos de forma segura."""
        applied = []

        for adj in adjustments:
            try:
                strategy = adj["strategy"]
                param = adj["parameter"]
                new_val = adj["new_value"]

                if strategy == "TREND_HUNTER":
                    if param == "sl_tightening":
                        self.trend.tighten_stop_loss(new_val)

                elif strategy == "MEAN_SNIPER":
                    if param == "rsi_oversold":
                        self.mean.update_rsi_levels(
                            new_val, self.mean.rsi_overbought
                        )
                    elif param == "rsi_overbought":
                        self.mean.update_rsi_levels(
                            self.mean.rsi_oversold, new_val
                        )

                LoggerSystem.optimizer_log(
                    f"✅ Ajuste aplicado: [{strategy}] {param} = "
                    f"{adj['old_value']} → {new_val} | "
                    f"Razón: {adj['reason']}"
                )
                applied.append(adj)

            except Exception as e:
                LoggerSystem.optimizer_log(
                    f"❌ Error aplicando ajuste [{adj['strategy']}] "
                    f"{adj['parameter']}: {e}"
                )

        return applied

    def _save_audit_log(self, audit: dict):
        """Guarda el resultado de la auditoría en archivo."""
        log_file = Config.OPTIMIZER_LOG
        try:
            # Añadir al log existente
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"\n{'='*60}\n")
                f.write(f"Self-Audit: {audit['timestamp']}\n")
                f.write(f"{'='*60}\n")
                f.write(json.dumps(audit, indent=2, default=str))
                f.write("\n")
        except Exception as e:
            logger.error(f"[OPTIMIZER] Error guardando log: {e}")

    def get_current_params(self) -> dict:
        """Devuelve los parámetros actuales (incluidos ajustes dinámicos)."""
        return {
            "TREND_HUNTER": {
                "sl_tightening": self.trend.sl_tightening,
                "ema_period": Config.TrendHunter.EMA_PERIOD,
                "supertrend_period": Config.TrendHunter.SUPERTREND_PERIOD,
                "supertrend_multiplier": Config.TrendHunter.SUPERTREND_MULTIPLIER,
                "rr_ratio": Config.TrendHunter.RR_RATIO,
            },
            "MEAN_SNIPER": {
                "rsi_oversold": self.mean.rsi_oversold,
                "rsi_overbought": self.mean.rsi_overbought,
                "bb_period": Config.MeanSniper.BB_PERIOD,
                "bb_std": Config.MeanSniper.BB_STD,
                "rr_ratio": Config.MeanSniper.RR_RATIO,
            },
        }
