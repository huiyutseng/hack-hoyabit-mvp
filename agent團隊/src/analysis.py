"""Deterministic market indicators for the research MVP."""

from __future__ import annotations

import math


def return_pct(prices: list[float]) -> float:
    if len(prices) < 2 or prices[0] == 0:
        raise ValueError("At least two prices and a non-zero first price are required")
    return round((prices[-1] / prices[0] - 1) * 100, 4)


def volatility_pct(prices: list[float]) -> float:
    if len(prices) < 2:
        raise ValueError("At least two prices are required")
    returns = [(prices[i] / prices[i - 1] - 1) for i in range(1, len(prices))]
    mean = sum(returns) / len(returns)
    return round(math.sqrt(sum((item - mean) ** 2 for item in returns) / len(returns)) * 100, 4)


def rsi(prices: list[float], period: int = 14) -> float:
    if len(prices) <= period:
        raise ValueError(f"At least {period + 1} prices are required")
    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [max(change, 0) for change in changes[-period:]]
    losses = [max(-change, 0) for change in changes[-period:]]
    average_gain = sum(gains) / period
    average_loss = sum(losses) / period
    if average_loss == 0:
        return 100.0
    return round(100 - 100 / (1 + average_gain / average_loss), 4)

