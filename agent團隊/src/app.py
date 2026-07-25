"""Standard-library Web Demo for the HOYA BIT market research agent."""

from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from .errors import AgentInputError
from .llm import llm_is_configured
from .orchestrator import run


BASE_CSS = """
:root{font-family:Inter,"Noto Sans TC","Microsoft JhengHei",sans-serif;color:#eaf1ff;background:#07111f;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(circle at 85% 0,#173a62 0,#07111f 34%,#050b14 100%)}
a{color:#67e4c2;text-decoration:none}.wrap{width:min(1120px,calc(100% - 40px));margin:auto;padding:48px 0 72px}
.eyebrow{color:#67e4c2;font-size:12px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}
h1{font-size:clamp(34px,5vw,58px);line-height:1.06;margin:12px 0 16px;letter-spacing:-.035em}h2{margin:0 0 18px;font-size:21px}
.lead{max-width:740px;color:#a8b8ce;font-size:18px;line-height:1.7}.muted{color:#8193aa}.panel,.card{background:linear-gradient(145deg,#102238e8,#0b1728e8);border:1px solid #243b58;border-radius:18px;box-shadow:0 24px 70px #0004}
.panel{padding:26px}.topbar{display:flex;align-items:flex-start;justify-content:space-between;gap:24px}.back{padding:10px 14px;border:1px solid #2d4868;border-radius:10px;white-space:nowrap}
.badge{display:inline-flex;align-items:center;gap:8px;background:#123a31;color:#67e4c2;border:1px solid #24634f;padding:7px 11px;border-radius:999px;font-size:13px;font-weight:800}
.badge:before{content:"";width:7px;height:7px;border-radius:50%;background:#67e4c2;box-shadow:0 0 12px #67e4c2}
.form-grid{display:grid;grid-template-columns:180px 1fr;gap:18px}label{display:block;color:#9bacc2;font-size:13px;font-weight:700;margin-bottom:8px}
select,input{width:100%;background:#07111f;color:#fff;border:1px solid #365170;border-radius:11px;padding:14px;font-size:16px;outline:none}
select:focus,input:focus{border-color:#67e4c2;box-shadow:0 0 0 3px #67e4c222}.primary{margin-top:22px;background:#67e4c2;color:#05251d;border:0;border-radius:11px;padding:14px 22px;font-size:16px;font-weight:900;cursor:pointer}
.primary:hover{background:#8aecd1}.primary:disabled{opacity:.65;cursor:wait}.feature-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}.feature{color:#8fa2ba;background:#091525;border:1px solid #1e3550;border-radius:999px;padding:7px 11px;font-size:12px}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:26px 0}.card{padding:19px}.metric-label{color:#8fa2ba;font-size:13px}.metric-value{font-size:27px;font-weight:900;margin-top:8px;letter-spacing:-.02em}
.tabs{display:flex;gap:8px;padding:7px;background:#081525;border:1px solid #203852;border-radius:14px;margin:0 0 18px;overflow:auto}
.tab{border:0;background:transparent;color:#8fa2ba;border-radius:9px;padding:11px 16px;font-size:14px;font-weight:800;cursor:pointer;white-space:nowrap}
.tab[aria-selected="true"]{background:#17314d;color:#fff;box-shadow:inset 0 0 0 1px #315270}.tab-panel[hidden]{display:none}.tab-panel{animation:fade .2s ease}
@keyframes fade{from{opacity:.3;transform:translateY(3px)}to{opacity:1;transform:none}}
.report-head{display:flex;align-items:center;justify-content:space-between;gap:18px;padding-bottom:22px;border-bottom:1px solid #213751}.report-kicker{color:#67e4c2;font-size:11px;font-weight:900;letter-spacing:.14em;text-transform:uppercase}.report-meta{display:flex;gap:8px;flex-wrap:wrap}.meta-chip{padding:6px 9px;border-radius:999px;background:#0a1728;border:1px solid #263e5a;color:#91a5be;font-size:11px}
.executive{display:grid;grid-template-columns:1fr 210px;gap:28px;padding:28px 0}.executive h2{font-size:26px;line-height:1.45;letter-spacing:-.02em;margin:8px 0 10px}.executive p{color:#a9b9cc;line-height:1.7;margin:0}.confidence-box{align-self:stretch;display:flex;flex-direction:column;justify-content:center;background:linear-gradient(145deg,#0d2e28,#0a1c27);border:1px solid #285746;border-radius:16px;padding:20px}.confidence-number{font-size:38px;font-weight:950;color:#67e4c2;letter-spacing:-.04em}.confidence-track{height:7px;background:#162c36;border-radius:999px;margin-top:13px;overflow:hidden}.confidence-fill{height:100%;background:linear-gradient(90deg,#2eb894,#7bf0d1);border-radius:inherit}.confidence-note{color:#8da9a3;font-size:11px;margin-top:9px}
.report-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.insight-block{background:#091726;border:1px solid #203852;border-radius:15px;padding:20px}.insight-block.accent{background:#0c2523;border-color:#285346}.section-tag{display:inline-block;color:#8fa2ba;font-size:11px;font-weight:900;letter-spacing:.11em;text-transform:uppercase;margin-bottom:8px}.insight-block h3{margin:0 0 14px;font-size:18px}.insight-list{list-style:none;padding:0;margin:0;display:grid;gap:11px}.insight-list li{position:relative;padding-left:19px;color:#c9d5e4;line-height:1.6}.insight-list li:before{content:"";position:absolute;left:0;top:.7em;width:7px;height:7px;border-radius:50%;background:#67e4c2;box-shadow:0 0 9px #67e4c255}.insight-list.numbered{counter-reset:item}.insight-list.numbered li{counter-increment:item;padding-left:30px}.insight-list.numbered li:before{content:counter(item);top:.08em;width:21px;height:21px;display:grid;place-items:center;background:#193550;box-shadow:none;color:#9ec5ed;font-size:10px;font-weight:900}
.conclusion{margin:16px 0;padding:24px;border-radius:16px;background:linear-gradient(135deg,#14324c,#10283b);border:1px solid #315776}.conclusion h3{font-size:20px;margin:7px 0 10px}.conclusion p{font-size:16px;line-height:1.75;color:#d8e4f0;margin:0}.risk-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}.observation{margin-top:16px}.disclaimer{display:flex;gap:10px;align-items:flex-start;margin-top:20px;padding-top:18px;border-top:1px solid #213751;color:#7f92aa;font-size:12px;line-height:1.6}.disclaimer strong{color:#a5b8ce;white-space:nowrap}
.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px}th{color:#8fa2ba;font-weight:700}th,td{text-align:left;padding:13px 12px;border-bottom:1px solid #213751;vertical-align:top}tbody tr:hover{background:#10233a}
.type-pill{display:inline-block;padding:4px 8px;border-radius:999px;background:#172d47;color:#a9caef}.score{color:#67e4c2;font-weight:800}
.run-summary{display:grid;grid-template-columns:1fr auto;gap:20px;align-items:center;padding:20px;border:1px solid #28513f;background:#0c2923;border-radius:14px;margin-bottom:18px}.run-time{font-size:26px;font-weight:900;color:#67e4c2}
.steps{display:grid;gap:9px}.step{display:grid;grid-template-columns:32px 1fr auto;gap:12px;align-items:center;padding:13px 15px;border:1px solid #203852;background:#0a1728;border-radius:12px}.step-index{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#16372f;color:#67e4c2;font-weight:900}.step-name{font-weight:800}.step-meta{font-size:12px;color:#8193aa;margin-top:3px}.status{color:#67e4c2;font-size:12px;font-weight:900;text-transform:uppercase}
details{margin-top:18px}summary{cursor:pointer;color:#8fa2ba}pre.raw{white-space:pre-wrap;overflow:auto;background:#07111f;border-radius:12px;padding:16px;color:#9fb0c7;font-size:12px}
.loading{display:none;position:fixed;inset:0;z-index:10;background:#050b14dc;backdrop-filter:blur(8px);place-items:center;text-align:center}.loading.show{display:grid}.spinner{width:48px;height:48px;margin:0 auto 18px;border:4px solid #24415f;border-top-color:#67e4c2;border-radius:50%;animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}.loading-title{font-size:21px;font-weight:900}.loading-copy{color:#93a5bc;margin-top:8px}
@media(max-width:760px){.wrap{width:min(100% - 28px,1120px);padding-top:32px}.form-grid,.metrics{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}.topbar{display:block}.back{display:inline-block;margin-top:16px}.run-summary,.executive,.report-grid,.risk-grid{grid-template-columns:1fr}.report-head{align-items:flex-start;flex-direction:column}.step{grid-template-columns:32px 1fr}.status{grid-column:2}}
"""


