# Hoyabit Crypto Research Agent

A multi-agent crypto research MVP that turns market data, news, on-chain signals, and social context into an evidence-backed research report with explicit risk notes.

## 中文摘要

這是一個加密貨幣市場研究 Agent MVP，將市場、新聞、鏈上與社群訊號整合成可追溯 Evidence 的研究報告，並清楚標示反方證據、資料限制與風險。

## What It Does

- Ingests and normalizes market and research-source data
- Orchestrates multi-source research with live-source fallbacks
- Calculates indicators and validates evidence quality
- Adds optional Gemini or OpenAI reasoning when configured
- Produces a report, evidence records, and an execution log
- Includes a local Web Demo and AWS SAM/Lambda deployment artifacts

## Architecture

```mermaid
flowchart LR
    A[Coin and research question] --> B[Orchestrator]
    B --> C[Market and source collection]
    C --> D[Indicators and analysis]
    D --> E[Evidence validation]
    E --> F[Optional LLM reasoning]
    F --> G[report.md]
    F --> H[evidence.json]
    F --> I[execution_log.json]
```

`src/orchestrator.py` coordinates collection, analysis, validation, optional LLM reasoning, and report generation. The application can fall back when a live source or LLM is unavailable.

## Tech Stack

- Python standard library
- Standard-library HTTP server for the local Web Demo
- Gemini and OpenAI API adapters
- AWS SAM and Lambda deployment artifacts
- `unittest` test suite

## Repository Evidence

The repository includes saved reports and deterministic fixtures for inspection. Its tests cover the staged MVP, orchestration, analysis, integration, real-input handling, LLM adapters, downloaded data, and production-readiness behavior.

## Getting Started

The local demo has no third-party Python dependency requirement.

```bash
cd agent團隊
python -m src.app
```

Open `http://127.0.0.1:8000`, select a supported coin, enter a research question, and start the analysis.

Optional LLM settings are documented in `agent團隊/.env.example`. Without a configured provider, the workflow uses its non-LLM reasoning path.

## Usage

The Web Demo calls the orchestrator and writes the current run to `outputs-day5/` as `report.md`, `evidence.json`, and `execution_log.json`. Evidence IDs in the report can be traced back to the saved evidence records.

Run the test suite from `agent團隊/` with:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

## Project Structure

```text
agent團隊/
├── src/              # orchestration, sources, analysis, validation, LLM, and Web Demo
├── tests/            # MVP, integration, adapter, and readiness tests
├── aws/              # AWS SAM template and deployment helper
├── demo-fixtures/    # deterministic demonstration inputs and outputs
├── lambda_handler.py # AWS Lambda entry point
└── outputs*/         # saved report, evidence, and execution-log examples
```

## Limitations and Disclaimer

Live APIs and LLM reasoning depend on local configuration and provider availability; fallback data may be used when a source fails. Generated findings are research output for demonstration and are not investment advice, trading instructions, or a promise of financial performance.
