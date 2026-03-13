# ================================================
# ETH-OMEGA - Motor de Ejecución de Órdenes
# ================================================

import time
from datetime import datetime
from config import Config
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class ExecutionEngine:
    """
    Motor de ejecución de órdenes en Binance.
    Gestiona apertura/cierre de posiciones, tamaño, SL/TP.
    """

    def __init__(self, exchange):
        """
        Args:
            exchange: Instancia de ccxt.binance ya configurada
        """
        self.exchange = exchange
        self.open_positions = []   # Lista de posiciones abiertas
        self.trade_history = []    # Historial para métricas

    def calculate_position_size(self, entry_price: float,
                                sl_price: float) -> float:
        """
        Calcula el tamaño de la posición basado en % de capital en riesgo.

        Args:
            entry_price: Precio de entrada
            sl_price:    Precio del Stop Loss

        Returns:
            Cantidad de ETH a operar
        """
        try:
            balance = self.exchange.fetch_balance()
            usdt_free = float(balance.get("USDT", {}).get("free", 0))
        except Exception as e:
            logger.error(f"[EXECUTION] Error obteniendo balance: {e}")
            return 0.0

        # Capital en riesgo por trade
        risk_amount = usdt_free * (Config.CAPITAL_PER_TRADE_PCT / 100)

        # Distancia del SL en USD
        sl_distance = abs(entry_price - sl_price)
        if sl_distance == 0:
            return 0.0

        # Tamaño = riesgo / distancia SL
        position_size = risk_amount / sl_distance

        # Redondear a 3 decimales (mínimo Binance)
        position_size = round(position_size, 3)

        logger.info(
            f"[EXECUTION] Balance: {usdt_free:.2f} USDT | "
            f"Riesgo: {risk_amount:.2f} USDT | "
            f"Tamaño: {position_size} ETH"
        )
        return position_size

    def open_position(self, signal: dict) -> dict | None:
        """
        Abre una posición basada en la señal de trading.

        Args:
            signal: dict con 'direction', 'entry', 'sl', 'tp', 'strategy'

        Returns:
            dict con datos de la posición o None si falla
        """
        if len(self.open_positions) >= Config.MAX_OPEN_POSITIONS:
            logger.warning(
                "[EXECUTION] Máximo de posiciones abiertas alcanzado "
                f"({Config.MAX_OPEN_POSITIONS})"
            )
            return None

        direction = signal["direction"]
        entry = signal["entry"]
        sl = signal["sl"]
        tp = signal["tp"]
        strategy = signal["strategy"]

        # Calcular tamaño
        size = self.calculate_position_size(entry, sl)
        if size <= 0:
            logger.error("[EXECUTION] Tamaño de posición inválido")
            return None

        try:
            side = "buy" if direction == "LONG" else "sell"

            # Orden de entrada a mercado
            order = self.exchange.create_market_order(
                Config.SYMBOL, side, size
            )

            # Precio real de entrada
            filled_price = float(order.get("average", entry))

            # Recalcular SL/TP con precio real
            sl_distance = abs(entry - sl)
            tp_distance = abs(entry - tp)

            if direction == "LONG":
                actual_sl = filled_price - sl_distance
                actual_tp = filled_price + tp_distance
            else:
                actual_sl = filled_price + sl_distance
                actual_tp = filled_price - tp_distance

            # Orden Stop Loss
            sl_side = "sell" if direction == "LONG" else "buy"
            sl_order = self.exchange.create_order(
                Config.SYMBOL, "stop_market", sl_side, size,
                params={"stopPrice": round(actual_sl, 2)}
            )

            # Orden Take Profit
            tp_order = self.exchange.create_order(
                Config.SYMBOL, "take_profit_market", sl_side, size,
                params={"stopPrice": round(actual_tp, 2)}
            )

            position = {
                "id": order["id"],
                "strategy": strategy,
                "direction": direction,
                "entry_price": filled_price,
                "size": size,
                "sl": round(actual_sl, 2),
                "tp": round(actual_tp, 2),
                "sl_order_id": sl_order["id"],
                "tp_order_id": tp_order["id"],
                "open_time": datetime.now().isoformat(),
                "status": "OPEN",
            }

            self.open_positions.append(position)

            LoggerSystem.trade_log(
                strategy, f"OPEN_{direction}", "N/A",
                signal.get("confidence", 0),
                f"Entrada: {filled_price:.2f} | Tamaño: {size} ETH | "
                f"SL: {actual_sl:.2f} | TP: {actual_tp:.2f}"
            )

            return position

        except Exception as e:
            logger.error(f"[EXECUTION] Error abriendo posición: {e}")
            return None

    def close_position(self, position: dict, reason: str = "manual") -> dict | None:
        """Cierra una posición específica."""
        try:
            direction = position["direction"]
            size = position["size"]
            close_side = "sell" if direction == "LONG" else "buy"

            # Cerrar posición a mercado
            order = self.exchange.create_market_order(
                Config.SYMBOL, close_side, size
            )

            close_price = float(order.get("average", 0))

            # Cancelar órdenes SL/TP pendientes
            try:
                self.exchange.cancel_order(
                    position["sl_order_id"], Config.SYMBOL
                )
            except Exception:
                pass
            try:
                self.exchange.cancel_order(
                    position["tp_order_id"], Config.SYMBOL
                )
            except Exception:
                pass

            # Calcular PnL
            if direction == "LONG":
                pnl = (close_price - position["entry_price"]) * size
            else:
                pnl = (position["entry_price"] - close_price) * size

            # Registrar en historial
            trade_record = {
                **position,
                "close_price": close_price,
                "close_time": datetime.now().isoformat(),
                "pnl": round(pnl, 4),
                "status": "CLOSED",
                "close_reason": reason,
            }

            self.trade_history.append(trade_record)
            self.open_positions = [
                p for p in self.open_positions if p["id"] != position["id"]
            ]

            pnl_emoji = "✅" if pnl > 0 else "❌"
            LoggerSystem.trade_log(
                position["strategy"],
                f"CLOSE_{direction}",
                "N/A",
                0.0,
                f"{pnl_emoji} PnL: {pnl:+.4f} USDT | "
                f"Razón: {reason} | "
                f"Entrada: {position['entry_price']:.2f} → "
                f"Cierre: {close_price:.2f}"
            )

            return trade_record

        except Exception as e:
            logger.error(f"[EXECUTION] Error cerrando posición: {e}")
            return None

    def close_all_positions(self, reason: str = "PANIC_BUTTON"):
        """
        🚨 PANIC BUTTON — Cierra todas las posiciones inmediatamente.
        """
        LoggerSystem.panic_log(
            f"Cerrando {len(self.open_positions)} posiciones — Razón: {reason}"
        )

        results = []
        for position in list(self.open_positions):
            result = self.close_position(position, reason=reason)
            results.append(result)
            time.sleep(0.2)  # Pequeña pausa para no saturar la API

        LoggerSystem.panic_log(
            f"Todas las posiciones cerradas. Resultados: "
            f"{len([r for r in results if r])} éxitosas / "
            f"{len([r for r in results if not r])} fallidas"
        )
        return results

    def get_open_positions(self) -> list:
        """Devuelve la lista de posiciones abiertas."""
        return self.open_positions

    def get_trade_history(self) -> list:
        """Devuelve el historial de trades cerrados."""
        return self.trade_history

    def sync_positions(self):
        """
        Sincroniza el estado de las posiciones con Binance.
        Detecta si SL/TP han sido ejecutados.
        """
        positions_to_close = []

        for position in self.open_positions:
            try:
                # Verificar si las órdenes SL/TP siguen abiertas
                sl_status = self.exchange.fetch_order(
                    position["sl_order_id"], Config.SYMBOL
                )
                tp_status = self.exchange.fetch_order(
                    position["tp_order_id"], Config.SYMBOL
                )

                if sl_status["status"] == "closed":
                    # SL ejecutado
                    positions_to_close.append((position, "SL_HIT"))
                elif tp_status["status"] == "closed":
                    # TP ejecutado
                    positions_to_close.append((position, "TP_HIT"))

            except Exception as e:
                logger.debug(
                    f"[EXECUTION] Error sincronizando posición "
                    f"{position['id']}: {e}"
                )

        # Procesar posiciones cerradas por SL/TP
        for position, reason in positions_to_close:
            close_side = (
                "sell" if position["direction"] == "LONG" else "buy"
            )

            if reason == "SL_HIT":
                close_price = position["sl"]
                # Cancelar TP
                try:
                    self.exchange.cancel_order(
                        position["tp_order_id"], Config.SYMBOL
                    )
                except Exception:
                    pass
            else:
                close_price = position["tp"]
                # Cancelar SL
                try:
                    self.exchange.cancel_order(
                        position["sl_order_id"], Config.SYMBOL
                    )
                except Exception:
                    pass

            # Calcular PnL
            if position["direction"] == "LONG":
                pnl = (close_price - position["entry_price"]) * position["size"]
            else:
                pnl = (position["entry_price"] - close_price) * position["size"]

            trade_record = {
                **position,
                "close_price": close_price,
                "close_time": datetime.now().isoformat(),
                "pnl": round(pnl, 4),
                "status": "CLOSED",
                "close_reason": reason,
            }

            self.trade_history.append(trade_record)
            self.open_positions = [
                p for p in self.open_positions if p["id"] != position["id"]
            ]

            pnl_emoji = "✅" if pnl > 0 else "❌"
            LoggerSystem.trade_log(
                position["strategy"],
                f"AUTO_CLOSE",
                "N/A",
                0.0,
                f"{pnl_emoji} {reason} | PnL: {pnl:+.4f} USDT"
            )
