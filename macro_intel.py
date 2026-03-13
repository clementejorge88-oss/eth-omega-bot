# ================================================
# ETH-OMEGA - Inteligencia Macro (Perplexity API)
# ================================================

import time
import requests
from datetime import datetime, timedelta
from config import Config
from logger_system import LoggerSystem

logger = LoggerSystem.get_logger()


class MacroIntelligence:
    """
    Filtro de Impacto Exógeno.
    Consulta Perplexity API para detectar noticias de alto impacto
    que afecten al mercado crypto.

    Niveles de impacto:
        GREEN      → Mercado en calma, operar normalmente
        YELLOW     → Precaución, reducir tamaño de posición
        RED        → Alta volatilidad, pausar Mean Sniper
        BLACK_SWAN → Cisne Negro, ejecutar Panic Button
    """

    # Palabras clave para clasificación de impacto
    BLACK_SWAN_KEYWORDS = [
        "flash crash", "cisne negro", "black swan", "exchange hack",
        "bank collapse", "colapso bancario", "emergency rate",
        "tasa de emergencia", "market halt", "suspensión del mercado",
        "liquidity crisis", "crisis de liquidez", "depegging",
        "stablecoin crash", "systemic risk", "riesgo sistémico",
    ]

    RED_KEYWORDS = [
        "rate hike", "subida de tipos", "rate increase",
        "fed hawkish", "cpi higher", "ipc superior",
        "war escalation", "escalada bélica", "military strike",
        "sanctions", "sanciones", "tariff", "arancel",
        "sec lawsuit", "demanda sec", "crypto ban",
        "prohibición crypto", "exchange shutdown",
        "interest rate unexpected", "tipos inesperado",
        "geopolitical tension", "tensión geopolítica",
    ]

    YELLOW_KEYWORDS = [
        "fed meeting", "reunión fed", "fomc", "powell speech",
        "discurso powell", "cpi release", "dato ipc",
        "nfp", "employment data", "datos de empleo",
        "gdp data", "dato pib", "earnings season",
        "treasury yield", "rendimiento bonos",
        "regulation proposal", "propuesta regulación",
    ]

    def __init__(self):
        self.api_key = Config.PERPLEXITY_API_KEY
        self.enabled = bool(self.api_key)
        self.last_scan_time = None
        self.current_impact = "GREEN"
        self.last_news_summary = ""
        self.scan_interval = timedelta(minutes=Config.MACRO_SCAN_INTERVAL_MIN)

        if not self.enabled:
            logger.warning(
                "[MACRO] ⚠️  Sin API key de Perplexity — "
                "operando sin filtro macro (siempre GREEN)"
            )

    def scan_news(self) -> dict:
        """
        Escanea noticias macro relevantes usando Perplexity API.

        Returns:
            dict con:
                'impact': 'GREEN' | 'YELLOW' | 'RED' | 'BLACK_SWAN'
                'summary': str  resumen de noticias
                'action': str   acción recomendada
        """
        # Si no hay API key, siempre GREEN
        if not self.enabled:
            return {
                "impact": "GREEN",
                "summary": "Sin monitoreo macro (API key no configurada)",
                "action": "Operar normalmente",
            }

        # Verificar intervalo de escaneo
        now = datetime.now()
        if (self.last_scan_time and
                now - self.last_scan_time < self.scan_interval):
            return {
                "impact": self.current_impact,
                "summary": self.last_news_summary,
                "action": self._get_action(self.current_impact),
            }

        try:
            response = self._query_perplexity()
            impact = self._classify_impact(response)
            action = self._get_action(impact)

            self.current_impact = impact
            self.last_news_summary = response[:500]
            self.last_scan_time = now

            LoggerSystem.macro_log(impact, f"{response[:200]}...")

            return {
                "impact": impact,
                "summary": response[:500],
                "action": action,
            }

        except Exception as e:
            logger.error(f"[MACRO] Error en escaneo: {e}")
            return {
                "impact": self.current_impact,
                "summary": f"Error en escaneo: {e}",
                "action": "Mantener estado anterior",
            }

    def _query_perplexity(self) -> str:
        """Consulta la API de Perplexity para noticias macro."""
        url = "https://api.perplexity.ai/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": "sonar",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres un analista de mercados financieros. "
                        "Responde de forma breve y directa."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "¿Cuáles son las noticias más importantes de las "
                        "últimas 4 horas que afectan a los mercados de "
                        "criptomonedas (especialmente Ethereum/ETH)? "
                        "Incluye: decisiones de la Fed, datos de CPI/IPC, "
                        "conflictos geopolíticos, aranceles, regulaciones "
                        "crypto, y cualquier evento de alto impacto. "
                        "Clasifica cada noticia por su nivel de impacto "
                        "potencial en la volatilidad de ETH."
                    ),
                },
            ],
            "max_tokens": 600,
            "temperature": 0.1,
        }

        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()

        data = response.json()
        content = data["choices"][0]["message"]["content"]
        return content

    def _classify_impact(self, news_text: str) -> str:
        """
        Clasifica el nivel de impacto de las noticias.

        Args:
            news_text: Texto de las noticias

        Returns:
            'GREEN', 'YELLOW', 'RED' o 'BLACK_SWAN'
        """
        text_lower = news_text.lower()

        # Priorizar detección de mayor a menor gravedad
        for keyword in self.BLACK_SWAN_KEYWORDS:
            if keyword in text_lower:
                LoggerSystem.macro_log(
                    "BLACK_SWAN",
                    f"Detectado keyword: '{keyword}'"
                )
                return "BLACK_SWAN"

        red_count = sum(1 for kw in self.RED_KEYWORDS if kw in text_lower)
        yellow_count = sum(1 for kw in self.YELLOW_KEYWORDS if kw in text_lower)

        if red_count >= 2:
            return "RED"
        elif red_count == 1:
            return "YELLOW"
        elif yellow_count >= 2:
            return "YELLOW"

        return "GREEN"

    def _get_action(self, impact: str) -> str:
        """Devuelve la acción recomendada para cada nivel de impacto."""
        actions = {
            "GREEN": (
                "Operar normalmente. Priorizar Mean Sniper para "
                "acumular ganancias."
            ),
            "YELLOW": (
                "Precaución. Reducir tamaño de posición. "
                "Monitoreo aumentado."
            ),
            "RED": (
                "⚠️ Pausar Mean Sniper. Ajustar SL de Trend Hunter. "
                "La volatilidad extrema romperá las bandas de Bollinger."
            ),
            "BLACK_SWAN": (
                "🚨 PANIC BUTTON: Cerrar TODAS las posiciones "
                "inmediatamente."
            ),
        }
        return actions.get(impact, "Operar normalmente")

    def get_current_state(self) -> dict:
        """Devuelve el estado actual del monitoreo macro."""
        return {
            "impact": self.current_impact,
            "summary": self.last_news_summary,
            "last_scan": (
                self.last_scan_time.isoformat()
                if self.last_scan_time else "Nunca"
            ),
            "enabled": self.enabled,
        }

    def force_scan(self) -> dict:
        """Fuerza un escaneo inmediato ignorando el intervalo."""
        self.last_scan_time = None
        return self.scan_news()
