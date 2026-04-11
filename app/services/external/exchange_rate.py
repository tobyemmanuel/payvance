"""
app/services/external/exchange_rate.py — Live exchange rate lookup.

Uses ExchangeRate-API (free tier at https://www.exchangerate-api.com).
Set EXCHANGERATE_API_KEY in .env.

Demonstrates: calling an external REST API + caching the result.
"""

import requests
import logging
from flask import current_app
from app.core.cache.service import get_cached, set_cached

logger = logging.getLogger(__name__)

CACHE_TTL = 3600  # cache rates for 1 hour


def get_exchange_rates(base_currency: str = None) -> dict:
    """
    Fetch exchange rates for the given base currency.
    Results are cached to avoid hammering the free tier quota.

    :param base_currency: ISO 4217 code e.g. "NGN", "USD"
    :return: Dict of rates {currency: rate}
    """
    base     = base_currency or current_app.config.get("BASE_CURRENCY", "NGN")
    cache_key = f"exchange_rates:{base}"

    cached = get_cached(cache_key)
    if cached:
        return cached

    api_key  = current_app.config.get("EXCHANGERATE_API_KEY", "")
    base_url = current_app.config.get("EXCHANGERATE_BASE_URL", "https://v6.exchangerate-api.com/v6")

    if not api_key:
        logger.warning("EXCHANGERATE_API_KEY not set — returning empty rates")
        return {}

    url = f"{base_url}/{api_key}/latest/{base}"
    try:
        resp  = requests.get(url, timeout=10)
        resp.raise_for_status()
        data  = resp.json()
        rates = data.get("conversion_rates", {})
        set_cached(cache_key, rates, timeout=CACHE_TTL)
        return rates
    except requests.RequestException as e:
        logger.error(f"Exchange rate API error: {e}")
        return {}


def convert_amount(amount: float, from_currency: str, to_currency: str) -> float | None:
    """
    Convert an amount between two currencies using live rates.

    :return: Converted amount or None on failure
    """
    rates = get_exchange_rates(from_currency)
    if not rates or to_currency not in rates:
        return None
    return round(amount * rates[to_currency], 2)
