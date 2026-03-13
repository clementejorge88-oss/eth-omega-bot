# ================================================
# ETH-OMEGA - Indicadores Técnicos
# ================================================

import pandas as pd
import numpy as np


def calculate_ema(df: pd.DataFrame, period: int) -> pd.DataFrame:
    """
    Calcula la Media Móvil Exponencial (EMA).

    Args:
        df:     DataFrame con columna 'close'
        period: Período de la EMA

    Returns:
        DataFrame con columna 'ema_{period}' añadida
    """
    col_name = f"ema_{period}"
    df[col_name] = df["close"].ewm(span=period, adjust=False).mean()
    return df


def calculate_supertrend(df: pd.DataFrame, period: int = 10,
                         multiplier: float = 3.0) -> pd.DataFrame:
    """
    Calcula el indicador Supertrend.

    Args:
        df:         DataFrame con columnas high, low, close
        period:     Período del ATR
        multiplier: Multiplicador del ATR

    Returns:
        DataFrame con columnas 'supertrend' y 'supertrend_direction'
        dirección: 1 = alcista (compra), -1 = bajista (venta)
    """
    hl2 = (df["high"] + df["low"]) / 2

    # ATR cálculo manual (sin dependencia externa)
    tr = pd.DataFrame()
    tr["hl"] = df["high"] - df["low"]
    tr["hc"] = abs(df["high"] - df["close"].shift(1))
    tr["lc"] = abs(df["low"] - df["close"].shift(1))
    tr["tr"] = tr[["hl", "hc", "lc"]].max(axis=1)
    atr = tr["tr"].rolling(window=period).mean()

    # Bandas básicas
    upper_basic = hl2 + (multiplier * atr)
    lower_basic = hl2 - (multiplier * atr)

    # Bandas finales (con trailing)
    upper_band = pd.Series(np.nan, index=df.index)
    lower_band = pd.Series(np.nan, index=df.index)
    supertrend = pd.Series(np.nan, index=df.index)
    direction = pd.Series(0, index=df.index, dtype=int)

    for i in range(period, len(df)):
        # Upper band
        if pd.isna(upper_band.iloc[i - 1]):
            upper_band.iloc[i] = upper_basic.iloc[i]
        else:
            upper_band.iloc[i] = (
                min(upper_basic.iloc[i], upper_band.iloc[i - 1])
                if df["close"].iloc[i - 1] <= upper_band.iloc[i - 1]
                else upper_basic.iloc[i]
            )

        # Lower band
        if pd.isna(lower_band.iloc[i - 1]):
            lower_band.iloc[i] = lower_basic.iloc[i]
        else:
            lower_band.iloc[i] = (
                max(lower_basic.iloc[i], lower_band.iloc[i - 1])
                if df["close"].iloc[i - 1] >= lower_band.iloc[i - 1]
                else lower_basic.iloc[i]
            )

        # Dirección y valor del Supertrend
        if pd.isna(supertrend.iloc[i - 1]):
            # Primera iteración válida
            if df["close"].iloc[i] > upper_band.iloc[i]:
                direction.iloc[i] = 1
                supertrend.iloc[i] = lower_band.iloc[i]
            else:
                direction.iloc[i] = -1
                supertrend.iloc[i] = upper_band.iloc[i]
        else:
            if direction.iloc[i - 1] == 1:
                if df["close"].iloc[i] >= lower_band.iloc[i]:
                    direction.iloc[i] = 1
                    supertrend.iloc[i] = lower_band.iloc[i]
                else:
                    direction.iloc[i] = -1
                    supertrend.iloc[i] = upper_band.iloc[i]
            else:
                if df["close"].iloc[i] <= upper_band.iloc[i]:
                    direction.iloc[i] = -1
                    supertrend.iloc[i] = upper_band.iloc[i]
                else:
                    direction.iloc[i] = 1
                    supertrend.iloc[i] = lower_band.iloc[i]

    df["supertrend"] = supertrend
    df["supertrend_direction"] = direction
    return df


def calculate_bollinger_bands(df: pd.DataFrame, period: int = 20,
                              std: float = 2.0) -> pd.DataFrame:
    """
    Calcula las Bandas de Bollinger.

    Args:
        df:     DataFrame con columna 'close'
        period: Período de la media
        std:    Multiplicador de desviación estándar

    Returns:
        DataFrame con columnas 'bb_upper', 'bb_middle', 'bb_lower'
    """
    df["bb_middle"] = df["close"].rolling(window=period).mean()
    rolling_std = df["close"].rolling(window=period).std()
    df["bb_upper"] = df["bb_middle"] + (std * rolling_std)
    df["bb_lower"] = df["bb_middle"] - (std * rolling_std)
    return df


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Calcula el Relative Strength Index (RSI).

    Args:
        df:     DataFrame con columna 'close'
        period: Período del RSI

    Returns:
        DataFrame con columna 'rsi' añadida
    """
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()

    rs = avg_gain / avg_loss
    df["rsi"] = 100 - (100 / (1 + rs))
    return df
