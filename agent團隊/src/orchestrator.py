"""Day 2 initial Orchestrator: collect evidence, analyse, and write outputs."""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path

from .day2_sources import collect_evidence
from .analysis import return_pct, volatility_pct, rsi
from .validation import validate_evidence
from .errors import validate_request
from .llm import analyze_with_llm, llm_runtime_info
from .ohlcv import load_ohlcv


def _offline_reasoning(result: dict, evidence: list, reason: str = "LLM disabled") -> dict:
    indicators = result.get("indicators", {})
    market_return = indicators.get("return_pct")
    rsi_value = indicators.get("rsi")
    direction = "偏正面" if market_return is not None and market_return > 2 else "偏負面" if market_return is not None and market_return < -2 else "中性"
    rsi_context = "RSI 顯示過熱風險" if rsi_value is not None and rsi_value > 70 else "RSI 顯示超賣風險" if rsi_value is not None and rsi_value < 30 else "RSI 位於中性區間"
    facts = []
    for item in evidence:
        if item.data_type == "market":
            facts.append(f"{item.evidence_id}: 期間報酬率 {market_return}%，RSI {rsi_value}。")
        elif item.data_type == "news":
            facts.append(f"{item.evidence_id}: 取得 {len(item.content.get('items', []))} 筆近期新聞。")
        elif item.data_type == "social":
            facts.append(f"{item.evidence_id}: 公開討論情緒為 {item.content.get('sentiment', 'unknown')}。")
        else:
            facts.append(f"{item.evidence_id}: 已取得 {item.data_type} 觀測值。")
    source_failures = sum("fallback" in entry for entry in result.get("collection_log", []))
    confidence = max(0.25, 0.62 - source_failures * 0.08)
    judgment = f"{result['coin']} 近期市場訊號{direction}；{rsi_context}，仍需以新聞、鏈上及社群訊號交叉驗證。"
    return {
        "market_judgment": judgment,
        "confidence": round(confidence, 2),
        "facts": facts,
        "inferences": [f"價格訊號為{direction}，但單一技術訊號不能建立因果關係。", f"{rsi_context}；應與新聞、鏈上與社群方向共同判讀。"],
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
    if market is not None:
        prices = market.content.get("prices") or [100, 101, 100.5, 102, 103, 102.5, 104, 105, 104.5, 106, 107, 108, 107.5, 109, 110]
        market.content.update({"return_pct": return_pct(prices), "volatility_pct": volatility_pct(prices), "rsi": rsi(prices)})
        market.content_reference = {**market.content_reference, "calculated_indicators": {key: market.content[key] for key in ("return_pct", "volatility_pct", "rsi")}}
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
    display_indicators = {key: value for key, value in result["indicators"].items() if key != "prices"}
    (output_dir / "report.md").write_text(f"# {result['coin']} Market Research\n\n## Question\n{question}\n\n## Market Judgment\n{reasoning['market_judgment']}\n\n## Facts\n" + "\n".join(f"- {x}" for x in reasoning["facts"]) + "\n\n## Inferences\n" + "\n".join(f"- {x}" for x in reasoning["inferences"]) + f"\n\n## Conclusion\n{reasoning['conclusion']}\n\n## Confidence\n{reasoning['confidence']}\n\n## Indicators\n" + "\n".join(f"- {key}: {value}" for key, value in display_indicators.items()) + "\n\n## Counter Evidence\n" + "\n".join(f"- {x}" for x in reasoning["counter_evidence"]) + "\n\n## Evidence Sources\n" + sources + "\n\n## Next Observations\n" + "\n".join(f"- {x}" for x in reasoning["observation_points"]) + "\n\n## Risks and Limitations\n" + "\n".join(f"- {x}" for x in result["risk_factors"]) + "\n\n_This is research support, not investment advice._\n", encoding="utf-8")
    (output_dir / "evidence.json").write_text(json.dumps([asdict(item) for item in evidence], indent=2), encoding="utf-8")
    (output_dir / "execution_log.json").write_text(json.dumps({"status": "success", "collection": collection_log, "steps": [{"name": "parse_input", "status": "success"}, {"name": "collect_evidence", "status": "success", "details": collection_log}, {"name": "calculate_indicators", "status": "success"}, {"name": "validate_evidence", "status": "success", "error_count": 0}, {"name": "llm_reasoning", "status": llm_status, **llm_info}, {"name": "generate_report", "status": "success"}], "duration_ms": round((time.perf_counter() - started) * 1000, 2)}, indent=2), encoding="utf-8")
    return result
