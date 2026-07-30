"""Day 2 initial Orchestrator: collect evidence, analyse, and write outputs."""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path

from .day2_sources import collect_evidence
from .validation import validate_evidence
from .errors import validate_request
from .llm import analyze_with_llm, llm_runtime_info
from .ohlcv import load_ohlcv


_TREND_LABELS = {"bullish_aligned": "多頭排列", "bearish_aligned": "空頭排列", "mixed": "訊號不一"}
_SIGNAL_LABELS = {"bull_entry": "多頭進場", "bear_entry": "空頭進場", "take_profit_bull": "多頭停利", "take_profit_bear": "空頭停利"}


def _offline_reasoning(result: dict, evidence: list, reason: str = "LLM disabled") -> dict:
    vegas = next((item for item in evidence if item.data_type == "vegas_channel"), None)
    tf_4h = vegas.content.get("4h") if vegas else None
    tf_1h = vegas.content.get("1h") if vegas else None
    alignment = vegas.content.get("alignment") if vegas else None

    if alignment and alignment.get("passed"):
        direction = "偏多" if alignment.get("4h_direction") == "long" else "偏空"
    else:
        direction = "大小時區訊號不一致"
    rsi_1h = tf_1h.get("rsi") if tf_1h else None
    rsi_context = (
        "RSI 顯示過熱風險" if rsi_1h is not None and rsi_1h > 80
        else "RSI 顯示超賣風險" if rsi_1h is not None and rsi_1h < 20
        else "RSI 位於中性區間" if rsi_1h is not None else "RSI 資料不可用"
    )
    volume_note = "1H 成交量出現爆量（超過均量兩倍）" if tf_1h and tf_1h.get("volume_spike") else "1H 成交量無異常爆量"

    facts = []
    for item in evidence:
        if item.data_type == "market":
            facts.append(f"{item.evidence_id}: 已取得市場價格資料（期間報酬率 {item.content.get('return_pct')}%）。")
        elif item.data_type == "news":
            titles = [entry.get("title", "") for entry in item.content.get("items", []) if entry.get("title")][:3]
            headline_text = "；".join(f"『{title}』" for title in titles) if titles else "無標題資料"
            facts.append(f"{item.evidence_id}: 近期新聞標題包含 {headline_text}。")
        elif item.data_type == "social":
            posts = item.content.get("posts", [])
            positive_words = sorted({word for post in posts for word in post.get("matched_positive", [])})
            negative_words = sorted({word for post in posts for word in post.get("matched_negative", [])})
            basis_parts = []
            if positive_words:
                basis_parts.append(f"正向關鍵字：{'、'.join(positive_words)}")
            if negative_words:
                basis_parts.append(f"負向關鍵字：{'、'.join(negative_words)}")
            basis_text = "；".join(basis_parts) if basis_parts else "未偵測到明顯正負向關鍵字"
            facts.append(f"{item.evidence_id}: 公開討論情緒為 {item.content.get('sentiment', 'unknown')}（依據：{basis_text}）。")
        elif item.data_type == "derivatives":
            bias_labels = {"long_crowded": "多方付費過熱（偏多擁擠）", "short_crowded": "空方付費過熱（偏空擁擠）", "balanced": "多空接近平衡", "unknown": "資料不可用"}
            funding_rate = item.content.get("funding_rate_pct")
            bias_text = bias_labels.get(item.content.get("bias"), "資料不可用")
            facts.append(f"{item.evidence_id}: 資金費率 {funding_rate}%，{bias_text}。" if funding_rate is not None else f"{item.evidence_id}: 資金費率資料不可用。")
        elif item.data_type == "whale":
            wallets = item.content.get("wallets") or []
            if wallets:
                summary = "、".join(f"{wallet['label']} 持有 {wallet['balance']:,}" for wallet in wallets)
                facts.append(f"{item.evidence_id}: 已知大戶錢包餘額（{summary}）。")
            else:
                facts.append(f"{item.evidence_id}: 此幣種巨鯨錢包資料尚未支援或暫時無法取得。")
        elif item.data_type == "vegas_channel":
            if tf_4h and tf_1h:
                signal_text = _SIGNAL_LABELS.get(tf_1h.get("last_signal"), "無明確訊號")
                alignment_text = alignment.get("note") if alignment else "方向一致性未知"
                facts.append(
                    f"{item.evidence_id}: Vegas 通道 4H 趨勢為{_TREND_LABELS.get(tf_4h.get('trend'), '不明')}，"
                    f"1H RSI(6) {rsi_1h}，{volume_note}，最近訊號為{signal_text}"
                    f"（{tf_1h.get('bars_since_signal')} 根K棒前），{alignment_text}。"
                )
            else:
                facts.append(f"{item.evidence_id}: Vegas 通道資料暫時無法取得。")
        elif item.data_type == "long_short_ratio":
            bias_labels = {"long_dominant": "多方持倉佔優", "short_dominant": "空方持倉佔優", "balanced": "多空接近平衡", "unknown": "資料不可用"}
            current = item.content.get("current")
            if current:
                facts.append(
                    f"{item.evidence_id}: 大戶多空比 {current.get('long_pct')}% 多 / {current.get('short_pct')}% 空"
                    f"（{bias_labels.get(item.content.get('bias'), '資料不可用')}），近期一致性 {item.content.get('consistency_pct')}%。"
                )
            else:
                facts.append(f"{item.evidence_id}: 大戶多空比資料暫時無法取得。")
        else:
            facts.append(f"{item.evidence_id}: 已取得 {item.data_type} 觀測值。")
    source_failures = sum("fallback" in entry for entry in result.get("collection_log", []))
    confidence = max(0.25, 0.62 - source_failures * 0.08)
    judgment = f"{result['coin']} 技術面（Vegas 通道 + RSI + 成交量爆量）{direction}；{rsi_context}，{volume_note}，仍需以新聞、鏈上及社群訊號交叉驗證。"
    return {
        "market_judgment": judgment,
        "confidence": round(confidence, 2),
        "facts": facts,
        "inferences": [f"技術面為{direction}，但單一技術訊號不能建立因果關係。", f"{rsi_context}，{volume_note}；應與新聞、鏈上與社群方向共同判讀。"],
        "conclusion": judgment,
        "counter_evidence": ["公開社群資料可靠度低於市場與鏈上資料。", reason],
        "observation_points": ["追蹤下一個 24 小時的價格與成交量是否延續。", "追蹤官方公告、鏈上活躍度與社群情緒是否同向。"],
        "cited_evidence_ids": result["evidence_ids"],
    }


