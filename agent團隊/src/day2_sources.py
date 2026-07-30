"""Day 2 data adapters with safe offline fallbacks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .day1_mvp import Evidence, mock_evidence
from .vegas_strategy import analyze_vegas_channel, check_timeframe_alignment


COIN_IDS = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin", "XRP": "ripple"}
FUTURES_SYMBOLS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT", "BNB": "BNBUSDT", "XRP": "XRPUSDT"}

# Curated, source-verified large exchange wallets (Etherscan/BscScan public tags, cross-checked
# 2026-07-28 against live balances). Not a live whale-discovery feed: SOL/XRP have no free, no-key
# balance API for a verified address list yet, so they intentionally raise NotImplementedError.
KNOWN_WHALE_ADDRESSES = {
    "BTC": [
        {"label": "Binance Cold Wallet 1", "address": "34xp4vRoCGJym3xR7yCVPFHoCNxv4Twseo"},
        {"label": "Binance Cold Wallet 2", "address": "3M219KR5vEneNb47ewrPfWyb5jQ2DjxRP6"},
    ],
    "ETH": [
        {"label": "Binance 7", "address": "0xbe0eb53f46cd790cd13851d5eff43d12404d33e8"},
        {"label": "Binance Hot Wallet 20", "address": "0xf977814e90da44bfa03b6295a0616a897441acec"},
    ],
    "BNB": [
        {"label": "Binance 7 (BSC)", "address": "0xbe0eb53f46cd790cd13851d5eff43d12404d33e8"},
        {"label": "Binance Hot Wallet 20 (BSC)", "address": "0xf977814e90da44bfa03b6295a0616a897441acec"},
    ],
}

WHALE_EXPLORER_URL = {
    "BTC": "https://www.blockchain.com/explorer/addresses/btc/{address}",
    "ETH": "https://etherscan.io/address/{address}",
    "BNB": "https://bscscan.com/address/{address}",
}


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
    volumes = [point[1] for point in payload.get("total_volumes", [])]
    content = {
        "start_price": first, "end_price": last, "return_pct": round((last / first - 1) * 100, 2),
        "prices": [point[1] for point in prices],
        "dates": [datetime.fromtimestamp(point[0] / 1000, tz=timezone.utc).strftime("%Y-%m-%d") for point in prices],
    }
    if len(volumes) == len(prices):
        content["volumes"] = volumes
    return Evidence(
        "EV-MARKET-001", "CoinGecko", url, datetime.now(timezone.utc).isoformat(),
        "market", coin, f"{days}d", content, 0.90,
        {"endpoint": url, "query": {"vs_currency": "usd", "days": days}, "points": len(prices)}, f"{coin} {days}-day market return"
    )


def fetch_funding_rate(coin: str = "ETH") -> Evidence:
    """Fetch the current perpetual-futures funding rate from Binance's public (no-key) endpoint.

    A positive rate means longs pay shorts (long side is crowded / paying a premium to stay open);
    a negative rate means shorts pay longs (short side is crowded). Magnitude, not just sign, matters:
    most of the time funding sits within roughly +/-0.01% per 8h window.
    """
    coin = coin.upper()
    symbol = FUTURES_SYMBOLS[coin]
    url = f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={quote(symbol)}"
    payload = _get_json(url)
    rate = payload.get("lastFundingRate")
    if rate is None:
        raise ValueError("Binance returned no funding rate")
    funding_rate_pct = round(float(rate) * 100, 4)
    if funding_rate_pct > 0.01:
        bias = "long_crowded"
    elif funding_rate_pct < -0.01:
        bias = "short_crowded"
    else:
        bias = "balanced"
    return Evidence(
        f"EV-DERIV-{coin}-001", "Binance Futures", url, datetime.now(timezone.utc).isoformat(),
        "derivatives", coin, "current", {
            "symbol": symbol, "funding_rate_pct": funding_rate_pct, "bias": bias,
            "mark_price": payload.get("markPrice"), "next_funding_time": payload.get("nextFundingTime"),
        }, 0.75,
        {"endpoint": url, "symbol": symbol, "raw_funding_rate": rate}, f"{coin} perpetual-futures funding rate and long/short crowding bias"
    )


def fetch_whale_wallets(coin: str = "ETH") -> Evidence:
    """Re-check balances for a small curated list of publicly known large exchange wallets.

    This is a free/no-key proxy for whale tracking, not a live whale-discovery feed: it does not
    find new large holders, it re-queries a fixed, source-cited address list against free public
    balance endpoints (blockchain.info for BTC, public JSON-RPC for ETH/BNB).
    """
    coin = coin.upper()
    addresses = KNOWN_WHALE_ADDRESSES.get(coin)
    if not addresses:
        raise NotImplementedError(f"Whale wallet tracking is not yet supported for {coin}")

    wallets = []
    if coin == "BTC":
        source_url = "https://blockchain.info/balance?active=" + "|".join(item["address"] for item in addresses)
        payload = _get_json(source_url)
        for item in addresses:
            balance = payload.get(item["address"], {}).get("final_balance")
            if balance is None:
                raise ValueError(f"blockchain.info returned no balance for {item['address']}")
            wallets.append({**item, "balance": round(balance / 1e8, 4), "explorer_url": WHALE_EXPLORER_URL["BTC"].format(address=item["address"])})
    else:
        source_url = "https://ethereum.publicnode.com" if coin == "ETH" else "https://bsc-dataseed.binance.org/"
        for item in addresses:
            result = _post_json(source_url, {"jsonrpc": "2.0", "id": 1, "method": "eth_getBalance", "params": [item["address"], "latest"]})
            hex_balance = result.get("result")
            if not hex_balance:
                raise ValueError(f"{source_url} returned no balance for {item['address']}")
            wallets.append({**item, "balance": round(int(hex_balance, 16) / 1e18, 4), "explorer_url": WHALE_EXPLORER_URL[coin].format(address=item["address"])})

    return Evidence(
        f"EV-WHALE-{coin}-001", "Public balance check (curated known addresses)", source_url, datetime.now(timezone.utc).isoformat(),
        "whale", coin, "current", {"wallets": wallets, "note": "僅追蹤已知大型交易所/機構地址的即時餘額，非全網即時巨鯨偵測"}, 0.65,
        {"addresses": [item["address"] for item in addresses]}, f"Known large-wallet balance snapshot for {coin}"
    )


def fetch_klines(symbol: str, interval: str, limit: int = 1000) -> list[dict]:
    """Fetch OHLCV candles from Binance's public spot klines endpoint (free, no key required)."""
    url = f"https://api.binance.com/api/v3/klines?symbol={quote(symbol)}&interval={interval}&limit={limit}"
    raw = _get_json(url)
    if not raw:
        raise ValueError(f"Binance klines returned no data for {symbol} {interval}")
    return [{"close": float(row[4]), "high": float(row[2]), "low": float(row[3]), "volume": float(row[5])} for row in raw]


