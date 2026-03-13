# ================================================
# ETH-OMEGA - Métricas de Hedge Fund
# ================================================

import os
import csv
import numpy as np
import pandas as pd
from datetime import datetime
from config import Config
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class HedgeFundMetrics:
    """
    Calcula y reporta métricas institucionales:
    - Sharpe Ratio
    - Max Drawdown
    - Profit Factor
    - Win Rate Real vs Objetivo
    """

    def __init__(self):
        self.trade_file = Config.TRADE_HISTORY_FILE
        Config.ensure_directories()
        self._init_csv()

    def _init_csv(self):
        """Inicializa el archivo CSV si no existe."""
        if not os.path.exists(self.trade_file):
            with open(self.trade_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "id", "strategy", "direction", "entry_price", "close_price",
                    "size", "sl", "tp", "pnl", "open_time", "close_time",
                    "close_reason", "macro_context"
                ])

    def record_trade(self, trade: dict):
        """Registra un trade cerrado en el CSV."""
        try:
            with open(self.trade_file, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    trade.get("id", ""),
                    trade.get("strategy", ""),
                    trade.get("direction", ""),
                    trade.get("entry_price", 0),
                    trade.get("close_price", 0),
                    trade.get("size", 0),
                    trade.get("sl", 0),
                    trade.get("tp", 0),
                    trade.get("pnl", 0),
                    trade.get("open_time", ""),
                    trade.get("close_time", ""),
                    trade.get("close_reason", ""),
                    trade.get("macro_context", "GREEN"),
                ])
            logger.debug(f"[METRICS] Trade registrado: PnL {trade.get('pnl', 0):+.4f}")
        except Exception as e:
            logger.error(f"[METRICS] Error registrando trade: {e}")

    def load_trades(self, strategy: str = None,
                    last_n_hours: int = None) -> pd.DataFrame:
        """
        Carga el historial de trades desde CSV.

        Args:
            strategy:      Filtrar por estrategia (opcional)
            last_n_hours:  Solo últimas N horas (opcional)
        """
        if not os.path.exists(self.trade_file):
            return pd.DataFrame()

        try:
            df = pd.read_csv(self.trade_file)
            if df.empty:
                return df

            if strategy:
                df = df[df["strategy"] == strategy]

            if last_n_hours and "close_time" in df.columns:
                cutoff = datetime.now() - pd.Timedelta(hours=last_n_hours)
                df["close_time"] = pd.to_datetime(df["close_time"])
                df = df[df["close_time"] >= cutoff]

            return df
        except Exception as e:
            logger.error(f"[METRICS] Error cargando trades: {e}")
            return pd.DataFrame()

    def sharpe_ratio(self, df: pd.DataFrame = None,
                     risk_free_rate: float = 0.0) -> float:
        """
        Calcula el Sharpe Ratio.
        Sharpe = (retorno medio - risk_free) / volatilidad de retornos
        """
        if df is None:
            df = self.load_trades()
        if df.empty or "pnl" not in df.columns:
            return 0.0

        returns = df["pnl"].values
        if len(returns) < 2:
            return 0.0

        mean_return = np.mean(returns)
        std_return = np.std(returns, ddof=1)

        if std_return == 0:
            return 0.0

        # Anualizado (asumiendo ~100 trades/mes)
        sharpe = (mean_return - risk_free_rate) / std_return
        return round(sharpe, 4)

    def max_drawdown(self, df: pd.DataFrame = None) -> dict:
        """
        Calcula el Max Drawdown.
        Máxima caída desde un pico de equity.
        """
        if df is None:
            df = self.load_trades()
        if df.empty or "pnl" not in df.columns:
            return {"max_drawdown_pct": 0.0, "max_drawdown_abs": 0.0}

        cumulative = df["pnl"].cumsum()
        peak = cumulative.cummax()
        drawdown = cumulative - peak

        max_dd = drawdown.min()
        peak_at_max_dd = peak[drawdown.idxmin()] if len(drawdown) > 0 else 0

        max_dd_pct = (
            (max_dd / peak_at_max_dd * 100) if peak_at_max_dd != 0 else 0.0
        )

        return {
            "max_drawdown_pct": round(max_dd_pct, 2),
            "max_drawdown_abs": round(max_dd, 4),
        }

    def profit_factor(self, df: pd.DataFrame = None) -> float:
        """
        Calcula el Profit Factor.
        PF = Ganancias brutas / Pérdidas brutas
        """
        if df is None:
            df = self.load_trades()
        if df.empty or "pnl" not in df.columns:
            return 0.0

        gross_profit = df[df["pnl"] > 0]["pnl"].sum()
        gross_loss = abs(df[df["pnl"] < 0]["pnl"].sum())

        if gross_loss == 0:
            return float("inf") if gross_profit > 0 else 0.0

        return round(gross_profit / gross_loss, 4)

    def win_rate(self, df: pd.DataFrame = None) -> dict:
        """
        Calcula el Win Rate real y lo compara con el objetivo.
        """
        if df is None:
            df = self.load_trades()

        result = {}

        for strategy, target in [
            ("TREND_HUNTER", Config.TrendHunter.WIN_RATE_TARGET),
            ("MEAN_SNIPER", Config.MeanSniper.WIN_RATE_TARGET),
        ]:
            strat_df = df[df["strategy"] == strategy] if not df.empty else df
            total = len(strat_df)

            if total == 0:
                result[strategy] = {
                    "total_trades": 0,
                    "wins": 0,
                    "win_rate_real": 0.0,
                    "win_rate_target": target,
                    "deviation": 0.0,
                }
                continue

            wins = len(strat_df[strat_df["pnl"] > 0])
            wr_real = wins / total

            result[strategy] = {
                "total_trades": total,
                "wins": wins,
                "win_rate_real": round(wr_real, 4),
                "win_rate_target": target,
                "deviation": round(wr_real - target, 4),
            }

        return result

    def generate_report(self) -> str:
        """Genera un reporte completo de métricas."""
        df = self.load_trades()
        total_trades = len(df)
        total_pnl = df["pnl"].sum() if not df.empty else 0

        sharpe = self.sharpe_ratio(df)
        mdd = self.max_drawdown(df)
        pf = self.profit_factor(df)
        wr = self.win_rate(df)

        report = []
        report.append("=" * 58)
        report.append("   📊 ETH-OMEGA — Reporte de Métricas")
        report.append("=" * 58)
        report.append(f"   Fecha:             {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        report.append(f"   Total Trades:      {total_trades}")
        report.append(f"   PnL Total:         {total_pnl:+.4f} USDT")
        report.append("-" * 58)
        report.append(f"   Sharpe Ratio:      {sharpe:.4f}")
        report.append(f"   Max Drawdown:      {mdd['max_drawdown_pct']:.2f}% "
                      f"({mdd['max_drawdown_abs']:+.4f} USDT)")
        report.append(f"   Profit Factor:     {pf:.4f}")
        report.append("-" * 58)

        for strategy_name, data in wr.items():
            emoji = "📈" if strategy_name == "TREND_HUNTER" else "🎯"
            deviation_emoji = "✅" if data["deviation"] >= 0 else "⚠️"
            report.append(
                f"   {emoji} {strategy_name}: "
                f"{data['win_rate_real']:.1%} real vs "
                f"{data['win_rate_target']:.1%} objetivo "
                f"{deviation_emoji} ({data['deviation']:+.1%})"
            )
            report.append(
                f"      Trades: {data['total_trades']} | "
                f"Wins: {data['wins']}"
            )

        report.append("=" * 58)

        report_text = "\n".join(report)

        # Imprimir y loguear
        print(report_text)
        logger.info(f"[METRICS] Reporte generado — "
                    f"Sharpe: {sharpe} | MDD: {mdd['max_drawdown_pct']:.2f}% | "
                    f"PF: {pf}")

        return report_text