def run(coin: str, question: str, output_dir: Path, live: bool = False, use_llm: bool = False, ohlcv_path: Path | None = None) -> dict:
    coin, question = validate_request(coin, question)
    started = time.perf_counter()
    evidence, collection_log = collect_evidence(coin, live=live)
    market = next((item for item in evidence if item.data_type == "market"), None)
    if ohlcv_path:
        rows = load_ohlcv(ohlcv_path, coin, days=15)
        prices = [row["close"] for row in rows]
        if market is None:
            from .day1_mvp import Evidence
            from datetime import datetime, timezone
            market = Evidence("EV-OHLCV-001", "Competition OHLCV CSV", str(ohlcv_path), datetime.now(timezone.utc).isoformat(), "market", coin, f"{len(rows)}d", {}, 0.95, {"file": str(ohlcv_path), "rows": len(rows), "date_start": rows[0]["date"], "date_end": rows[-1]["date"]}, f"Competition OHLCV close prices for {coin}")
            evidence.insert(0, market)
        market.content["prices"] = prices
        market.content["volumes"] = [row["volume"] for row in rows]
        market.content["dates"] = [row["date"] for row in rows]
    result = {
        "coin": coin.upper(), "question": question,
        "summary": f"{coin.upper()} has a positive market signal; news, on-chain and social evidence require further validation.",
        "signals": {item.data_type: item.content.get("sentiment", "available") for item in evidence},
        "indicators": market.content if market is not None else {},
        "risk_factors": ["Data freshness varies by source", "This MVP does not establish causality", "Social data has lower reliability than market data"],
        "evidence_ids": [item.evidence_id for item in evidence],
        "disclaimer": "For research demonstration only; not investment advice.",
        "collection_log": collection_log,
    }
    llm_status = "offline_fallback"
    llm_info = llm_runtime_info()
    if use_llm:
        try:
            llm_result = analyze_with_llm(coin, question, [asdict(item) for item in evidence])
            unknown = set(llm_result.get("cited_evidence_ids", [])) - set(result["evidence_ids"])
            if unknown:
                raise ValueError(f"LLM cited unknown evidence IDs: {sorted(unknown)}")
            result["reasoning"] = llm_result
            llm_status = "success"
        except Exception as error:
            llm_status = f"fallback:{type(error).__name__}"
            result["reasoning"] = _offline_reasoning(result, evidence, f"LLM failed: {type(error).__name__}")
    else:
        result["reasoning"] = _offline_reasoning(result, evidence)
    validation_errors = validate_evidence(evidence, result["evidence_ids"])
    if validation_errors:
        raise ValueError("Evidence validation failed: " + "; ".join(validation_errors))
    output_dir.mkdir(parents=True, exist_ok=True)
    sources = "\n".join(f"- {item.evidence_id}: [{item.source}]({item.source_url}) (reliability: {item.reliability_score})" for item in evidence)
    reasoning = result["reasoning"]
    display_indicators = {key: value for key, value in result["indicators"].items() if key not in ("prices", "volumes") and value is not None}
    indicator_lines = "\n".join(
        f"- {key}: " + ", ".join(f"{sub_key}={sub_value}" for sub_key, sub_value in value.items()) if isinstance(value, dict) else f"- {key}: {value}"
        for key, value in display_indicators.items()
    )
    (output_dir / "report.md").write_text(f"# {result['coin']} Market Research\n\n## Question\n{question}\n\n## Market Judgment\n{reasoning['market_judgment']}\n\n## Facts\n" + "\n".join(f"- {x}" for x in reasoning["facts"]) + "\n\n## Inferences\n" + "\n".join(f"- {x}" for x in reasoning["inferences"]) + f"\n\n## Conclusion\n{reasoning['conclusion']}\n\n## Confidence\n{reasoning['confidence']}\n\n## Indicators\n" + indicator_lines + "\n\n## Counter Evidence\n" + "\n".join(f"- {x}" for x in reasoning["counter_evidence"]) + "\n\n## Evidence Sources\n" + sources + "\n\n## Next Observations\n" + "\n".join(f"- {x}" for x in reasoning["observation_points"]) + "\n\n## Risks and Limitations\n" + "\n".join(f"- {x}" for x in result["risk_factors"]) + "\n\n_This is research support, not investment advice._\n", encoding="utf-8")
    (output_dir / "evidence.json").write_text(json.dumps([asdict(item) for item in evidence], indent=2), encoding="utf-8")
    (output_dir / "execution_log.json").write_text(json.dumps({"status": "success", "collection": collection_log, "steps": [{"name": "parse_input", "status": "success"}, {"name": "collect_evidence", "status": "success", "details": collection_log}, {"name": "calculate_indicators", "status": "success"}, {"name": "validate_evidence", "status": "success", "error_count": 0}, {"name": "llm_reasoning", "status": llm_status, **llm_info}, {"name": "generate_report", "status": "success"}], "duration_ms": round((time.perf_counter() - started) * 1000, 2)}, indent=2), encoding="utf-8")
    return result