def fetch_vegas_signal(coin: str = "ETH") -> Evidence:
    """Vegas Channel (EMA144-987) + RSI(6) + volume-confirmed entry/exit, per the user-supplied
    Pine Script. Runs on two timeframes: 4h for trend context, 1h for the execution trigger --
    this needs ~1000 bars per timeframe to seed EMA987, which is why it fetches Binance klines
    directly instead of reusing the project's usual 14-day evidence window.
    """
    coin = coin.upper()
    symbol = FUTURES_SYMBOLS[coin]
    timeframes = {}
    for timeframe in ("4h", "1h"):
        candles = fetch_klines(symbol, timeframe, limit=1000)
        timeframes[timeframe] = analyze_vegas_channel(candles)
    alignment = check_timeframe_alignment("4h", timeframes["4h"]["trend"], "1h", timeframes["1h"]["trend"])

    return Evidence(
        f"EV-VEGAS-{coin}-001", "Binance Klines (Vegas Channel + RSI strategy)",
        f"https://api.binance.com/api/v3/klines?symbol={symbol}", datetime.now(timezone.utc).isoformat(),
        "vegas_channel", coin, "4h trend / 1h execution", {
            "symbol": symbol, "trend_timeframe": "4h", "execution_timeframe": "1h",
            "4h": timeframes["4h"], "1h": timeframes["1h"], "alignment": alignment,
        }, 0.70,
        {"symbol": symbol, "bars_per_timeframe": 1000}, f"{coin} Vegas Channel + RSI(6) entry/exit state on 4h trend and 1h execution timeframes"
    )


