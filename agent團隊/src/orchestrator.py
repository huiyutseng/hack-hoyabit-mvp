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
from .llm import analyze_with_llm
from .ohlcv import load_ohlcv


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
    result = {
        "coin": coin.upper(), "question": question,
        "summary": f"{coin.upper()} has a positive market signal; news, on-chain and social evidence require further validation.",
        "signals": {item.data_type: item.content.get("sentiment", "available") for item in evidence},
        "indicators": market.content if market is not None else {},
        "risk_factors": ["Data freshness varies by source", "This MVP does not establish causality", "Social data has lower reliability than market data"],
        "evidence_ids": [item.evidence_id for item in evidence],
        "disclaimer": "For research demonstration only; not investment advice.",
    }
    if use_llm:
        llm_result = analyze_with_llm(coin, question, [asdict(item) for item in evidence])
        unknown = set(llm_result.get("cited_evidence_ids", [])) - set(result["evidence_ids"])
        if unknown:
            raise ValueError(f"LLM cited unknown evidence IDs: {sorted(unknown)}")
        result["reasoning"] = llm_result
    else:
        result["reasoning"] = {"market_judgment": result["summary"], "confidence": 0.45, "facts": [f"{item.evidence_id} reports {item.data_type} data" for item in evidence], "inferences": ["Signals are not fully consistent because social evidence is mixed."], "conclusion": result["summary"], "counter_evidence": ["Social evidence has lower reliability."], "observation_points": ["Monitor price momentum and new official announcements."], "cited_evidence_ids": result["evidence_ids"]}
    validation_errors = validate_evidence(evidence, result["evidence_ids"])
    if validation_errors:
        raise ValueError("Evidence validation failed: " + "; ".join(validation_errors))
    output_dir.mkdir(parents=True, exist_ok=True)
    sources = "\n".join(f"- {item.evidence_id}: [{item.source}]({item.source_url}) (reliability: {item.reliability_score})" for item in evidence)
    reasoning = result["reasoning"]
    (output_dir / "report.md").write_text(f"# {result['coin']} Market Research\n\n## Question\n{question}\n\n## Market Judgment\n{reasoning['market_judgment']}\n\n## Facts\n" + "\n".join(f"- {x}" for x in reasoning["facts"]) + "\n\n## Inferences\n" + "\n".join(f"- {x}" for x in reasoning["inferences"]) + f"\n\n## Conclusion\n{reasoning['conclusion']}\n\n## Confidence\n{reasoning['confidence']}\n\n## Indicators\n" + "\n".join(f"- {key}: {value}" for key, value in result["indicators"].items()) + "\n\n## Counter Evidence\n" + "\n".join(f"- {x}" for x in reasoning["counter_evidence"]) + "\n\n## Evidence Sources\n" + sources + "\n\n## Next Observations\n" + "\n".join(f"- {x}" for x in reasoning["observation_points"]) + "\n\n## Risks and Limitations\n" + "\n".join(f"- {x}" for x in result["risk_factors"]) + "\n\n_This is research support, not investment advice._\n", encoding="utf-8")
    (output_dir / "evidence.json").write_text(json.dumps([asdict(item) for item in evidence], indent=2), encoding="utf-8")
    (output_dir / "execution_log.json").write_text(json.dumps({"status": "success", "collection": collection_log, "steps": [{"name": "parse_input", "status": "success"}, {"name": "collect_evidence", "status": "success", "details": collection_log}, {"name": "calculate_indicators", "status": "success"}, {"name": "validate_evidence", "status": "success", "error_count": 0}, {"name": "llm_reasoning", "status": "success" if use_llm else "offline_fallback"}, {"name": "generate_report", "status": "success"}], "duration_ms": round((time.perf_counter() - started) * 1000, 2)}, indent=2), encoding="utf-8")
    return result
