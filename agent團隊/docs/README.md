# Agent 團隊 MVP

## 1. 專案目的

輸入幣種與研究問題，於 15 分鐘內產出具備資料來源、Evidence ID、技術指標、新聞／社群訊號與風險提醒的市場研究報告。

## 2. 安裝與執行

需要 Python 3.10+。本專案僅使用 Python 標準函式庫。

```powershell
cd "C:\Users\Vincent\Documents\麥肯錫顧問報告skill\agent團隊"
python -m unittest discover -s tests -v
python -m src.app
```

瀏覽 `http://127.0.0.1:8000`。若使用真實資料，呼叫 Orchestrator 時將 `live=True`；失敗時會自動回退至 mock data。

## 3. API Key 設定

目前 CoinGecko Demo 介面與 Google News RSS 不要求 API Key。若要啟用真正的 LLM 推理，請複製 `.env.example` 成 `.env`（不要提交到 Git）：

```text
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.6-flash

# Alternative provider
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
```

設定 `LLM_PROVIDER=gemini` 與 `GEMINI_API_KEY` 後，Web Demo 會自動啟用 Gemini 結構化 JSON 推理；未設定 Key 或呼叫失敗時，Orchestrator 會保留 deterministic fallback。若改用 OpenAI，設定 `LLM_PROVIDER=openai` 與 `OPENAI_API_KEY`。

若要使用主辦方五年 OHLCV CSV：

```python
from pathlib import Path
from src.orchestrator import run
run("SOL", "分析近期市場狀況", Path("outputs"), live=True, use_llm=True, ohlcv_path=Path("data/SOL.csv"))
```

程式不得把 Key 寫入報告、Execution Log 或前端畫面。

## 4. Demo 流程

1. 開啟首頁。
2. 輸入 `ETH`。
3. 輸入「近期上漲的主要原因是什麼？」。
4. 按下 Run analysis。
5. 確認摘要、RSI／報酬率／波動率與 Evidence ID。
6. 確認 `outputs-day5` 或固定 Demo 輸出中的三個檔案。

## 5. 架構圖

```mermaid
flowchart LR
  U[使用者：幣種＋問題] --> UI[Web Demo]
  UI --> O[Agent Orchestrator]
  O --> M[CoinGecko Market Adapter]
  O --> N[News RSS Adapter]
  O --> F[Fallback Mock Data]
  M --> E[Evidence Validator]
  N --> E
  F --> E
  E --> A[Indicator Analysis]
  A --> R[Report Generator]
  R --> OUT[report.md / evidence.json / execution_log.json]
```

## 6. 已知限制

- MVP 預設分析期間為 14 天。
- MVP 輸入驗證已支援 BTC、ETH、SOL、BNB、XRP；每個幣種的即時鏈上 provider 仍可能依公開 API 狀態 fallback。
- 社群與 on-chain 目前以 mock/fallback 為主。
- 技術指標基於示範價格序列，尚未接入完整歷史 OHLCV 計算。
- RSS 內容可能受來源格式與網路狀態影響。
- 報告是研究輔助，不是投資建議。

## AWS 部署

先完成 `aws login`，若已在 Secrets Manager 建立 LLM Key，取得其 ARN 後執行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\aws\deploy.ps1 -Region ap-northeast-1 -LLMProvider gemini -LLMSecretArn "arn:aws:secretsmanager:..."
```

Secrets Manager 的 SecretString 建議使用 JSON：

```json
{"LLM_PROVIDER":"gemini","GEMINI_API_KEY":"your_key_here","GEMINI_MODEL":"gemini-3.6-flash"}
```

腳本會建立 Lambda、公開 Function URL、CloudWatch Logs、IAM Role 與必要權限。架構與風險請見 `docs/aws-architecture.md`。
