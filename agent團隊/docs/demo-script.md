# 5 分鐘 Demo／簡報講稿

## 0:00–0:40 問題

加密貨幣研究通常需要手動查價格、新聞、社群與鏈上資料。我們的 Agent 團隊將這些步驟整合成一條可追溯流程。

## 0:40–1:20 解法

使用者輸入幣種與問題，Orchestrator 分派市場與新聞工具，Evidence Validator 檢查來源，再由分析模組產出指標與報告。

## 1:20–2:40 實際 Demo

輸入 ETH 與「近期上漲的主要原因是什麼？」。展示摘要、RSI、報酬率、波動率、Evidence ID、來源 URL 與風險提醒。

## 2:40–3:35 可靠性

每個結論連回 Evidence ID；Execution Log 記錄每一步狀態與耗時；API 失敗會回退 mock data，避免 Demo 中斷。

## 3:35–4:20 團隊分工

Data Engineer 負責資料，Agent Engineer 負責 Orchestrator，Research Analyst 負責指標，Product QA 負責 UI 與測試，PM 負責整合與交付。

## 4:20–5:00 限制與下一步

目前是 MVP，社群與 on-chain 仍有限制。下一步是接入正式資料、LLM、更多幣種與雲端部署。

