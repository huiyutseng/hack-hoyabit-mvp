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


def fetch_social_reddit(coin: str = "ETH") -> Evidence:
    """Fetch recent public Reddit discussions and derive a transparent title-based signal."""
    coin = coin.upper()
    url = f"https://www.reddit.com/search.json?q={quote(coin + ' crypto')}&sort=new&t=week&limit=25"
    payload = _get_json(url)
    posts = []
    positive_words = {"bull", "bullish", "gain", "gains", "surge", "breakout", "adoption", "upgrade"}
    negative_words = {"bear", "bearish", "loss", "losses", "drop", "crash", "hack", "exploit"}
    positive = negative = 0
    for child in payload.get("data", {}).get("children", []):
        data = child.get("data", {})
        title = data.get("title", "")
        words = {word.strip(".,!?():[]\"").lower() for word in title.split()}
        positive += len(words & positive_words)
        negative += len(words & negative_words)
        posts.append({
            "title": title,
            "url": "https://www.reddit.com" + data.get("permalink", ""),
            "created_utc": data.get("created_utc"),
            "score": data.get("score", 0),
            "comments": data.get("num_comments", 0),
        })
    if not posts:
        raise ValueError("Reddit returned no public posts")
    sentiment = "positive" if positive > negative else "negative" if negative > positive else "mixed"
    return Evidence(
        f"EV-SOCIAL-{coin}-001", "Reddit public search", url, datetime.now(timezone.utc).isoformat(),
        "social", coin, "7d", {"sentiment": sentiment, "positive_terms": positive, "negative_terms": negative, "posts": posts}, 0.45,
        {"endpoint": url, "query": f"{coin} crypto", "post_count": len(posts), "posts": posts}, f"Public discussion tone and attention for {coin}"
    )


def fetch_social_bluesky(coin: str = "ETH") -> Evidence:
    """Fetch public Bluesky posts without an API key."""
    coin = coin.upper()
    url = f"https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?q={quote(coin + ' crypto')}&sort=latest&limit=25"
    payload = _get_json(url)
    posts = []
    positive_words = {"bull", "bullish", "gain", "gains", "surge", "breakout", "adoption", "upgrade"}
    negative_words = {"bear", "bearish", "loss", "losses", "drop", "crash", "hack", "exploit"}
    positive = negative = 0
    for item in payload.get("posts", []):
        text = item.get("record", {}).get("text", "")
        words = {word.strip(".,!?():[]\"").lower() for word in text.split()}
        positive += len(words & positive_words)
        negative += len(words & negative_words)
        handle = item.get("author", {}).get("handle", "")
        rkey = item.get("uri", "").rsplit("/", 1)[-1]
        posts.append({
            "text": text[:500],
            "url": f"https://bsky.app/profile/{handle}/post/{rkey}" if handle and rkey else "",
            "indexed_at": item.get("indexedAt"),
            "likes": item.get("likeCount", 0),
            "replies": item.get("replyCount", 0),
            "reposts": item.get("repostCount", 0),
        })
    if not posts:
        raise ValueError("Bluesky returned no public posts")
    sentiment = "positive" if positive > negative else "negative" if negative > positive else "mixed"
    return Evidence(
        f"EV-SOCIAL-{coin}-BSKY-001", "Bluesky public search", url, datetime.now(timezone.utc).isoformat(),
        "social", coin, "recent", {"sentiment": sentiment, "positive_terms": positive, "negative_terms": negative, "posts": posts}, 0.45,
        {"endpoint": url, "query": f"{coin} crypto", "post_count": len(posts), "posts": posts}, f"Public discussion tone and attention for {coin}"
    )


def fetch_social_hackernews(coin: str = "ETH") -> Evidence:
    """Fetch recent Hacker News stories/comments as a public discussion signal."""
    coin = coin.upper()
    url = f"https://hn.algolia.com/api/v1/search_by_date?query={quote(coin + ' crypto')}&tags=(story,comment)&hitsPerPage=25"
    payload = _get_json(url)
    posts = []
    positive_words = {"bull", "bullish", "gain", "gains", "surge", "breakout", "adoption", "upgrade"}
    negative_words = {"bear", "bearish", "loss", "losses", "drop", "crash", "hack", "exploit"}
    positive = negative = 0
    for hit in payload.get("hits", []):
        text = hit.get("title") or hit.get("story_title") or hit.get("comment_text") or ""
        words = {word.strip(".,!?():[]\"").lower() for word in text.split()}
        positive += len(words & positive_words)
        negative += len(words & negative_words)
        object_id = hit.get("objectID", "")
        posts.append({
            "text": text[:500],
            "url": hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}",
            "created_at": hit.get("created_at"),
            "points": hit.get("points") or 0,
            "comments": hit.get("num_comments") or 0,
        })
    if not posts:
        raise ValueError("Hacker News returned no public discussions")
    sentiment = "positive" if positive > negative else "negative" if negative > positive else "mixed"
    return Evidence(
        f"EV-SOCIAL-{coin}-HN-001", "Hacker News Algolia search", url, datetime.now(timezone.utc).isoformat(),
        "social", coin, "recent", {"sentiment": sentiment, "positive_terms": positive, "negative_terms": negative, "posts": posts}, 0.50,
        {"endpoint": url, "query": f"{coin} crypto", "post_count": len(posts), "posts": posts}, f"Public technical-community discussion tone for {coin}"
    )


def fetch_social(coin: str = "ETH") -> Evidence:
    """Try independent public social providers before allowing the orchestrator to fallback."""
    try:
        return fetch_social_reddit(coin)
    except Exception:
        try:
            return fetch_social_bluesky(coin)
        except Exception:
            return fetch_social_hackernews(coin)


def collect_evidence(coin: str = "ETH", live: bool = False) -> tuple[list[Evidence], list[str]]:
    """Collect live data when requested, otherwise use deterministic fallback."""
    if not live:
        return mock_evidence(coin), ["mock_mode"]
    evidence, log = [], []
    for label, loader in (("market", fetch_coingecko), ("news", fetch_news_rss), ("onchain", fetch_onchain), ("social", fetch_social)):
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
