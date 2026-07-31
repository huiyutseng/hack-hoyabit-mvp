"""Standard-library Web Demo for the HOYA BIT market research agent."""

from __future__ import annotations

import html
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from .errors import AgentInputError
from .llm import llm_is_configured, llm_runtime_info
from .orchestrator import run, run_comparison


def load_dotenv(path: Path | None = None) -> list[str]:
    """Load `KEY=value` pairs from `.env` into os.environ without overriding existing
    shell variables. Returns the names that were applied. Missing file is not an error."""
    env_path = path or Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return []
    applied = []
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip().strip("\"'")
        if not key or not value or key in os.environ:
            continue
        os.environ[key] = value
        applied.append(key)
    return applied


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
.chart-wrap{margin-top:4px}.chart-caption{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;color:#8fa2ba;font-size:11px;margin-top:6px}
.ichart{position:relative;width:100%;margin-top:4px;cursor:crosshair}.ichart svg{display:block;width:100%;height:100%}
.ichart-line,.ichart-dot,.ichart-tip{position:absolute;opacity:0;pointer-events:none;transition:opacity .12s ease}
.ichart-line{top:0;bottom:0;width:1px;margin-left:-.5px;background:#3a5570}
.ichart-dot{width:9px;height:9px;margin:-4.5px 0 0 -4.5px;border-radius:50%;background:#67e4c2;box-shadow:0 0 10px #67e4c2aa}
.ichart-tip{left:0;top:0;z-index:3;background:#07111fee;border:1px solid #2d4868;border-radius:10px;padding:7px 10px;font-size:12px;line-height:1.45;color:#eaf1ff;white-space:nowrap;box-shadow:0 12px 28px #0006}
.ichart-tip .t-label{display:block;color:#8fa2ba;font-size:10.5px;margin-bottom:2px}.ichart-tip b{color:#67e4c2;font-weight:900;letter-spacing:-.01em}
.ichart.on .ichart-line,.ichart.on .ichart-dot,.ichart.on .ichart-tip{opacity:1}
.sec{margin-bottom:16px}.sec-head{display:flex;align-items:center;gap:13px;margin-bottom:15px}
.sec-num{flex:none;display:grid;place-items:center;width:30px;height:30px;border-radius:10px;background:#193550;border:1px solid #315270;color:#9ec5ed;font-size:14px;font-weight:900}
.sec-title{margin:0;font-size:19px;letter-spacing:-.01em}.sec-sub{color:#8193aa;font-size:11px;font-weight:800;letter-spacing:.11em;text-transform:uppercase;margin-top:3px}
.conf-badge{margin-left:auto;display:inline-flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:900;background:#123a31;color:#67e4c2;border:1px solid #24634f;white-space:nowrap}
.conf-badge.mid{background:#193550;color:#9ec5ed;border-color:#315270}.conf-badge.low{background:#3a1c1c;color:#ff9d9d;border-color:#6b2a2a}
sup.fn{line-height:0;margin-left:2px}sup.fn a{display:inline-block;min-width:15px;padding:1px 4px;border-radius:6px;background:#193550;border:1px solid #2b4c6d;color:#9ec5ed;font-size:10px;font-weight:900;text-align:center;text-decoration:none}sup.fn a:hover{background:#17314d;color:#fff}
.src-list{list-style:none;padding:0;margin:0;display:grid;gap:10px}.src-item{display:grid;grid-template-columns:30px 1fr;gap:13px;align-items:start;padding:13px 15px;border:1px solid #203852;background:#091726;border-radius:12px;scroll-margin-top:20px}
.src-item:target{border-color:#67e4c2;box-shadow:0 0 0 3px #67e4c222}.src-num{display:grid;place-items:center;height:24px;border-radius:8px;background:#193550;color:#9ec5ed;font-size:12px;font-weight:900}
.src-name{font-size:15px;font-weight:800}.src-meta{color:#8193aa;font-size:11px;margin-top:5px;word-break:break-all}
"""


# Vanilla-JS hover layer shared by every interactive chart. Kept outside the page f-strings so the
# braces need no escaping; __ID__ is swapped per chart so several charts never touch each other's DOM.
_CHART_SCRIPT = """<script>(function(){
var root=document.getElementById("__ID__");if(!root)return;
var series;try{series=JSON.parse(root.getAttribute("data-series"))}catch(e){return}
if(!series||!series.length)return;
var line=root.querySelector(".ichart-line"),dot=root.querySelector(".ichart-dot"),tip=root.querySelector(".ichart-tip");
var label=document.createElement("span");label.className="t-label";
var value=document.createElement("b");tip.appendChild(label);tip.appendChild(value);
function xAt(i,width){return series.length<2?width/2:i*width/(series.length-1)}
root.addEventListener("mousemove",function(event){
var rect=root.getBoundingClientRect();if(!rect.width)return;
var index=series.length<2?0:Math.round((event.clientX-rect.left)/rect.width*(series.length-1));
index=Math.max(0,Math.min(series.length-1,index));
var point=series[index],px=xAt(index,rect.width);
root.classList.add("on");
line.style.left=px+"px";dot.style.left=px+"px";dot.style.top=point.y+"px";
label.textContent=point.l;value.textContent=point.v;
var tw=tip.offsetWidth,th=tip.offsetHeight,left=px+14;
if(left+tw>rect.width-4)left=px-tw-14;
if(left<4)left=4;
var top=point.y-th-14;
if(top<4)top=point.y+14;
if(top+th>rect.height-4)top=Math.max(4,rect.height-th-4);
tip.style.left=left+"px";tip.style.top=top+"px";});
root.addEventListener("mouseleave",function(){root.classList.remove("on")});
})();</script>"""


def _format_chart_value(value: float, decimals: int) -> str:
    return f"{float(value):,.{decimals}f}"


def _interactive_chart(chart_id: str, values: list[float], point_labels: list[str], baseline: float | None = None,
                       unit: str = "", height: int = 180, color: str = "#67e4c2") -> str:
    """Single-series line chart with a mouse-tracked crosshair, marker dot and tooltip.

    The SVG is stretched horizontally (preserveAspectRatio="none") so point i always sits at
    fraction i/(n-1) of the container width — that lets the JS overlay map a mouse X back to a
    data index without measuring the SVG. Y positions are precomputed here in container pixels,
    so the browser side does no scaling maths at all. `baseline` draws a dashed reference line."""
    if not values:
        return '<div class="muted">尚無足夠資料繪製圖表</div>'
    pad = 14
    lo, hi = min(values), max(values)
    if baseline is not None:
        lo, hi = min(lo, baseline), max(hi, baseline)
    span = (hi - lo) or 1
    count = len(values)

    def x(i: int) -> float:
        return 500.0 if count < 2 else i * 1000.0 / (count - 1)

    def y(value: float) -> float:
        return pad + (1 - (float(value) - lo) / span) * (height - 2 * pad)

    labels = list(point_labels) + [""] * max(0, count - len(point_labels))
    # One decimal rule per series, so a whole number never renders as "300" beside "301.80".
    decimals = 0 if all(float(value).is_integer() for value in values) else 2
    series = [
        {"l": str(labels[i]), "v": f"{_format_chart_value(value, decimals)}{unit}", "y": round(y(value), 1)}
        for i, value in enumerate(values)
    ]
    points = " ".join(f"{x(i):.2f},{y(value):.1f}" for i, value in enumerate(values))
    baseline_html = ""
    if baseline is not None:
        baseline_y = y(baseline)
        baseline_html = (
            f'<line x1="0" y1="{baseline_y:.1f}" x2="1000" y2="{baseline_y:.1f}" stroke="#3a5570" '
            f'stroke-width="1" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/>'
        )
    area = f'<polygon points="0,{height} {points} 1000,{height}" fill="{color}" opacity="0.07"/>' if count > 1 else ""
    data = html.escape(json.dumps(series, ensure_ascii=False), quote=True)
    return (
        f'<div class="ichart" id="{chart_id}" style="height:{height}px" data-series="{data}">'
        f'<svg viewBox="0 0 1000 {height}" preserveAspectRatio="none" role="img" aria-label="interactive line chart">'
        f'{baseline_html}{area}'
        f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke" '
        f'stroke-linecap="round" stroke-linejoin="round"/></svg>'
        f'<div class="ichart-line"></div><div class="ichart-dot" style="background:{color}"></div>'
        f'<div class="ichart-tip"></div></div>'
        + _CHART_SCRIPT.replace("__ID__", chart_id)
    )


def _confidence_level(confidence: float) -> tuple[str, str]:
    """Map a 0~1 confidence into a (Chinese label, CSS modifier) pair."""
    if confidence >= 0.7:
        return "高", ""
    return ("中等", " mid") if confidence >= 0.45 else ("低", " low")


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
    <div class="form-grid" style="margin-top:18px"><div><label for="compare_with">比較幣種（選填）</label>
    <select id="compare_with" name="compare_with">
    <option value="">不進行比較</option>
    <option>BTC</option><option>ETH</option><option>SOL</option><option>BNB</option><option>XRP</option>
    </select></div><div><label>比較模式說明</label>
    <div class="muted" style="font-size:13px;line-height:1.6">選擇第二個幣種後，系統會分別完成兩份完整分析，
    再產出「流動性 / 風險敞口 / 市場關注度」三個維度的並列比較。兩者共用同一組時間預算。</div></div></div>
    <button class="primary" type="submit">開始研究分析</button></form>
    <div class="feature-row"><span class="feature">Evidence ID 可追溯</span><span class="feature">九類資料來源</span>
    <span class="feature">總經與官方公告</span><span class="feature">雙幣比較</span>
    <span class="feature">API 失敗 fallback</span><span class="feature">逾時 watchdog</span>
    <span class="feature">非投資建議</span></div></section></main>
    <div class="loading" id="loading" role="status"><div><div class="spinner"></div>
    <div class="loading-title">Agent 正在研究市場</div><div class="loading-copy">蒐集資料、驗證 Evidence 並進行 Gemini 推理，通常約 10–30 秒。</div></div></div>
    <script>document.getElementById("research-form").addEventListener("submit",function(){{
    document.getElementById("loading").classList.add("show");this.querySelector("button").disabled=true;}});</script></body></html>"""


def _result_page(result: dict, report: str, evidence: list[dict], execution: dict) -> str:
    def metric(value, suffix=""):
        return "N/A" if value is None else f"{html.escape(str(value))}{suffix}"

    evidence_by_id = {item["evidence_id"]: item for item in evidence}
    # Footnote numbering is the position in the evidence list, so one evidence_id keeps the same
    # number everywhere on the page and always points at that entry of the source list.
    footnote_number = {item["evidence_id"]: index for index, item in enumerate(evidence, 1)}
    citation_pattern = re.compile(
        r"\[?(" + "|".join(re.escape(eid) for eid in sorted(evidence_by_id, key=len, reverse=True)) + r")\]?"
    ) if evidence_by_id else None

    def linkify(text: str) -> str:
        """Turn inline evidence ids into superscript footnotes pointing at the source list."""
        escaped = html.escape(str(text))
        if citation_pattern is None:
            return escaped
        return citation_pattern.sub(
            lambda m: (
                f'<sup class="fn"><a href="#src-{footnote_number[m.group(1)]}" '
                f'title="{html.escape(m.group(1))}：{html.escape(evidence_by_id[m.group(1)]["source"])}">'
                f'{footnote_number[m.group(1)]}</a></sup>'
            ),
            escaped,
        )

    source_items = "".join(
        f'<li class="src-item" id="src-{index}"><span class="src-num">{index}</span><div>'
        f'<a class="src-name" href="{html.escape(item["source_url"], quote=True)}" target="_blank" rel="noopener">'
        f'{html.escape(item["source"])} ↗</a>'
        f'<div class="src-meta">{html.escape(item["evidence_id"])} · {html.escape(item["data_type"])}'
        f' · 取得於 {html.escape(item["fetched_at"])} · 可靠度 {item["reliability_score"]}</div>'
        f'<div class="src-meta">{html.escape(item["source_url"])}</div></div></li>'
        for index, item in enumerate(evidence, 1)
    ) or '<li class="src-item"><span class="src-num">–</span><div>本次沒有可引用的來源。</div></li>'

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
    time_budget = execution.get("time_budget") or {}
    pipeline_clean = not any(
        "fallback" in entry or "skipped" in entry for entry in (execution.get("collection") or [])
    ) and str(llm_step.get("status", "")).startswith(("success", "offline_fallback"))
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
    lsratio_chart = _interactive_chart(
        "chart-lsratio",
        [point["long_pct"] for point in lsratio_history],
        # Binance timestamps are full ISO strings; minutes precision keeps the tooltip readable.
        [str(point["time"])[:16].replace("T", " ") for point in lsratio_history],
        baseline=50.0, unit="%",
    )

    macro_content = ((next((item for item in evidence if item["data_type"] == "macro"), None) or {}).get("content") or {})
    fng_history = macro_content.get("fear_greed_history") or []
    fng_chart = _interactive_chart(
        "chart-fng",
        [point["value"] for point in fng_history],
        [point["time"] for point in fng_history],
        baseline=50.0, height=160,
    )
    fng_direction_labels = {
        "risk_appetite_improving": "風險偏好回升", "risk_appetite_deteriorating": "風險偏好轉弱",
        "risk_appetite_stable": "風險偏好持平", "unknown": "資料不可用",
    }
    fed_releases = macro_content.get("fed_releases") or []
    fed_rows = "".join(
        f'<li><a href="{html.escape(entry["url"], quote=True)}" target="_blank" rel="noopener">{html.escape(entry["title"])}</a>'
        f'<span class="muted"> — {html.escape(entry.get("published", ""))}</span></li>'
        for entry in fed_releases if entry.get("url")
    ) or "<li>聯準會政策發布本次不可用。</li>"

    announcement_item = next((item for item in evidence if item["data_type"] == "announcement"), None)
    announcement_content = (announcement_item or {}).get("content") or {}
    announcement_rows = "".join(
        f'<li><a href="{html.escape(entry["url"], quote=True)}" target="_blank" rel="noopener">{html.escape(entry["title"])}</a>'
        f'<span class="muted"> — {html.escape(entry.get("published", ""))}</span></li>'
        for entry in (announcement_content.get("items") or []) if entry.get("url")
    ) or "<li>官方公告來源本次不可用。</li>"

    price_series = ((next((item for item in evidence if item["data_type"] == "market"), None) or {}).get("content") or {})
    price_values = price_series.get("prices") or []
    price_dates = price_series.get("dates") or [f"第 {i + 1} 天" for i in range(len(price_values))]
    price_chart = _interactive_chart("chart-price", price_values, price_dates, unit=" USD", height=220)
    price_caption = f"{html.escape(str(price_dates[0]))} → {html.escape(str(price_dates[-1]))}（共 {len(price_values)} 個資料點）" if len(price_values) > 1 else "資料點不足"
    lsratio_caption = (
        f"{html.escape(lsratio_history[0]['time'][:16])} → {html.escape(lsratio_history[-1]['time'][:16])}（共 {len(lsratio_history)} 個資料點）"
        if len(lsratio_history) > 1 else "資料點不足"
    )
    fng_caption = (
        f"{html.escape(str(fng_history[0]['time'])[:16])} → {html.escape(str(fng_history[-1]['time'])[:16])}（共 {len(fng_history)} 個資料點）"
        if len(fng_history) > 1 else "資料點不足"
    )

    reasoning = result["reasoning"]
    confidence_raw = float(reasoning.get("confidence", 0) or 0)
    confidence = max(0, min(100, round(confidence_raw * 100)))
    confidence_label, confidence_class = _confidence_level(confidence_raw)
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
    <button class="tab" role="tab" aria-selected="false" aria-controls="charts">互動圖表</button>
    <button class="tab" role="tab" aria-selected="false" aria-controls="evidence">Evidence <span class="muted">({len(evidence)})</span></button>
    <button class="tab" role="tab" aria-selected="false" aria-controls="execution">執行流程</button></nav>
    <section class="panel tab-panel" id="overview" role="tabpanel">
    <div class="report-head"><div><div class="report-kicker">Professional Research Brief</div><h2 style="margin:7px 0 0">完整研究報告</h2></div>
    <div class="report-meta"><span class="meta-chip">{html.escape(result['coin'])}</span><span class="meta-chip">{len(evidence)} 筆 Evidence</span>
    <span class="meta-chip">{duration_seconds} 秒完成</span><span class="meta-chip">{html.escape(str(llm_step.get('model', 'AI reasoning')))}</span></div></div>
    <article class="insight-block sec" style="margin-top:22px">
    <div class="sec-head"><div class="sec-num">1</div><div><h3 class="sec-title">結論</h3><div class="sec-sub">Conclusion</div></div>
    <span class="conf-badge{confidence_class}">信心 {confidence_label}／{confidence}%</span></div>
    <h2 style="font-size:22px;line-height:1.5;letter-spacing:-.02em;margin:0 0 14px">{linkify(reasoning['market_judgment'])}</h2>
    <div class="conclusion" style="margin:0"><p>{linkify(reasoning['conclusion'])}</p></div>
    <div class="confidence-track" style="margin-top:16px"><div class="confidence-fill" style="width:{confidence}%"></div></div>
    <div class="confidence-note">分析信心度 {confidence}%（{confidence_label}）／依資料一致性與來源可靠度綜合評估</div></article>
    <article class="insight-block sec"><div class="sec-head"><div class="sec-num">2</div>
    <div><h3 class="sec-title">已確認事實</h3><div class="sec-sub">Verified facts</div></div></div>
    {insight_list(reasoning.get('facts', []))}
    <div class="metric-sub" style="margin-top:12px">上標數字為腳註，對應第 6 節「資料來源」清單編號。</div></article>
    <article class="insight-block sec"><div class="sec-head"><div class="sec-num">3</div>
    <div><h3 class="sec-title">推論</h3><div class="sec-sub">Inference</div></div></div>
    {insight_list(reasoning.get('inferences', []), numbered=True)}</article>
    <article class="insight-block sec"><div class="sec-head"><div class="sec-num">4</div>
    <div><h3 class="sec-title">反方證據</h3><div class="sec-sub">Counter evidence</div></div></div>
    {insight_list(reasoning.get('counter_evidence', []))}</article>
    <article class="insight-block sec accent"><div class="sec-head"><div class="sec-num">5</div>
    <div><h3 class="sec-title">信心與限制</h3><div class="sec-sub">Confidence &amp; limitations</div></div>
    <span class="conf-badge{confidence_class}">信心 {confidence_label}／{confidence}%</span></div>
    {insight_list(result.get('risk_factors', []))}
    <div class="section-tag" style="margin-top:18px">後續觀察重點 · Monitoring plan</div>
    {insight_list(reasoning.get('observation_points', []), numbered=True)}</article>
    <article class="insight-block sec"><div class="sec-head"><div class="sec-num">6</div>
    <div><h3 class="sec-title">資料來源</h3><div class="sec-sub">Sources</div></div>
    <span class="meta-chip" style="margin-left:auto">{len(evidence)} 筆</span></div>
    <ul class="src-list">{source_items}</ul></article>
    <div class="disclaimer"><strong>研究聲明</strong><span>本報告僅供研究與展示用途，不構成投資建議、買賣指令或任何形式的財務承諾。請搭配完整 Evidence 與自身風險承受度獨立判斷。</span></div>
    <details><summary>查看原始 report.md 內容</summary><pre class="raw">{html.escape(report)}</pre></details></section>
    <section class="panel tab-panel" id="charts" role="tabpanel" hidden>
    <div class="report-head"><div><div class="report-kicker">Interactive charts</div><h2 style="margin:7px 0 0">互動圖表與原始訊號</h2></div>
    <div class="report-meta"><span class="meta-chip">滑鼠移入圖表可查看每個資料點</span></div></div>
    <article class="insight-block" style="margin-top:22px"><span class="section-tag">Price trend</span><h3>{html.escape(result['coin'])} 價格走勢</h3>
    <div class="muted" style="font-size:13px;margin-bottom:6px">資料來源：market evidence 的每日收盤價（USD）</div>
    {price_chart}
    <div class="chart-caption"><span>{price_caption}</span><span>移動滑鼠可顯示該日日期與收盤價</span></div></article>
    <article class="insight-block" style="margin-top:16px"><span class="section-tag">Long/short position ratio</span><h3>大戶多空持倉比走勢</h3>
    <div class="muted" style="font-size:13px;margin-bottom:6px">資料來源：Binance 大戶持倉量多空比（非帳戶數）；虛線為 50% 多空中性水位</div>
    <div class="metrics" style="grid-template-columns:repeat(3,1fr);margin:0 0 14px">
    <div class="card"><div class="metric-label">多方佔比</div><div class="metric-value">{metric(lsratio_current.get('long_pct') if lsratio_current else None, '%')}</div></div>
    <div class="card"><div class="metric-label">空方佔比</div><div class="metric-value">{metric(lsratio_current.get('short_pct') if lsratio_current else None, '%')}</div></div>
    <div class="card"><div class="metric-label">判斷可行性</div><div class="metric-value">{metric(lsratio_content.get('consistency_pct'), '%')}</div><div class="metric-sub">近期同方向比例</div></div></div>
    <div class="muted" style="margin-bottom:8px">{html.escape(lsratio_bias_labels.get(lsratio_content.get('bias'), 'N/A'))}</div>
    {lsratio_chart}
    <div class="chart-caption"><span>{lsratio_caption}</span><span>移動滑鼠可顯示該時點與多方佔比 %</span></div></article>
    <article class="insight-block accent" style="margin-top:16px"><span class="section-tag">Vegas Channel + RSI strategy</span><h3>Vegas 通道狀態（4H 趨勢 / 1H 執行）</h3>
    <div style="margin-bottom:12px"><span class="badge{'' if vegas_alignment and vegas_alignment.get('passed') else ' fail'}">{'通過' if vegas_alignment and vegas_alignment.get('passed') else '不通過'}</span>
    <span class="muted" style="margin-left:10px">{html.escape(vegas_alignment.get('note')) if vegas_alignment else '資料暫時無法取得'}</span></div>
    <ul class="insight-list">{vegas_html}</ul>
    <div class="metric-sub" style="margin-top:10px">大小時區方向須一致才「通過」；EMA144~987 通道 + RSI(6) + 成交量脈衝確認，需 1000 根K棒歷史，與其他 14 天指標的資料窗口不同</div></article>
    <article class="insight-block accent" style="margin-top:16px"><span class="section-tag">Macro backdrop</span><h3>總體經濟背景：恐懼貪婪指數與聯準會</h3>
    <div class="muted" style="font-size:13px;margin-bottom:6px">資料來源：alternative.me（全市場，非單一幣種）；虛線為 50 中性水位</div>
    <div class="metrics" style="grid-template-columns:repeat(2,1fr);margin:0 0 14px">
    <div class="card"><div class="metric-label">恐懼貪婪指數</div><div class="metric-value">{metric(macro_content.get('fear_greed_value'))}</div>
    <div class="metric-sub">{html.escape(str(macro_content.get('fear_greed_classification') or 'N/A'))}</div></div>
    <div class="card"><div class="metric-label">14 天變化</div><div class="metric-value">{metric(macro_content.get('fear_greed_change_14d'))}</div>
    <div class="metric-sub">{html.escape(fng_direction_labels.get(macro_content.get('risk_appetite_direction'), 'N/A'))}</div></div></div>
    {fng_chart}
    <div class="chart-caption"><span>{fng_caption}</span><span>移動滑鼠可顯示該時點與指數值</span></div>
    <div class="section-tag" style="margin-top:16px">Federal Reserve 貨幣政策發布</div>
    <ul class="insight-list">{fed_rows}</ul></article>
    <div class="report-grid" style="margin-top:16px"><article class="insight-block"><span class="section-tag">News basis</span><h3>消息面依據：新聞標題</h3>
    <ul class="insight-list">{news_rows}</ul></article>
    <article class="insight-block"><span class="section-tag">Social basis</span><h3>消息面依據：社群討論關鍵字</h3>
    <ul class="insight-list">{social_rows}</ul>
    <div class="metric-sub" style="margin-top:10px">綠色徽章＝正向關鍵字，紅色徽章＝負向關鍵字，兩者相減決定情緒判斷</div></article></div>
    <div class="report-grid" style="margin-top:16px"><article class="insight-block accent"><span class="section-tag">Known whale wallets</span><h3>已知大戶錢包餘額</h3>
    <ul class="insight-list">{whale_rows}</ul>
    <div class="metric-sub" style="margin-top:10px">僅追蹤已知大型交易所/機構地址的即時餘額，非全網即時巨鯨偵測；目前僅支援 BTC/ETH/BNB</div></article>
    <article class="insight-block accent"><span class="section-tag">Official announcements</span><h3>官方公告</h3>
    <ul class="insight-list">{announcement_rows}</ul>
    <div class="metric-sub" style="margin-top:10px">來源：{html.escape(str((announcement_item or {}).get('source', 'N/A')))}
    ／{'第一方官方 feed' if announcement_content.get('first_party') else '官方網域限定的新聞聚合（非第一方 feed，可靠度較低）'}</div></article></div></section>
    <section class="panel tab-panel" id="evidence" role="tabpanel" hidden><h2>Evidence 資料清單</h2>
    <div class="table-wrap"><table><thead><tr><th>Evidence ID</th><th>資料來源</th><th>類型</th><th>取得時間</th><th>可靠度</th></tr></thead><tbody>{rows}</tbody></table></div></section>
    <section class="panel tab-panel" id="execution" role="tabpanel" hidden><div class="run-summary"><div>
    <span class="badge{'' if pipeline_clean else ' fail'}">{'Pipeline Success' if pipeline_clean else 'Pipeline Degraded'}</span>
    <h2 style="margin:12px 0 5px">{'所有 Agent 步驟均成功完成' if pipeline_clean else '流程完成，但部分來源以 fallback 或逾時跳過'}</h2>
    <div class="muted">{html.escape(str(llm_step.get('provider', 'LLM')))} · {html.escape(str(llm_step.get('model', '')))}</div>
    <div class="metric-sub">時間預算 {time_budget.get('budget_seconds', 'N/A')} 秒
    ／LLM 判斷時剩餘 {time_budget.get('llm_seconds_remaining_at_decision', 'N/A')} 秒
    ／watchdog 跳過 {len(time_budget.get('sources_skipped_by_watchdog') or [])} 個來源</div></div>
    <div><div class="metric-label">總執行時間</div><div class="run-time">{duration_seconds} 秒</div></div></div>
    <div class="muted" style="margin-bottom:14px">來源收集結果：{html.escape("、".join(execution.get("collection") or []))}</div>
    <div class="steps">{steps}</div><details><summary>查看原始 Execution Log</summary>
    <pre class="raw">{html.escape(json.dumps(execution, ensure_ascii=False, indent=2))}</pre></details></section></main>
    <script>const tabs=[...document.querySelectorAll('[role="tab"]')];const panels=[...document.querySelectorAll('[role="tabpanel"]')];
    tabs.forEach(tab=>tab.addEventListener("click",()=>{{tabs.forEach(t=>t.setAttribute("aria-selected","false"));
    panels.forEach(p=>p.hidden=true);tab.setAttribute("aria-selected","true");document.getElementById(tab.getAttribute("aria-controls")).hidden=false;}}));</script>
    </body></html>"""


def _comparison_page(payload: dict) -> str:
    coin_a, coin_b = payload["coins"]
    comparison = payload["comparison"]
    profiles = payload["profiles"]

    def cell(value) -> str:
        if value is None:
            return "N/A"
        return f"{value:,.2f}" if isinstance(value, float) else f"{value:,}"

    def dimension(title: str, tag: str, key: str, rows: list[tuple[str, object, object]], basis: str) -> str:
        verdict = comparison[key]["verdict"]
        body = "".join(
            f"<tr><td>{html.escape(label)}</td><td>{cell(value_a)}</td><td>{cell(value_b)}</td></tr>"
            for label, value_a, value_b in rows
        )
        return f"""<article class="insight-block" style="margin-bottom:16px"><span class="section-tag">{html.escape(tag)}</span>
        <h3>{html.escape(title)}</h3>
        <div class="conclusion" style="margin:0 0 14px;padding:16px"><p style="font-size:15px">{html.escape(verdict)}</p></div>
        <div class="table-wrap"><table><thead><tr><th>指標</th><th>{html.escape(coin_a)}</th><th>{html.escape(coin_b)}</th></tr></thead>
        <tbody>{body}</tbody></table></div>
        <div class="metric-sub" style="margin-top:10px">判讀依據：{html.escape(basis)}</div></article>"""

    liquidity_html = dimension("流動性", "Liquidity", "liquidity", [
        ("平均日成交額 (USD)", profiles[coin_a]["liquidity"]["avg_daily_volume_usd"], profiles[coin_b]["liquidity"]["avg_daily_volume_usd"]),
        ("最新成交額 (USD)", profiles[coin_a]["liquidity"]["latest_volume_usd"], profiles[coin_b]["liquidity"]["latest_volume_usd"]),
        ("成交量變化 (%)", profiles[coin_a]["liquidity"]["volume_trend_pct"], profiles[coin_b]["liquidity"]["volume_trend_pct"]),
    ], profiles[coin_a]["liquidity"]["basis"])

    risk_rows = [("綜合暴險分數 (0-100)", profiles[coin_a]["risk_exposure"]["composite_score"], profiles[coin_b]["risk_exposure"]["composite_score"]),
                 ("可用組成項目數", profiles[coin_a]["risk_exposure"]["components_available"], profiles[coin_b]["risk_exposure"]["components_available"])]
    component_labels = {"funding_stress": "資金費率擁擠度", "positioning_crowding": "大戶持倉偏斜",
                        "rsi_extremity": "RSI 極端度", "timeframe_conflict": "時區訊號衝突", "realised_volatility": "已實現波動度"}
    for component, label in component_labels.items():
        risk_rows.append((label, profiles[coin_a]["risk_exposure"]["components"].get(component),
                          profiles[coin_b]["risk_exposure"]["components"].get(component)))
    risk_html = dimension("風險敞口", "Risk exposure", "risk_exposure", risk_rows, profiles[coin_a]["risk_exposure"]["basis"])

    attention_html = dimension("市場關注度", "Market attention", "attention", [
        ("社群互動總量（無上限）", profiles[coin_a]["attention"]["social_engagement_total"], profiles[coin_b]["attention"]["social_engagement_total"]),
        ("新聞則數（抓取上限 5）", profiles[coin_a]["attention"]["news_article_count"], profiles[coin_b]["attention"]["news_article_count"]),
        ("官方公告則數（抓取上限 5）", profiles[coin_a]["attention"]["official_announcement_count"], profiles[coin_b]["attention"]["official_announcement_count"]),
        ("社群貼文數（抓取上限 25）", profiles[coin_a]["attention"]["social_post_count"], profiles[coin_b]["attention"]["social_post_count"]),
    ], profiles[coin_a]["attention"]["basis"])

    def leg_card(coin: str) -> str:
        reasoning = payload["results"][coin]["reasoning"]
        confidence = max(0, min(100, round(float(reasoning.get("confidence", 0)) * 100)))
        return f"""<article class="insight-block"><span class="section-tag">{html.escape(coin)} 個別結論</span>
        <h3>信心度 {confidence}%</h3><p style="color:#c9d5e4;line-height:1.7">{html.escape(reasoning['market_judgment'])}</p>
        <div class="metric-sub" style="margin-top:10px">Evidence {len(payload['results'][coin]['evidence_ids'])} 筆
        ／完整報告輸出於 <code>outputs-day5/comparison/{html.escape(coin)}/report.md</code></div></article>"""

    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{html.escape(coin_a)} vs {html.escape(coin_b)} 比較研究</title><style>{BASE_CSS}</style></head><body>
    <main class="wrap"><div class="topbar"><div><span class="badge">比較分析完成</span>
    <h1 style="font-size:clamp(32px,4vw,48px)">{html.escape(coin_a)} vs {html.escape(coin_b)}</h1>
    <div class="muted">{html.escape(payload['question'])}</div></div><a class="back" href="/">＋ 新增研究</a></div>
    <section class="panel" style="margin-top:26px">
    <div class="report-head"><div><div class="report-kicker">Comparative Research Brief</div>
    <h2 style="margin:7px 0 0">三維度並列比較</h2></div>
    <div class="report-meta"><span class="meta-chip">{round(payload['duration_ms'] / 1000, 1)} 秒完成</span>
    <span class="meta-chip">共用單一時間預算</span></div></div>
    <article class="conclusion" style="margin-top:20px"><span class="section-tag">Comparative conclusion</span><h3>比較結論</h3>
    <p>{html.escape(comparison['summary'])}</p></article>
    {liquidity_html}{risk_html}{attention_html}
    <div class="report-grid">{leg_card(coin_a)}{leg_card(coin_b)}</div>
    <div class="disclaimer"><strong>比較限制</strong><span>{html.escape(comparison['caveat'])}</span></div>
    <details><summary>查看原始 comparison.md 內容</summary><pre class="raw">{html.escape(payload['markdown'])}</pre></details>
    </section></main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send(_home_page())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        # Never let a mis-encoded body kill the request thread and return an empty reply: browsers
        # post UTF-8 from this page, but a hand-rolled client on a non-UTF-8 console does not.
        values = parse_qs(self.rfile.read(length).decode("utf-8", errors="replace"))
        coin = values.get("coin", ["ETH"])[0].upper()
        question = values.get("question", ["Market analysis"])[0]
        compare_with = values.get("compare_with", [""])[0].strip().upper()
        try:
            if compare_with:
                payload = run_comparison(
                    coin,
                    compare_with,
                    question,
                    Path("outputs-day5/comparison"),
                    live=True,
                    use_llm=llm_is_configured(),
                )
                self._send(_comparison_page(payload))
                return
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
    loaded = load_dotenv()
    if loaded:
        print(f"[env] loaded from .env: {', '.join(loaded)}")
    info = llm_runtime_info()
    if llm_is_configured():
        print(f"[llm] {info['provider']} / {info['model']} - structured reasoning enabled")
    else:
        print(f"[llm] provider={info['provider']} - no API key, using deterministic fallback")
    print(f"[web] http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
