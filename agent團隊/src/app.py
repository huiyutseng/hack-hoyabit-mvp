"""Standard-library Web Demo for the HOYA BIT market research agent."""

from __future__ import annotations

import html
import json
import re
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
.badge.fail{background:#3a1c1c;color:#ff9d9d;border-color:#6b2a2a}.badge.fail:before{background:#ff9d9d;box-shadow:0 0 12px #ff9d9d55}
.form-grid{display:grid;grid-template-columns:180px 1fr;gap:18px}label{display:block;color:#9bacc2;font-size:13px;font-weight:700;margin-bottom:8px}
select,input{width:100%;background:#07111f;color:#fff;border:1px solid #365170;border-radius:11px;padding:14px;font-size:16px;outline:none}
select:focus,input:focus{border-color:#67e4c2;box-shadow:0 0 0 3px #67e4c222}.primary{margin-top:22px;background:#67e4c2;color:#05251d;border:0;border-radius:11px;padding:14px 22px;font-size:16px;font-weight:900;cursor:pointer}
.primary:hover{background:#8aecd1}.primary:disabled{opacity:.65;cursor:wait}.feature-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}.feature{color:#8fa2ba;background:#091525;border:1px solid #1e3550;border-radius:999px;padding:7px 11px;font-size:12px}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:26px 0}.card{padding:19px}.metric-label{color:#8fa2ba;font-size:13px}.metric-value{font-size:27px;font-weight:900;margin-top:8px;letter-spacing:-.02em}.metric-value.small{font-size:19px}.metric-sub{color:#8fa2ba;font-size:11px;margin-top:6px}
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
.cite{display:inline-block;margin-left:5px;padding:1px 6px;border:1px solid #24634f;border-radius:999px;background:#0e2420;color:#67e4c2;font-size:10px;font-weight:800;text-decoration:none;vertical-align:text-bottom;white-space:nowrap}.cite:hover{background:#123a31}
.run-summary{display:grid;grid-template-columns:1fr auto;gap:20px;align-items:center;padding:20px;border:1px solid #28513f;background:#0c2923;border-radius:14px;margin-bottom:18px}.run-time{font-size:26px;font-weight:900;color:#67e4c2}
.steps{display:grid;gap:9px}.step{display:grid;grid-template-columns:32px 1fr auto;gap:12px;align-items:center;padding:13px 15px;border:1px solid #203852;background:#0a1728;border-radius:12px}.step-index{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#16372f;color:#67e4c2;font-weight:900}.step-name{font-weight:800}.step-meta{font-size:12px;color:#8193aa;margin-top:3px}.status{color:#67e4c2;font-size:12px;font-weight:900;text-transform:uppercase}
details{margin-top:18px}summary{cursor:pointer;color:#8fa2ba}pre.raw{white-space:pre-wrap;overflow:auto;background:#07111f;border-radius:12px;padding:16px;color:#9fb0c7;font-size:12px}
.loading{display:none;position:fixed;inset:0;z-index:10;background:#050b14dc;backdrop-filter:blur(8px);place-items:center;text-align:center}.loading.show{display:grid}.spinner{width:48px;height:48px;margin:0 auto 18px;border:4px solid #24415f;border-top-color:#67e4c2;border-radius:50%;animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}.loading-title{font-size:21px;font-weight:900}.loading-copy{color:#93a5bc;margin-top:8px}
@media(max-width:760px){.wrap{width:min(100% - 28px,1120px);padding-top:32px}.form-grid,.metrics{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}.topbar{display:block}.back{display:inline-block;margin-top:16px}.run-summary,.executive,.report-grid,.risk-grid{grid-template-columns:1fr}.report-head{align-items:flex-start;flex-direction:column}.step{grid-template-columns:32px 1fr}.status{grid-column:2}}
.chart-wrap{margin-top:4px}.chart-caption{display:flex;justify-content:space-between;color:#8fa2ba;font-size:11px;margin-top:6px}
"""


def _sparkline_svg(values: list[float], point_labels: list[str], baseline: float | None = None, unit: str = "", width: int = 560, height: int = 120, color: str = "#67e4c2") -> str:
    """Minimal single-series line chart: thin 2px line, rounded last-point marker, native
    <title> tooltips per point, and an optional dashed reference baseline (e.g. 50% neutral)."""
    if not values:
        return '<div class="muted">尚無足夠資料繪製圖表</div>'
    pad = 10
    lo, hi = min(values), max(values)
    if baseline is not None:
        lo, hi = min(lo, baseline), max(hi, baseline)
    span = (hi - lo) or 1

    def x(i: int) -> float:
        return pad + i * (width - 2 * pad) / max(1, len(values) - 1)

    def y(value: float) -> float:
        return height - pad - (value - lo) / span * (height - 2 * pad)

    baseline_html = ""
    if baseline is not None:
        baseline_y = y(baseline)
        baseline_html = (
            f'<line x1="{pad}" y1="{baseline_y:.1f}" x2="{width - pad}" y2="{baseline_y:.1f}" '
            f'stroke="#3a5570" stroke-width="1" stroke-dasharray="4 4"/>'
        )
    points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
    dots = "".join(
        f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="3" fill="{color}" opacity="0.9">'
        f"<title>{html.escape(point_labels[i])}: {v}{unit}</title></circle>"
        for i, v in enumerate(values)
    )
    last_x, last_y = x(len(values) - 1), y(values[-1])
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" preserveAspectRatio="none" '
        f'role="img" aria-label="history chart">'
        f'{baseline_html}'
        f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
        f'{dots}'
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="4.5" fill="{color}"/>'
        f"</svg>"
    )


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

    evidence_by_id = {item["evidence_id"]: item for item in evidence}
    citation_pattern = re.compile(
        r"\[?(" + "|".join(re.escape(eid) for eid in sorted(evidence_by_id, key=len, reverse=True)) + r")\]?"
    ) if evidence_by_id else None

    def linkify(text: str) -> str:
        escaped = html.escape(str(text))
        if citation_pattern is None:
            return escaped
        return citation_pattern.sub(
            lambda m: (
                f'<a class="cite" href="{html.escape(evidence_by_id[m.group(1)]["source_url"], quote=True)}" '
                f'target="_blank" rel="noopener" title="{html.escape(evidence_by_id[m.group(1)]["source"])}">{m.group(1)}</a>'
            ),
            escaped,
        )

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
    derivatives_item = next((item for item in evidence if item["data_type"] == "derivatives"), None)
    funding_bias_labels = {"long_crowded": "多方付費(偏多擁擠)", "short_crowded": "空方付費(偏空擁擠)", "balanced": "多空平衡", "unknown": "資料不可用"}
    funding_rate = derivatives_item["content"].get("funding_rate_pct") if derivatives_item else None
    funding_bias = funding_bias_labels.get(derivatives_item["content"].get("bias") if derivatives_item else None, "N/A")
    whale_item = next((item for item in evidence if item["data_type"] == "whale"), None)
    whale_wallets = (whale_item["content"].get("wallets") if whale_item else None) or []
    whale_rows = "".join(
        f'<li><a href="{html.escape(wallet["explorer_url"], quote=True)}" target="_blank" rel="noopener">{html.escape(wallet["label"])}</a>：'
        f'{wallet["balance"]:,} {html.escape(result["coin"])}</li>'
        for wallet in whale_wallets
    ) or "<li>此幣種尚未支援巨鯨錢包追蹤，或本次資料暫時無法取得。</li>"
    vegas_item = next((item for item in evidence if item["data_type"] == "vegas_channel"), None)
    vegas_trend_labels = {"bullish_aligned": "多頭排列", "bearish_aligned": "空頭排列", "mixed": "訊號不一"}
    vegas_signal_labels = {"bull_entry": "多頭進場", "bear_entry": "空頭進場", "take_profit_bull": "多頭停利", "take_profit_bear": "空頭停利"}

    def vegas_timeframe_html(label: str, state: dict | None) -> str:
        if not state:
            return f"<li><strong>{html.escape(label)}</strong>：資料暫時無法取得</li>"
        signal_text = vegas_signal_labels.get(state.get("last_signal"))
        signal_part = f"，最近訊號：{signal_text}（{state.get('bars_since_signal')} 根K棒前）" if signal_text else "，近期無明確進出場訊號"
        return (
            f"<li><strong>{html.escape(label)}</strong>：{vegas_trend_labels.get(state.get('trend'), '不明')}"
            f"，RSI(6) {metric(state.get('rsi'))}"
            f"，{'在通道內' if state.get('in_tunnel') else '在通道外'}{signal_part}</li>"
        )

    vegas_alignment = vegas_item["content"].get("alignment") if vegas_item else None
    vegas_html = (
        vegas_timeframe_html("4H 趨勢", vegas_item["content"].get("4h") if vegas_item else None)
        + vegas_timeframe_html("1H 執行", vegas_item["content"].get("1h") if vegas_item else None)
    )

    news_item = next((item for item in evidence if item["data_type"] == "news"), None)
    news_articles = (news_item["content"].get("items") if news_item else None) or []
    news_rows = "".join(
        f'<li><a href="{html.escape(article["url"], quote=True)}" target="_blank" rel="noopener">{html.escape(article["title"])}</a>'
        f'<span class="muted"> — {html.escape(article.get("published", ""))}</span></li>'
        for article in news_articles if article.get("url")
    ) or "<li>暫無新聞資料。</li>"

    social_item = next((item for item in evidence if item["data_type"] == "social"), None)
    social_posts = (social_item["content"].get("posts") if social_item else None) or []

    def social_row(post: dict) -> str:
        text = (post.get("title") or post.get("text") or "")[:100]
        url = post.get("url", "")
        link = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{html.escape(text)}</a>' if url else html.escape(text)
        tags = "".join(f'<span class="cite" style="background:#123a31;color:#67e4c2;border-color:#24634f">{html.escape(word)}</span>' for word in post.get("matched_positive") or [])
        tags += "".join(f'<span class="cite" style="background:#3a1c1c;color:#ff9d9d;border-color:#6b2a2a">{html.escape(word)}</span>' for word in post.get("matched_negative") or [])
        return f"<li>{link}{tags}</li>"

    social_rows = "".join(social_row(post) for post in social_posts) or "<li>暫無社群資料。</li>"

    lsratio_item = next((item for item in evidence if item["data_type"] == "long_short_ratio"), None)
    lsratio_content = lsratio_item["content"] if lsratio_item else {}
    lsratio_history = lsratio_content.get("history") or []
    lsratio_current = lsratio_content.get("current")
    lsratio_bias_labels = {"long_dominant": "多方持倉佔優", "short_dominant": "空方持倉佔優", "balanced": "多空接近平衡", "unknown": "資料不可用"}
    lsratio_chart = _sparkline_svg(
        [point["long_pct"] for point in lsratio_history],
        [point["time"] for point in lsratio_history],
        baseline=50.0, unit="%",
    )

    price_series = ((next((item for item in evidence if item["data_type"] == "market"), None) or {}).get("content") or {})
    price_values = price_series.get("prices") or []
    price_dates = price_series.get("dates") or [f"第 {i + 1} 天" for i in range(len(price_values))]
    price_chart = _sparkline_svg(price_values, price_dates, unit=f" {result['coin']}")
    price_caption = f"{html.escape(price_dates[0])} → {html.escape(price_dates[-1])}" if len(price_values) > 1 else ""
    lsratio_caption = (
        f"{html.escape(lsratio_history[0]['time'][:16])} → {html.escape(lsratio_history[-1]['time'][:16])}（大戶持倉量多方佔比 %）"
        if len(lsratio_history) > 1 else ""
    )

    reasoning = result["reasoning"]
    confidence = max(0, min(100, round(float(reasoning.get("confidence", 0)) * 100)))
    duration_seconds = round(execution.get("duration_ms", 0) / 1000, 1)

    def insight_list(items: list, numbered: bool = False) -> str:
        class_name = "insight-list numbered" if numbered else "insight-list"
        content = "".join(f"<li>{linkify(item)}</li>" for item in items)
        return f'<ul class="{class_name}">{content}</ul>'

    vegas_1h_state = vegas_item["content"].get("1h") if vegas_item else None
    volume_spike_text = "是（2倍以上）" if vegas_1h_state and vegas_1h_state.get("volume_spike") else "否" if vegas_1h_state else "N/A"

    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{html.escape(result['coin'])} 研究報告</title><style>{BASE_CSS}</style></head><body>
    <main class="wrap"><div class="topbar"><div><span class="badge">分析完成</span>
    <h1 style="font-size:clamp(32px,4vw,48px)">{html.escape(result['coin'])} 市場研究報告</h1>
    <div class="muted">{html.escape(result['question'])}</div></div><a class="back" href="/">＋ 新增研究</a></div>
    <div class="metrics"><div class="card"><div class="metric-label">AI 信心分數</div><div class="metric-value">{metric(result['reasoning'].get('confidence'))}</div></div>
    <div class="card"><div class="metric-label">1H RSI(6)</div><div class="metric-value">{metric(vegas_1h_state.get('rsi') if vegas_1h_state else None)}</div><div class="metric-sub">Vegas 通道執行週期</div></div>
    <div class="card"><div class="metric-label">1H 成交量爆量</div><div class="metric-value small">{volume_spike_text}</div><div class="metric-sub">是否超過均量兩倍</div></div>
    <div class="card"><div class="metric-label">資金費率</div><div class="metric-value">{metric(funding_rate, '%')}</div><div class="metric-sub">{html.escape(funding_bias)}</div></div></div>
    <nav class="tabs" role="tablist" aria-label="研究結果分頁">
    <button class="tab" role="tab" aria-selected="true" aria-controls="overview">研究摘要</button>
    <button class="tab" role="tab" aria-selected="false" aria-controls="evidence">Evidence <span class="muted">({len(evidence)})</span></button>
    <button class="tab" role="tab" aria-selected="false" aria-controls="execution">執行流程</button></nav>
    <section class="panel tab-panel" id="overview" role="tabpanel">
    <div class="report-head"><div><div class="report-kicker">Professional Research Brief</div><h2 style="margin:7px 0 0">完整研究報告</h2></div>
    <div class="report-meta"><span class="meta-chip">{html.escape(result['coin'])}</span><span class="meta-chip">{len(evidence)} 筆 Evidence</span>
    <span class="meta-chip">{duration_seconds} 秒完成</span><span class="meta-chip">{html.escape(str(llm_step.get('model', 'AI reasoning')))}</span></div></div>
    <div class="executive"><div><div class="report-kicker">Executive Summary</div>
    <h2>{linkify(reasoning['market_judgment'])}</h2>
    <p>本摘要綜合市場價格、技術指標、新聞、鏈上活動與社群訊號，主要結論均可回溯至 Evidence ID。</p></div>
    <div class="confidence-box"><div class="metric-label">分析信心度</div><div class="confidence-number">{confidence}%</div>
    <div class="confidence-track"><div class="confidence-fill" style="width:{confidence}%"></div></div>
    <div class="confidence-note">依資料一致性與來源可靠度綜合評估</div></div></div>
    <article class="insight-block" style="margin-bottom:16px"><span class="section-tag">Price trend</span><h3>{html.escape(result['coin'])} 價格走勢</h3>
    <div class="chart-wrap">{price_chart}</div>
    <div class="chart-caption"><span>{price_caption}</span><span>資料來源：market evidence 收盤價</span></div></article>
    <div class="report-grid"><article class="insight-block"><span class="section-tag">Verified facts</span><h3>關鍵事實</h3>
    {insight_list(reasoning.get('facts', []))}</article>
    <article class="insight-block"><span class="section-tag">Analytical interpretation</span><h3>分析推論</h3>
    {insight_list(reasoning.get('inferences', []), numbered=True)}</article></div>
    <div class="report-grid"><article class="insight-block"><span class="section-tag">News basis</span><h3>消息面依據：新聞標題</h3>
    <ul class="insight-list">{news_rows}</ul></article>
    <article class="insight-block"><span class="section-tag">Social basis</span><h3>消息面依據：社群討論關鍵字</h3>
    <ul class="insight-list">{social_rows}</ul>
    <div class="metric-sub" style="margin-top:10px">綠色徽章＝正向關鍵字，紅色徽章＝負向關鍵字，兩者相減決定情緒判斷</div></article></div>
    <article class="conclusion"><span class="section-tag">Research conclusion</span><h3>綜合結論</h3>
    <p>{linkify(reasoning['conclusion'])}</p></article>
    <div class="risk-grid"><article class="insight-block"><span class="section-tag">Counter evidence</span><h3>反方證據與不確定性</h3>
    {insight_list(reasoning.get('counter_evidence', []))}</article>
    <article class="insight-block"><span class="section-tag">Risk disclosure</span><h3>風險與限制</h3>
    {insight_list(result.get('risk_factors', []))}</article></div>
    <article class="insight-block accent observation"><span class="section-tag">Monitoring plan</span><h3>後續觀察重點</h3>
    {insight_list(reasoning.get('observation_points', []), numbered=True)}</article>
    <article class="insight-block accent"><span class="section-tag">Known whale wallets</span><h3>已知大戶錢包餘額</h3>
    <ul class="insight-list">{whale_rows}</ul>
    <div class="metric-sub" style="margin-top:10px">僅追蹤已知大型交易所/機構地址的即時餘額，非全網即時巨鯨偵測；目前僅支援 BTC/ETH/BNB</div></article>
    <article class="insight-block accent"><span class="section-tag">Long/short position ratio</span><h3>大戶多空持倉比</h3>
    <div class="metrics" style="grid-template-columns:repeat(3,1fr);margin:0 0 14px">
    <div class="card"><div class="metric-label">多方佔比</div><div class="metric-value">{metric(lsratio_current.get('long_pct') if lsratio_current else None, '%')}</div></div>
    <div class="card"><div class="metric-label">空方佔比</div><div class="metric-value">{metric(lsratio_current.get('short_pct') if lsratio_current else None, '%')}</div></div>
    <div class="card"><div class="metric-label">判斷可行性</div><div class="metric-value">{metric(lsratio_content.get('consistency_pct'), '%')}</div><div class="metric-sub">近期同方向比例</div></div></div>
    <div class="muted" style="margin-bottom:8px">{html.escape(lsratio_bias_labels.get(lsratio_content.get('bias'), 'N/A'))}</div>
    <div class="chart-wrap">{lsratio_chart}</div>
    <div class="chart-caption"><span>{lsratio_caption}</span><span>資料來源：Binance 大戶持倉量多空比（非帳戶數）</span></div></article>
    <article class="insight-block accent"><span class="section-tag">Vegas Channel + RSI strategy</span><h3>Vegas 通道進出場訊號（4H 趨勢 / 1H 執行）</h3>
    <div style="margin-bottom:12px"><span class="badge{'' if vegas_alignment and vegas_alignment.get('passed') else ' fail'}">{'通過' if vegas_alignment and vegas_alignment.get('passed') else '不通過'}</span>
    <span class="muted" style="margin-left:10px">{html.escape(vegas_alignment.get('note')) if vegas_alignment else '資料暫時無法取得'}</span></div>
    <ul class="insight-list">{vegas_html}</ul>
    <div class="metric-sub" style="margin-top:10px">大小時區方向須一致才「通過」；EMA144~987 通道 + RSI(6) + 成交量脈衝確認，需 1000 根K棒歷史，與其他 14 天指標的資料窗口不同</div></article>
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
