"""
app/services/ai/groq_service.py — AI transaction analysis via Groq (free tier).

Get a free API key at: https://console.groq.com
Set GROQ_API_KEY in your .env file.
"""

import json
import logging
from flask import current_app

logger = logging.getLogger(__name__)


def analyse_transactions(transactions: list[dict]) -> str:
    """
    Send recent transaction data to Groq LLM and return a spending analysis.

    :param transactions: List of dicts with keys: type, amount, date, desc
    :return: Plain-text analysis from the model
    """
    from groq import Groq

    api_key = current_app.config.get("GROQ_API_KEY", "")
    model   = current_app.config.get("GROQ_MODEL", "llama3-8b-8192")

    if not api_key:
        return "AI analysis is not configured. Set GROQ_API_KEY in your .env file."

    client = Groq(api_key=api_key)

    # Build a compact JSON summary to keep tokens low
    txn_summary = json.dumps(transactions, indent=2)

    prompt = f"""You are a personal finance assistant for a Nigerian banking app called Payvance.
Analyse the following recent debit transactions and provide:
1. A short spending summary (2-3 sentences)
2. The top 3 spending categories
3. One actionable saving tip

Keep the response concise and friendly. Use Nigerian Naira (₦) as currency.

Transactions:
{txn_summary}
"""

    try:
        response = client.chat.completions.create(
            model    = model,
            messages = [{"role": "user", "content": prompt}],
            max_tokens = 400,
            temperature = 0.5,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Groq API error: {e}")
        raise
