"""Day 1: mock-data end-to-end MVP flow.

This deliberately avoids external APIs and LLM calls so the team can validate
contracts and integration on the first day.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class Evidence:
    evidence_id: str
    source: str
    source_url: str
    fetched_at: str
    data_type: str
    coin: str
    time_range: str
    content: dict
    reliability_score: float
    content_reference: dict = field(default_factory=dict)
    related_claim: str = ""

    def __post_init__(self):
        if not self.content_reference:
            self.content_reference = {"summary": self.content, "time_range": self.time_range}
        if not self.related_claim:
            self.related_claim = f"{self.coin} {self.data_type} evidence used in the market analysis"


def mock_evidence(coin: str = "ETH") -> list[Evidence]:
    now = datetime.now(timezone.utc).isoformat()
    return [
        Evidence(
            "EV-001", "MockMarket", "https://example.com/market", now,
            "market", coin, "14d", {"return_pct": 8.2, "rsi": 61.4}, 0.80
        ),
        Evidence(
            "EV-002", "MockNews", "https://example.com/news", now,
            "news", coin, "14d", {"headline": "Network activity remains elevated", "sentiment": "positive"}, 0.60
        ),
        Evidence(
            "EV-003", "MockSocial", "https://example.com/social", now,
            "social", coin, "14d", {"sentiment": "mixed", "confidence": 0.45}, 0.35
        ),
    ]


def run(coin: str, question: str, output_dir: Path) -> dict:
    evidence = mock_evidence(coin)
    report = {
        "coin": coin,
        "question": question,
        "summary": f"{coin} shows a moderately positive 14-day market signal, with mixed social sentiment.",
        "signals": {"market": "positive", "news": "positive", "social": "mixed", "consistency": "partially_consistent"},
        "risk_factors": ["Mock data only", "Social sentiment has low reliability"],
        "evidence_ids": [item.evidence_id for item in evidence],
        "disclaimer": "For research demonstration only; not investment advice.",
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.md").write_text(
        f"# {coin} Market Research\n\n## Question\n{question}\n\n## Summary\n{report['summary']}\n\n## Signals\n"
        + "\n".join(f"- {key}: {value}" for key, value in report["signals"].items())
        + "\n\n## Risks\n" + "\n".join(f"- {risk}" for risk in report["risk_factors"])
        + f"\n\n## Evidence\n{', '.join(report['evidence_ids'])}\n\n_{report['disclaimer']}_\n",
        encoding="utf-8",
    )
    (output_dir / "evidence.json").write_text(json.dumps([asdict(item) for item in evidence], indent=2), encoding="utf-8")
    (output_dir / "execution_log.json").write_text(json.dumps({"status": "success", "steps": ["parse_input", "load_mock_evidence", "generate_report"]}, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    run("ETH", "近期上漲的主要原因是什麼？", Path(__file__).parents[1] / "outputs")
    print("Day 1 MVP completed")
