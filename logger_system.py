# ================================================
# ETH-OMEGA - Sistema de Logging Estructurado
# ================================================

import logging
import os
from datetime import datetime


class LoggerSystem:
    """
    Logging estructurado con formato:
    [TIMESTAMP] [NIVEL] [ESTRATEGIA] [SEÑAL] [CONTEXTO_MACRO] [CONFIANZA_IA] [DETALLE]
    """

    _instance = None

    @classmethod
    def get_logger(cls) -> logging.Logger:
        """Devuelve la instancia singleton del logger."""
        if cls._instance is None:
            cls._instance = cls._setup_logger()
        return cls._instance

    @classmethod
    def _setup_logger(cls) -> logging.Logger:
        os.makedirs("logs", exist_ok=True)

        logger = logging.getLogger("ETH_OMEGA")
        logger.setLevel(logging.DEBUG)

        # Evitar duplicados si se llama varias veces
        if logger.handlers:
            return logger

        # Formato para consola (colorido y limpio)
        console_fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(message)s",
            datefmt="%H:%M:%S"
        )
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(console_fmt)

        # Formato para archivo (completo)
        file_fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler = logging.FileHandler(
            "logs/eth_omega.log", encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(file_fmt)

        logger.addHandler(console_handler)
        logger.addHandler(file_handler)

        return logger

    @staticmethod
    def trade_log(strategy: str, signal: str, macro_context: str,
                  confidence: float, detail: str):
        """
        Log estructurado para operaciones de trading.

        Args:
            strategy:      'TREND_HUNTER' o 'MEAN_SNIPER'
            signal:        'LONG', 'SHORT', 'CLOSE', 'NONE'
            macro_context: 'GREEN', 'YELLOW', 'RED', 'BLACK_SWAN'
            confidence:    0.0 - 1.0
            detail:        Información adicional de la operación
        """
        logger = LoggerSystem.get_logger()
        msg = (f"[{strategy}] [{signal}] "
               f"[MACRO:{macro_context}] "
               f"[CONF:{confidence:.0%}] {detail}")
        logger.info(msg)

    @staticmethod
    def macro_log(impact_level: str, detail: str):
        """Log para eventos de inteligencia macro."""
        logger = LoggerSystem.get_logger()
        prefix = {
            "GREEN": "[OK]",
            "YELLOW": "[WARN]",
            "RED": "[ERROR]",
            "BLACK_SWAN": "[BLACK_SWAN]",
        }.get(impact_level, "[-]")
        logger.info(f"[MACRO] {prefix} [{impact_level}] {detail}")

    @staticmethod
    def panic_log(detail: str):
        """Log para eventos de Panic Button."""
        logger = LoggerSystem.get_logger()
        logger.critical(f"[PANIC BUTTON] {detail}")

    @staticmethod
    def system_log(detail: str):
        """Log para eventos del sistema."""
        logger = LoggerSystem.get_logger()
        logger.info(f"[SYSTEM] {detail}")

    @staticmethod
    def optimizer_log(detail: str):
        """Log para eventos del optimizador."""
        logger = LoggerSystem.get_logger()
        logger.info(f"[OPTIMIZER] {detail}")