def _home_page() -> str:
    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>HOYA BIT 市場研究 Agent</title><style>{BASE_CSS}</style></head><body>
    <main class="wrap"><div class="eyebrow">HOYA BIT · Evidence-first AI</div>
    <h1>加密貨幣市場研究<br>AI Agent</h1>
    <p class="lead">輸入幣種與研究問題，系統會整合市場、新聞、鏈上與社群資料，完成證據驗證、指標分析與 AI 推理。</p>
    <section class="panel" style="margin-top:34px"><form method="post" id="research-form">
    <div class="form-grid"><div><label for="coin">研究幣種</label><select id="coin" name="coin">
    <option>BTC</option><option selected>ETH</option><option>SOL</option><option>BNB</option><option>XRP</option>
    </select></div><div><label for="question">研究問題</label>
    <input id="question" name="question" required value="近期市場、新聞與鏈上訊號呈現什麼風險？"></div></div>
    <button class="primary" type="submit">開始研究分析</button></form>
    <div class="feature-row"><span class="feature">Evidence ID 可追溯</span><span class="feature">四類資料來源</span>
    <span class="feature">API 失敗 fallback</span><span class="feature">非投資建議</span></div></section></main>
    <div class="loading" id="loading" role="status"><div><div class="spinner"></div>
    <div class="loading-title">Agent 正在研究市場</div><div class="loading-copy">蒐集資料、驗證 Evidence 並進行 Gemini 推理，通常約 10–30 秒。</div></div></div>
    <script>document.getElementById("research-form").addEventListener("submit",function(){{
    document.getElementById("loading").classList.add("show");this.querySelector("button").disabled=true;}});</script></body></html>"""


def _result_page(result: dict, report: str, evidence: list[dict], execution: dict) -> str:
    def metric(value, suffix=""):
        return "N/A" if value is None else f"{html.escape(str(value))}{suffix}"

    rows = "".join(
        "<tr>"
        f"<td><strong>{html.escape(item['evidence_id'])}</strong></td>"
        f"<td><a href=\"{html.escape(item['source_url'], quote=True)}\" target=\"_blank\" rel=\"noopener\">{html.escape(item['source'])}</a></td>"
        f"<td><span class=\"type-pill\">{html.escape(item['data_type'])}</span></td>"
        f"<td>{html.escape(item['fetched_at'])}</td>"
        f"<td class=\"score\">{item['reliability_score']}</td></tr>"
        for item in evidence
    )
    step_labels = {
        "parse_input": "解析研究問題",
        "collect_evidence": "蒐集多來源 Evidence",
        "calculate_indicators": "計算市場指標",
        "validate_evidence": "驗證證據完整性",
        "llm_reasoning": "Gemini 結構化推理",
        "generate_report": "產生研究報告",
    }
    steps = "".join(
        f"""<div class="step"><div class="step-index">{index}</div><div>
        <div class="step-name">{step_labels.get(step['name'], html.escape(step['name']))}</div>
        <div class="step-meta">{html.escape(str(step.get('provider', '')))} {html.escape(str(step.get('model', '')))}</div>
        </div><div class="status">{html.escape(step['status'])}</div></div>"""
        for index, step in enumerate(execution["steps"], 1)
    )
    llm_step = next((step for step in execution["steps"] if step["name"] == "llm_reasoning"), {})
    indicators = result.get("indicators", {})
    reasoning = result["reasoning"]
    confidence = max(0, min(100, round(float(reasoning.get("confidence", 0)) * 100)))
    duration_seconds = round(execution.get("duration_ms", 0) / 1000, 1)

    def insight_list(items: list, numbered: bool = False) -> str:
        class_name = "insight-list numbered" if numbered else "insight-list"
        content = "".join(f"<li>{html.escape(str(item))}</li>" for item in items)
        return f'<ul class="{class_name}">{content}</ul>'

    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{html.escape(result['coin'])} 研究報告</title><style>{BASE_CSS}</style></head><body>
    <main class="wrap"><div class="topbar"><div><span class="badge">分析完成</span>
    <h1 style="font-size:clamp(32px,4vw,48px)">{html.escape(result['coin'])} 市場研究報告</h1>
    <div class="muted">{html.escape(result['question'])}</div></div><a class="back" href="/">＋ 新增研究</a></div>
    <div class="metrics"><div class="card"><div class="metric-label">期間報酬率</div><div class="metric-value">{metric(indicators.get('return_pct'), '%')}</div></div>
    <div class="card"><div class="metric-label">RSI</div><div class="metric-value">{metric(indicators.get('rsi'))}</div></div>
    <div class="card"><div class="metric-label">波動率</div><div class="metric-value">{metric(indicators.get('volatility_pct'), '%')}</div></div>
    <div class="card"><div class="metric-label">AI 信心分數</div><div class="metric-value">{metric(result['reasoning'].get('confidence'))}</div></div></div>
    <nav class="tabs" role="tablist" aria-label="研究結果分頁">
    <button class="tab" role="tab" aria-selected="true" aria-controls="overview">研究摘要</button>
    <button class="tab" role="tab" aria-selected="false" aria-controls="evidence">Evidence <span class="muted">({len(evidence)})</span></button>
    <button class="tab" role="tab" aria-selected="false" aria-controls="execution">執行流程</button></nav>
    <section class="panel tab-panel" id="overview" role="tabpanel">
    <div class="report-head"><div><div class="report-kicker">Professional Research Brief</div><h2 style="margin:7px 0 0">完整研究報告</h2></div>
    <div class="report-meta"><span class="meta-chip">{html.escape(result['coin'])}</span><span class="meta-chip">{len(evidence)} 筆 Evidence</span>
    <span class="meta-chip">{duration_seconds} 秒完成</span><span class="meta-chip">{html.escape(str(llm_step.get('model', 'AI reasoning')))}</span></div></div>
    <div class="executive"><div><div class="report-kicker">Executive Summary</div>
    <h2>{html.escape(reasoning['market_judgment'])}</h2>
    <p>本摘要綜合市場價格、技術指標、新聞、鏈上活動與社群訊號，主要結論均可回溯至 Evidence ID。</p></div>
    <div class="confidence-box"><div class="metric-label">分析信心度</div><div class="confidence-number">{confidence}%</div>
    <div class="confidence-track"><div class="confidence-fill" style="width:{confidence}%"></div></div>
    <div class="confidence-note">依資料一致性與來源可靠度綜合評估</div></div></div>
    <div class="report-grid"><article class="insight-block"><span class="section-tag">Verified facts</span><h3>關鍵事實</h3>
    {insight_list(reasoning.get('facts', []))}</article>
    <article class="insight-block"><span class="section-tag">Analytical interpretation</span><h3>分析推論</h3>
    {insight_list(reasoning.get('inferences', []), numbered=True)}</article></div>
    <article class="conclusion"><span class="section-tag">Research conclusion</span><h3>綜合結論</h3>
    <p>{html.escape(reasoning['conclusion'])}</p></article>
    <div class="risk-grid"><article class="insight-block"><span class="section-tag">Counter evidence</span><h3>反方證據與不確定性</h3>
    {insight_list(reasoning.get('counter_evidence', []))}</article>
    <article class="insight-block"><span class="section-tag">Risk disclosure</span><h3>風險與限制</h3>
    {insight_list(result.get('risk_factors', []))}</article></div>
    <article class="insight-block accent observation"><span class="section-tag">Monitoring plan</span><h3>後續觀察重點</h3>
    {insight_list(reasoning.get('observation_points', []), numbered=True)}</article>
    <div class="disclaimer"><strong>研究聲明</strong><span>本報告僅供研究與展示用途，不構成投資建議、買賣指令或任何形式的財務承諾。請搭配完整 Evidence 與自身風險承受度獨立判斷。</span></div>
    <details><summary>查看原始 report.md 內容</summary><pre class="raw">{html.escape(report)}</pre></details></section>
    <section class="panel tab-panel" id="evidence" role="tabpanel" hidden><h2>Evidence 資料清單</h2>
    <div class="table-wrap"><table><thead><tr><th>Evidence ID</th><th>資料來源</th><th>類型</th><th>取得時間</th><th>可靠度</th></tr></thead><tbody>{rows}</tbody></table></div></section>
    <section class="panel tab-panel" id="execution" role="tabpanel" hidden><div class="run-summary"><div>
    <span class="badge">Pipeline Success</span><h2 style="margin:12px 0 5px">所有 Agent 步驟均成功完成</h2>
    <div class="muted">{html.escape(str(llm_step.get('provider', 'LLM')))} · {html.escape(str(llm_step.get('model', '')))}</div></div>
    <div><div class="metric-label">總執行時間</div><div class="run-time">{duration_seconds} 秒</div></div></div>
    <div class="steps">{steps}</div><details><summary>查看原始 Execution Log</summary>
    <pre class="raw">{html.escape(json.dumps(execution, ensure_ascii=False, indent=2))}</pre></details></section></main>
    <script>const tabs=[...document.querySelectorAll('[role="tab"]')];const panels=[...document.querySelectorAll('[role="tabpanel"]')];
    tabs.forEach(tab=>tab.addEventListener("click",()=>{{tabs.forEach(t=>t.setAttribute("aria-selected","false"));
    panels.forEach(p=>p.hidden=true);tab.setAttribute("aria-selected","true");document.getElementById(tab.getAttribute("aria-controls")).hidden=false;}}));</script>
    </body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send(_home_page())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        values = parse_qs(self.rfile.read(length).decode("utf-8"))
        coin = values.get("coin", ["ETH"])[0].upper()
        question = values.get("question", ["Market analysis"])[0]
        try:
            result = run(
                coin,
                question,
                Path("outputs-day5"),
                live=True,
                use_llm=llm_is_configured(),
            )
        except AgentInputError as error:
            self._send(
                f"<html lang='zh-Hant'><meta charset='utf-8'><style>{BASE_CSS}</style>"
                f"<main class='wrap'><section class='panel'><h1>輸入資料有誤</h1>"
                f"<p>{html.escape(str(error))}</p><a href='/'>返回重新輸入</a></section></main></html>",
                status=400,
            )
            return
        report = Path("outputs-day5/report.md").read_text(encoding="utf-8")
        evidence = json.loads(Path("outputs-day5/evidence.json").read_text(encoding="utf-8"))
        execution = json.loads(Path("outputs-day5/execution_log.json").read_text(encoding="utf-8"))
        self._send(_result_page(result, report, evidence, execution))

    def _send(self, body: str, status: int = 200):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_):
        return


def serve(port: int = 8000):
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