def fetch_long_short_ratio(coin: str = "ETH", period: str = "1h", limit: int = 24) -> Evidence:
    """Top-trader long/short POSITION ratio (position size, not account headcount) from Binance's
    free public futures-data endpoint. Includes recent history for charting, plus a "feasibility"
    percentage: how much of the recent window agrees with the current long/short bias.
    """
    coin = coin.upper()
    symbol = FUTURES_SYMBOLS[coin]
    url = f"https://fapi.binance.com/futures/data/topLongShortPositionRatio?symbol={quote(symbol)}&period={period}&limit={limit}"
    rows = _get_json(url)
    if not rows:
        raise ValueError(f"Binance returned no long/short ratio data for {symbol}")

    history = [{
        "time": datetime.fromtimestamp(int(row["timestamp"]) / 1000, tz=timezone.utc).isoformat(),
        "long_pct": round(float(row["longAccount"]) * 100, 2),
        "short_pct": round(float(row["shortAccount"]) * 100, 2),
        "ratio": round(float(row["longShortRatio"]), 4),
    } for row in rows]

    current = history[-1]
    bias = "long_dominant" if current["ratio"] > 1.02 else "short_dominant" if current["ratio"] < 0.98 else "balanced"
    current_is_long = current["ratio"] > 1.0
    same_side = sum(1 for point in history if (point["ratio"] > 1.0) == current_is_long)
    consistency_pct = round(same_side / len(history) * 100, 1)

    return Evidence(
        f"EV-LSRATIO-{coin}-001", "Binance Futures Data (top-trader position ratio)", url, datetime.now(timezone.utc).isoformat(),
        "long_short_ratio", coin, f"last {limit}x{period}", {
            "symbol": symbol, "period": period, "history": history, "current": current,
            "bias": bias, "consistency_pct": consistency_pct,
        }, 0.70,
        {"endpoint": url, "points": len(history)}, f"{coin} top-trader long/short position ratio and bias consistency"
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
        "ETH": "Ethereum",
        "BNB": "BNB Smart Chain",
        "SOL": "Solana",
        "XRP": "XRP Ledger",
        "BTC": "Bitcoin",
    }
    endpoints = {
        "ETH": "https://ethereum.publicnode.com",
        "BNB": "https://bsc-dataseed.binance.org/",
        "SOL": "https://api.mainnet-beta.solana.com",
        "XRP": "https://xrplcluster.com/",
        "BTC": "https://blockchain.info/q/getblockcount",
    }
    chain_name, endpoint = chain_config[coin], endpoints[coin]
    if coin in {"ETH", "BNB"}:
        url = endpoint
        payload = _post_json(url, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})
        value = payload.get("result")
        if not value or "error" in payload:
            raise ValueError(f"{chain_name} RPC returned no block number")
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
        matched_positive, matched_negative = sorted(words & positive_words), sorted(words & negative_words)
        positive += len(matched_positive)
        negative += len(matched_negative)
        posts.append({
            "title": title,
            "url": "https://www.reddit.com" + data.get("permalink", ""),
            "created_utc": data.get("created_utc"),
            "score": data.get("score", 0),
            "comments": data.get("num_comments", 0),
            "matched_positive": matched_positive,
            "matched_negative": matched_negative,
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
        matched_positive, matched_negative = sorted(words & positive_words), sorted(words & negative_words)
        positive += len(matched_positive)
        negative += len(matched_negative)
        handle = item.get("author", {}).get("handle", "")
        rkey = item.get("uri", "").rsplit("/", 1)[-1]
        posts.append({
            "text": text[:500],
            "url": f"https://bsky.app/profile/{handle}/post/{rkey}" if handle and rkey else "",
            "indexed_at": item.get("indexedAt"),
            "likes": item.get("likeCount", 0),
            "replies": item.get("replyCount", 0),
            "reposts": item.get("repostCount", 0),
            "matched_positive": matched_positive,
            "matched_negative": matched_negative,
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
        matched_positive, matched_negative = sorted(words & positive_words), sorted(words & negative_words)
        positive += len(matched_positive)
        negative += len(matched_negative)
        object_id = hit.get("objectID", "")
        posts.append({
            "text": text[:500],
            "url": hit.get("url") or f"https://news.ycombinator.com/item?id={object_id}",
            "created_at": hit.get("created_at"),
            "points": hit.get("points") or 0,
            "comments": hit.get("num_comments") or 0,
            "matched_positive": matched_positive,
            "matched_negative": matched_negative,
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
    for label, loader in (("market", fetch_coingecko), ("news", fetch_news_rss), ("onchain", fetch_onchain), ("social", fetch_social), ("derivatives", fetch_funding_rate), ("whale", fetch_whale_wallets), ("vegas_channel", fetch_vegas_signal), ("long_short_ratio", fetch_long_short_ratio)):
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
            if fallback is None and label == "derivatives":
                fallback = Evidence(
                    f"EV-DERIV-{coin}-FALLBACK", "Offline funding-rate fixture", "https://example.com/derivatives", datetime.now(timezone.utc).isoformat(),
                    "derivatives", coin, "current", {"status": "unavailable", "reason": type(error).__name__, "bias": "unknown"}, 0.20,
                    {"fallback": True, "error_type": type(error).__name__}, f"Funding rate unavailable for {coin}; do not treat fallback as live evidence"
                )
            if fallback is None and label == "whale":
                status = "unsupported" if isinstance(error, NotImplementedError) else "unavailable"
                fallback = Evidence(
                    f"EV-WHALE-{coin}-FALLBACK", "Offline whale-wallet fixture", "https://example.com/whale", datetime.now(timezone.utc).isoformat(),
                    "whale", coin, "current", {"wallets": [], "status": status, "reason": type(error).__name__}, 0.20,
                    {"fallback": True, "error_type": type(error).__name__}, f"Whale wallet data unavailable for {coin}; do not treat fallback as live evidence"
                )
            if fallback is None and label == "vegas_channel":
                fallback = Evidence(
                    f"EV-VEGAS-{coin}-FALLBACK", "Offline Vegas Channel fixture", "https://example.com/vegas", datetime.now(timezone.utc).isoformat(),
                    "vegas_channel", coin, "4h trend / 1h execution", {"status": "unavailable", "reason": type(error).__name__, "4h": None, "1h": None, "alignment": None}, 0.20,
                    {"fallback": True, "error_type": type(error).__name__}, f"Vegas Channel signal unavailable for {coin}; do not treat fallback as live evidence"
                )
            if fallback is None and label == "long_short_ratio":
                fallback = Evidence(
                    f"EV-LSRATIO-{coin}-FALLBACK", "Offline long/short ratio fixture", "https://example.com/long_short_ratio", datetime.now(timezone.utc).isoformat(),
                    "long_short_ratio", coin, "current", {"status": "unavailable", "reason": type(error).__name__, "history": [], "current": None, "bias": "unknown", "consistency_pct": None}, 0.20,
                    {"fallback": True, "error_type": type(error).__name__}, f"Long/short ratio unavailable for {coin}; do not treat fallback as live evidence"
                )
            if fallback is None:
                raise
            evidence.append(fallback)
            log.append(f"{label}:fallback:{type(error).__name__}")
    return evidence, log
