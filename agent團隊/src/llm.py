"""Provider-neutral LLM reasoning adapters for Gemini and OpenAI."""

from __future__ import annotations

import json
import os
from urllib.parse import quote
from urllib.request import Request, urlopen


ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "market_judgment": {"type": "string"},
        "confidence": {"type": "number"},
        "facts": {"type": "array", "items": {"type": "string"}},
        "inferences": {"type": "array", "items": {"type": "string"}},
        "conclusion": {"type": "string"},
        "counter_evidence": {"type": "array", "items": {"type": "string"}},
        "observation_points": {"type": "array", "items": {"type": "string"}},
        "cited_evidence_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["market_judgment", "confidence", "facts", "inferences", "conclusion", "counter_evidence", "observation_points", "cited_evidence_ids"],
    "additionalProperties": False,
}


def build_prompt(coin: str, question: str, evidence: list[dict]) -> str:
    return ("You are a crypto market research analyst. Use only the supplied evidence. "
            "Separate facts from inferences and conclusion. Do not provide buy/sell advice. "
            "Cite evidence IDs for every material claim and lower confidence when signals conflict.\n\n"
            + json.dumps({"coin": coin, "question": question, "evidence": evidence}, ensure_ascii=False))


def configured_provider() -> str:
    """Return the explicitly selected provider, or infer one from available keys."""
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if not provider:
        if os.getenv("GEMINI_API_KEY"):
            return "gemini"
        if os.getenv("OPENAI_API_KEY"):
            return "openai"
        return "none"
    if provider not in {"gemini", "openai", "none"}:
        raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")
    return provider


def llm_is_configured() -> bool:
    provider = configured_provider()
    return (
        provider == "gemini" and bool(os.getenv("GEMINI_API_KEY"))
    ) or (
        provider == "openai" and bool(os.getenv("OPENAI_API_KEY"))
    )


def llm_runtime_info() -> dict:
    provider = configured_provider()
    model = (
        os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
        if provider == "gemini"
        else os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        if provider == "openai"
        else None
    )
    return {"provider": provider, "model": model}


def _parse_json_output(output_text: str | None) -> dict:
    if not output_text:
        raise ValueError("LLM response contained no structured output")
    result = json.loads(output_text)
    missing = set(ANALYSIS_SCHEMA["required"]) - set(result)
    if missing:
        raise ValueError(f"LLM response missing required fields: {sorted(missing)}")
    confidence = result.get("confidence")
    if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise ValueError("LLM confidence must be between 0 and 1")
    return result


def _analyze_openai(coin: str, question: str, evidence: list[dict]) -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    payload = {
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        "input": build_prompt(coin, question, evidence),
        "text": {"format": {"type": "json_schema", "name": "market_analysis", "strict": True, "schema": ANALYSIS_SCHEMA}},
        "store": False,
    }
    request = Request("https://api.openai.com/v1/responses", data=json.dumps(payload).encode(), headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=60) as response:
        raw = json.loads(response.read().decode())
    output_text = raw.get("output_text")
    if not output_text:
        for item in raw.get("output", []):
            for content in item.get("content", []):
                if content.get("type") in {"output_text", "text"}:
                    output_text = content.get("text")
                    break
    return _parse_json_output(output_text)


def _analyze_gemini(coin: str, question: str, evidence: list[dict]) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": build_prompt(coin, question, evidence)}],
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": ANALYSIS_SCHEMA,
            "temperature": 0.2,
        },
    }
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(model, safe='')}:generateContent"
    )
    request = Request(
        endpoint,
        data=json.dumps(payload).encode(),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "User-Agent": "hoyabit-market-research-agent/1.0",
        },
        method="POST",
    )
    with urlopen(request, timeout=60) as response:
        raw = json.loads(response.read().decode())
    candidates = raw.get("candidates", [])
    if not candidates:
        reason = raw.get("promptFeedback", {}).get("blockReason", "no candidates")
        raise ValueError(f"Gemini response blocked or empty: {reason}")
    parts = candidates[0].get("content", {}).get("parts", [])
    output_text = "".join(part.get("text", "") for part in parts)
    return _parse_json_output(output_text)


def analyze_with_llm(coin: str, question: str, evidence: list[dict]) -> dict:
    provider = configured_provider()
    if provider == "gemini":
        return _analyze_gemini(coin, question, evidence)
    if provider == "openai":
        return _analyze_openai(coin, question, evidence)
    raise RuntimeError("No LLM provider is configured")
