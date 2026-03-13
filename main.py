# ================================================
# ETH-OMEGA - Orquestador Principal
# ================================================
# Sistema Híbrido de Trading Autónomo para ETH/USDT
# ================================================

import time
import signal as sig
import schedule
from datetime import datetime
from config import Config
from market_data import MarketDataEngine
from strategy_trend import TrendHunter
from strategy_mean import MeanSniper
from execution import ExecutionEngine
from macro_intel import MacroIntelligence
from metrics import HedgeFundMetrics
from optimizer import SelfOptimizer
from logger_system import LoggerSystem
from dashboard_server import start_dashboard, update_dashboard

logger = LoggerSystem.get_logger()

# ── Variable global para shutdown limpio ─────────────
running = True


def graceful_shutdown(signum, frame):
    """Maneja Ctrl+C para un cierre limpio."""
    global running
    running = False
    LoggerSystem.system_log("Senal de parada recibida. Cerrando...")


class ETHOmega:
    """Orquestador principal del sistema ETH-OMEGA."""

    def __init__(self):
        Config.ensure_directories()
        Config.display()

        LoggerSystem.system_log("Inicializando módulos...")

        # ── Core ─────────────────────────────────────────
        self.market = MarketDataEngine()
        self.trend_hunter = TrendHunter()
        self.mean_sniper = MeanSniper()
        self.execution = ExecutionEngine(self.market.exchange)
        self.macro = MacroIntelligence()
        self.metrics = HedgeFundMetrics()
        self.optimizer = SelfOptimizer(
            self.trend_hunter, self.mean_sniper, self.metrics
        )

        # -- Dashboard ------------------------------------
        # Iniciar Dashboard en puerto 5050
        start_dashboard(port=5050)
        self.recent_signals = []

        # -- Estado ---------------------------------------
        self.current_macro_state = "GREEN"

        LoggerSystem.system_log("Todos los modulos inicializados [OK]")

    def evaluate_trend_hunter(self):
        """Evalúa la estrategia Trend Hunter (cada 15 min)."""
        try:
            LoggerSystem.system_log("Evaluando Trend Hunter...")

            df = self.market.fetch_ohlcv(
                timeframe=Config.TrendHunter.TIMEFRAME,
                limit=300
            )

            signal = self.trend_hunter.evaluate(df)

            if signal:
                LoggerSystem.trade_log(
                    "TREND_HUNTER", signal["direction"],
                    self.current_macro_state, signal["confidence"],
                    f"Señal detectada — {signal['reason']}"
                )
                self.recent_signals.append({
                    "strategy": "TREND_HUNTER",
                    "direction": signal["direction"],
                    "confidence": signal["confidence"],
                    "reason": signal["reason"],
                    "timestamp": datetime.now().strftime('%H:%M:%S')
                })

                # Ejecutar si la confianza es suficiente
                if signal["confidence"] >= 0.4:
                    position = self.execution.open_position(signal)
                    if position:
                        # Registrar contexto macro en la posición
                        position["macro_context"] = self.current_macro_state
                else:
                    LoggerSystem.trade_log(
                        "TREND_HUNTER", "SKIP",
                        self.current_macro_state, signal["confidence"],
                        f"Confianza insuficiente ({signal['confidence']:.0%})"
                    )
            else:
                logger.debug("[TREND_HUNTER] Sin señal en este ciclo")

        except Exception as e:
            logger.error(f"[TREND_HUNTER] Error en evaluación: {e}")

    def evaluate_mean_sniper(self):
        """Evalúa la estrategia Mean Sniper (cada 5 min)."""
        try:
            LoggerSystem.system_log("🎯 Evaluando Mean Sniper...")

            df = self.market.fetch_ohlcv(
                timeframe=Config.MeanSniper.TIMEFRAME,
                limit=100
            )

            signal = self.mean_sniper.evaluate(df)

            if signal:
                LoggerSystem.trade_log(
                    "MEAN_SNIPER", signal["direction"],
                    self.current_macro_state, signal["confidence"],
                    f"Señal detectada — {signal['reason']}"
                )
                self.recent_signals.append({
                    "strategy": "MEAN_SNIPER",
                    "direction": signal["direction"],
                    "confidence": signal["confidence"],
                    "reason": signal["reason"],
                    "timestamp": datetime.now().strftime('%H:%M:%S')
                })

                if signal["confidence"] >= 0.45:
                    position = self.execution.open_position(signal)
                    if position:
                        position["macro_context"] = self.current_macro_state
                else:
                    LoggerSystem.trade_log(
                        "MEAN_SNIPER", "SKIP",
                        self.current_macro_state, signal["confidence"],
                        f"Confianza insuficiente ({signal['confidence']:.0%})"
                    )
            else:
                logger.debug("[MEAN_SNIPER] Sin señal en este ciclo")

        except Exception as e:
            logger.error(f"[MEAN_SNIPER] Error en evaluación: {e}")

    def scan_macro(self):
        """Escanea noticias macro y ajusta las estrategias."""
        try:
            LoggerSystem.system_log("Escaneando inteligencia macro...")

            result = self.macro.scan_news()
            new_impact = result["impact"]
            old_impact = self.current_macro_state

            self.current_macro_state = new_impact

            # Si el impacto cambió, tomar acciones
            if new_impact != old_impact:
                LoggerSystem.macro_log(
                    new_impact,
                    f"Cambio de nivel: {old_impact} → {new_impact} | "
                    f"Acción: {result['action']}"
                )

                self._apply_macro_actions(new_impact, old_impact)

        except Exception as e:
            logger.error(f"[MACRO] Error en escaneo macro: {e}")

    def _apply_macro_actions(self, new_impact: str, old_impact: str):
        """Aplica acciones según el nivel de impacto macro."""

        # ── BLACK SWAN → PANIC BUTTON ───────────────────
        if new_impact == "BLACK_SWAN":
            LoggerSystem.panic_log(
                "🦢⚫ CISNE NEGRO DETECTADO — Ejecutando Panic Button"
            )
            results = self.execution.close_all_positions("BLACK_SWAN")

            # Registrar trades cerrados
            for result in results:
                if result:
                    result["macro_context"] = "BLACK_SWAN"
                    self.metrics.record_trade(result)

            # Pausar ambas estrategias
            self.mean_sniper.pause()
            self.trend_hunter.enabled = False
            return

        # ── RED → Pausar Mean Sniper, ajustar Trend ─────
        if new_impact == "RED":
            self.mean_sniper.pause()
            self.trend_hunter.tighten_stop_loss(0.7)
            LoggerSystem.macro_log(
                "RED",
                "Mean Sniper PAUSADO | Trend Hunter SL ajustado a 70%"
            )
            return

        # ── YELLOW → Precaución ─────────────────────────
        if new_impact == "YELLOW":
            self.mean_sniper.resume()
            self.trend_hunter.tighten_stop_loss(0.85)
            LoggerSystem.macro_log(
                "YELLOW",
                "Precaución activa | SL ajustado a 85%"
            )
            return

        # ── GREEN → Todo normal ─────────────────────────
        if new_impact == "GREEN":
            self.mean_sniper.resume()
            self.trend_hunter.reset_stop_loss()
            LoggerSystem.macro_log(
                "GREEN",
                "Mercado en calma | Operación normal restaurada"
            )

    def sync_and_record(self):
        """Sincroniza posiciones y registra trades cerrados."""
        try:
            # Sustitución de dominios para Demo Trading (Testnet)
            # CCXT ya incluye /fapi/v1 en sus rutas, por lo que solo cambiamos el host
            fapi_prod = 'https://fapi.binance.com'
            fapi_test = 'https://testnet.binancefuture.com'
            for key in self.market.exchange.urls['api']:
                if isinstance(self.market.exchange.urls['api'][key], str):
                    self.market.exchange.urls['api'][key] = self.market.exchange.urls['api'][key].replace(fapi_prod, fapi_test)
            # Sincronizar con Binance
            self.execution.sync_positions()

            # Registrar nuevos trades cerrados en métricas
            history = self.execution.get_trade_history()
            for trade in history:
                if trade.get("_recorded") is not True:
                    trade["macro_context"] = self.current_macro_state
                    self.metrics.record_trade(trade)
                    trade["_recorded"] = True
            
            self.update_web_dashboard()

        except Exception as e:
            logger.error(f"[SYSTEM] Error sincronizando: {e}")

    def run_self_audit(self):
        """Ejecuta la auto-auditoría y reporte de métricas."""
        try:
            LoggerSystem.system_log("🔄 Iniciando Self-Audit de 24h...")

            # Generar reporte de métricas
            self.metrics.generate_report()

            # Ejecutar optimización
            result = self.optimizer.self_audit()

            # Mostrar parámetros actualizados
            params = self.optimizer.get_current_params()
            LoggerSystem.optimizer_log(
                f"Parámetros post-audit: {params}"
            )

        except Exception as e:
            logger.error(f"[OPTIMIZER] Error en self-audit: {e}")

    def display_status(self):
        """Muestra el estado actual del sistema (cada hora)."""
        positions = self.execution.get_open_positions()
        macro = self.macro.get_current_state()

        status = []
        status.append("-" * 50)
        status.append(f"  Estado ETH-OMEGA | {datetime.now().strftime('%H:%M:%S')}")
        status.append(f"  Macro: {macro['impact']} | Posiciones: {len(positions)}")
        if positions:
            for p in positions:
                pnl_label = "PnL pendiente"
                status.append(
                    f"    - [{p['strategy']}] {p['direction']} | "
                    f"Entrada: {p['entry_price']:.2f} | "
                    f"SL: {p['sl']:.2f} | TP: {p['tp']:.2f}"
                )
        status.append("-" * 50)
        print("\n".join(status))

    def run(self):
        """
        Bucle principal del sistema.
        Programa las tareas y ejecuta continuamente.
        """
        global running

        # Registrar handler para Ctrl+C
        sig.signal(sig.SIGINT, graceful_shutdown)
        try:
            sig.signal(sig.SIGBREAK, graceful_shutdown)
        except AttributeError:
            pass  # SIGBREAK solo existe en Windows

        LoggerSystem.system_log("ETH-OMEGA iniciado. Presiona Ctrl+C para detener.")

        # -- Programar tareas -----------------------------

        # Cada 5 minutos: Mean Sniper + sincronizacion
        schedule.every(5).minutes.do(self.evaluate_mean_sniper)
        schedule.every(5).minutes.do(self.sync_and_record)

        # Cada 15 minutos: Trend Hunter + Macro Scan
        schedule.every(15).minutes.do(self.evaluate_trend_hunter)
        schedule.every(Config.MACRO_SCAN_INTERVAL_MIN).minutes.do(self.scan_macro)

        # Cada hora: estado del sistema
        schedule.every(1).hours.do(self.display_status)

        # Cada 10 segundos: Actualizar dashboard web
        schedule.every(10).seconds.do(self.update_web_dashboard)

        # Cada 24 horas: Self-Audit
        schedule.every(Config.SELF_AUDIT_INTERVAL_HOURS).hours.do(
            self.run_self_audit
        )

        # ── Ejecución inicial ────────────────────────────
        self.scan_macro()
        self.evaluate_trend_hunter()
        self.evaluate_mean_sniper()
        self.display_status()
        self.update_web_dashboard()

        # ── Bucle principal ──────────────────────────────
        while running:
            try:
                schedule.run_pending()
                time.sleep(1)
            except Exception as e:
                logger.error(f"[SYSTEM] Error en bucle principal: {e}")
                time.sleep(5)

        # ── Shutdown limpio ──────────────────────────────
        LoggerSystem.system_log("Generando reporte final...")
        self.metrics.generate_report()
        self.display_status()
        LoggerSystem.system_log("🛑 ETH-OMEGA detenido correctamente.")


    def update_web_dashboard(self):
        """Envía los datos más recientes al servidor del dashboard."""
        try:
            balance_data = self.market.get_balance()
            positions = self.execution.get_open_positions()
            macro = self.macro.get_current_state()

            update_dashboard({
                "status": "Operando",
                "macro_impact": macro['impact'],
                "macro_details": macro['summary'][:200] + "..." if len(macro['summary']) > 200 else macro['summary'],
                "balance": balance_data['total'],
                "positions": positions,
                "recent_signals": self.recent_signals[-10:],
                "last_update": datetime.now().strftime('%H:%M:%S')
            })
        except Exception as e:
            LoggerSystem.system_log(f"Error actualizando dashboard: {e}")

# ── Entry Point ──────────────────────────────────────────
if __name__ == "__main__":
    try:
        bot = ETHOmega()
        bot.run()
    except KeyboardInterrupt:
        LoggerSystem.system_log("Interrupción por teclado")
    except Exception as e:
        logger.critical(f"[SYSTEM] Error fatal: {e}", exc_info=True)
