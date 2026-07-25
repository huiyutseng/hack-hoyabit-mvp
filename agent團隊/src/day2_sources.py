"""Day 2 data adapters with safe offline fallbacks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .day1_mvp import Evidence, mock_evidence


COIN_IDS = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin", "XRP": "ripple"}


def _get_json(url: str, timeout: int = 8) -> dict:
    request = Request(url, headers={"User-Agent": "agent-team-mvp/0.1"})
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_text(url: str, timeout: int = 8) -> str:
    request = Request(url, headers={"User-Agent": "agent-team-mvp/0.1"})
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8").strip()


def _post_json(url: str, payload: dict, timeout: int = 8) -> dict:
    request = Request(url, data=json.dumps(payload).encode(), headers={"User-Agent": "agent-team-mvp/0.1", "Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_coingecko(coin: str = "ETH", days: int = 14) -> Evidence:
    """Fetch market data; raise on network failure so caller can fallback."""
    coin = coin.upper()
    coin_id = COIN_IDS[coin]
    url = f"https://api.coingecko.com/api/v3/coins/{quote(coin_id)}/market_chart?vs_currency=usd&days={days}"
    payload = _get_json(url)
    prices = payload.get("prices", [])
    if not prices:
        raise ValueError("CoinGecko returned no prices")
    first, last = prices[0][1], prices[-1][1]
    return Evidence(
        "EV-MARKET-001", "CoinGecko", url, datetime.now(timezone.utc).isoformat(),
        "market", coin, f"{days}d", {"start_price": first, "end_price": last, "return_pct": round((last / first - 1) * 100, 2), "prices": [point[1] for point in prices]}, 0.90,
        {"endpoint": url, "query": {"vs_currency": "usd", "days": days}, "points": len(prices)}, f"{coin} {days}-day market return"
    )


def fetch_news_rss(coin: str = "ETH", feed_url: str | None = None) -> Evidence:
    """Fetch a small RSS sample using only Python standard library."""
    feed_url = feed_url or f"https://news.google.com/rss/search?q={quote(coin)}%20crypto"
    request = Request(feed_url, headers={"User-Agent": "agent-team-mvp/0.1"})
    with urlopen(request, timeout=8) as response:
        root = ElementTree.fromstring(response.read())
    items = []
    for item in root.findall(".//item")[:5]:
        items.append({"title": item.findtext("title", ""), "url": item.findtext("link", ""), "published": item.findtext("pubDate", "")})
    if not items:
        raise ValueError("RSS returned no articles")
    return Evidence(
        "EV-NEWS-001", "Google News RSS", feed_url, datetime.now(timezone.utc).isoformat(),
        "news", coin.upper(), "14d", {"items": items}, 0.60,
        {"feed_url": feed_url, "article_count": len(items), "items": items}, f"Recent news context for {coin.upper()}"
    )


def fetch_onchain(coin: str = "ETH") -> Evidence:
    """Fetch a public chain-health observation for the requested asset."""
    coin = coin.upper()
    chain_config = {
        "ETH": ("1", "Ethereum", "https://api.etherscan.io/v2/api"),
        "BNB": ("56", "BNB Smart Chain", "https://api.etherscan.io/v2/api"),
        "SOL": ("solana", "Solana", "https://api.mainnet-beta.solana.com"),
        "XRP": ("xrpl", "XRP Ledger", "https://xrplcluster.com/"),
        "BTC": ("bitcoin", "Bitcoin", "https://blockchain.info/q/getblockcount"),
    }
    chain_id, chain_name, endpoint = chain_config[coin]
    if coin in {"ETH", "BNB"}:
        url = f"{endpoint}?chainid={chain_id}&module=proxy&action=eth_blockNumber"
        payload = _get_json(url)
        value = payload.get("result")
        if not value:
            raise ValueError("Etherscan returned no block number")
        content = {"chain": chain_name, "latest_block_hex": value}
    elif coin == "BTC":
        url = endpoint
        content = {"chain": chain_name, "latest_block_height": _get_text(url)}
    elif coin == "SOL":
        url = endpoint
        payload = _post_json(url, {"jsonrpc": "2.0", "id": 1, "method": "getEpochInfo"})
        value = payload.get("result")
        if not value:
            raise ValueError("Solana RPC returned no epoch info")
        content = {"chain": chain_name, "epoch_info": value}
    elif coin == "XRP":
        url = endpoint
        payload = _post_json(url, {"method": "ledger_current", "params": [{}]})
        value = payload.get("result", {}).get("ledger_current_index")
        if not value:
            raise ValueError("XRPL RPC returned no current ledger")
        content = {"chain": chain_name, "ledger_current_index": value}
    return Evidence(
        f"EV-ONCHAIN-{coin}-001", chain_name, url, datetime.now(timezone.utc).isoformat(),
        "onchain", coin, "current", content, 0.70,
        {"endpoint": url, "chain": chain_name}, f"Current {chain_name} chain health observation for {coin}"
    )


def collect_evidence(coin: str = "ETH", live: bool = False) -> tuple[list[Evidence], list[str]]:
    """Collect live data when requested, otherwise use deterministic fallback."""
    if not live:
        return mock_evidence(coin), ["mock_mode"]
    evidence, log = [], []
    for label, loader in (("market", fetch_coingecko), ("news", fetch_news_rss), ("onchain", fetch_onchain)):
        try:
            evidence.append(loader(coin))
            log.append(f"{label}:success")
        except Exception as error:
            fallback = next((item for item in mock_evidence(coin) if item.data_type == label), None)
            if fallback is None and label == "onchain":
                fallback = Evidence(
                    f"EV-ONCHAIN-{coin}-FALLBACK", "Offline chain fixture", "https://example.com/onchain", datetime.now(timezone.utc).isoformat(),
                    "onchain", coin, "current", {"status": "unavailable", "reason": type(error).__name__}, 0.20,
                    {"fallback": True, "error_type": type(error).__name__}, f"On-chain signal unavailable for {coin}; do not treat fallback as live evidence"
                )
            if fallback is None:
                raise
            evidence.append(fallback)
            log.append(f"{label}:fallback:{type(error).__name__}")
    return evidence, log
