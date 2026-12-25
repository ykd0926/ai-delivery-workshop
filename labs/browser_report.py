"""Self-contained browser lab report. Works offline, including screenshot zoom."""
from base64 import b64encode
from html import escape
from pathlib import Path


STYLE = """
:root {color:#172a2b;background:#f3f5f3;font:15px/1.65 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;
  --teal:#066c61;--line:#d9e2de;--muted:#526665;--mono:Consolas,"Liberation Mono",monospace}
* {box-sizing:border-box;overflow-wrap:anywhere}
body {width:min(1110px,92%);margin:0 auto;padding:24px 0 36px}
h1,h2,p,dl,dd {margin:0}
.row {display:flex;gap:6px 18px;align-items:center;justify-content:space-between;flex-wrap:wrap}
header,footer,details,dt {color:var(--muted);font-size:13px}
header {padding-bottom:15px;border-bottom:1px solid var(--line)}
header b {color:var(--teal);font-size:15px}
h1 span,time {display:inline-block}
h1 {margin:25px 0 10px;line-height:1.3;font-size:clamp(25px,3.3vw,38px);text-wrap:balance}
.result {color:#fff;background:#123e3b;display:inline-block;padding:3px 10px;border-radius:5px;
  margin:4px 10px 4px 0;font-weight:650;letter-spacing:.03em;font-size:14px}
.warning {background:#8d3822}
.error {color:#8d3822;white-space:pre-wrap}
main {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin:22px 0}
article {background:white;border:1px solid var(--line);border-radius:14px;min-width:0;padding:20px}
article:not(.last) {display:flex;flex-direction:column;justify-content:space-between}
.last {grid-column:1/-1;display:grid;grid-template-columns:1.55fr 1fr;gap:24px;align-items:center}
h2 {font-size:19px;line-height:1.4}
.index {font:600 14px var(--mono);color:var(--teal);margin-right:10px}
small {font-size:13px;color:var(--muted)}
.finding {font-weight:650;font-size:17px;color:var(--teal);margin:13px 0}
.first .finding {color:#993c1a}
dl {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;padding:13px 0;
  border-block:1px solid var(--line);margin:13px 0}
dd {font:600 21px/1.4 var(--mono)}
.notice {font-size:14px;color:var(--muted);margin-top:4px}
button,summary {font:inherit;cursor:pointer;color:var(--teal)}
button {background:none;border:0;padding:0}
.shot {display:block;width:100%;cursor:zoom-in;text-align:right;font-size:13px}
.shot img {display:block;width:100%;border:1px solid var(--line);border-radius:8px;margin:17px 0 4px}
.last .shot img {margin-top:0}
dialog {color:inherit;width:min(95vw,1280px);max-height:95vh;border:0;border-radius:10px;padding:8px 15px}
dialog::backdrop {background:#142826b8}
dialog form {position:sticky;top:-8px;background:white;padding:6px;text-align:right}
dialog img {display:block;width:100%}
details {padding-bottom:16px}
footer {padding-top:16px;border-top:1px solid var(--line)}
footer strong {color:#172a2b}
@media(max-width:820px) {main,.last {grid-template-columns:1fr}.last {gap:16px}}
@media(max-width:475px) {h1 {font-size:clamp(21px,6.3vw,25px)}dl {grid-template-columns:1fr 1fr}article {padding:16px}}
@media print {article {break-inside:avoid}.shot span {display:none}.result {background:none;color:#172a2b}}
"""


def text(value):
    return escape(str(value)) if value is not None else "—"


def photo(folder, step, label):
    name = Path(step.get("screenshot") or "")
    if name.name != str(name) or name.suffix != ".png":
        return "<small>没有截图</small>"
    try:
        data = b64encode((folder / name).read_bytes()).decode("ascii")
    except OSError:
        return "<small>未找到截图文件</small>"
    return f'''<button class="shot" aria-haspopup="dialog"><img src="data:image/png;base64,{data}"
        alt="{label}点击后的派单台"><span>放大截图 ↗</span></button>'''


def render(report, folder):
    result = report.get("result")
    ok = result == "PASS"
    before, after = report.get("before", {}), report.get("after", {})
    title = ("<span>两版都过了 18 项检查，</span><span>按钮真能派单吗？</span>"
             if all(v.get("passed") == v.get("tests") == 18 for v in (before, after))
             else "点下「派出下一单」，队列发生了什么变化？")
    verdict = {"PASS": "对照复现成功", "FAIL": "实测与预期不符", "BLOCKED": "验收受阻"}.get(result, "未完成")

    def panel(number, group, index, label, finding, style=""):
        steps = group.get("steps", [])
        step = steps[index] if len(steps) > index else {}
        count = f'原检查通过 {text(group.get("passed"))} / {text(group.get("tests"))}' if not index else "沿用旧页面"
        head = f'<div class="row"><h2><span class="index">0{number}</span>{label}</h2><small>{count}</small></div>'
        if not step:
            return f'<article class="{style}"><div>{head}<p class="notice">尚无点击记录。</p></div></article>'
        posts = step.get("requests", [])
        status = " / ".join(text(r.get("status")) for r in posts) or "—"
        metrics = [("POST 次数", len(posts)), ("HTTP 响应", status),
                   ("队列修订号", text(step.get("revision"))), ("下一单", text(step.get("next")))]
        stats = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in metrics)
        archived = "、".join(map(text, step.get("archived", []))) or "无"
        summary = f'<p class="finding">{finding}</p>' if ok else ""
        return f'''<article class="{style}"><div>{head}{summary}<dl>{stats}</dl>
          <p>页面显示 {text(step.get("page_next"))}　已归档 {archived}</p>
          <p class="notice">页面提示　{text(step.get("notice"))}</p></div>
          {photo(folder, step, label)}</article>'''

    env = " · ".join(text(report.get(k)) for k in ("platform", "browser"))
    when = text(report.get("started_utc")).replace("T", " ").replace("+00:00", " UTC")
    window = report.get("no_post_window_ms", 0) / 1000
    error = f'<p class="error">{text(report["error"])}</p>' if report.get("error") else ""
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>派单台 · 浏览器验收记录</title><style>{STYLE}</style></head>
<body><header class="row"><b>派单台　/　Playwright 浏览器验收</b><span>{env} · <time>{when}</time></span></header>
<h1>{title}</h1>
<p><span class="result {'' if ok else 'warning'}">{text(result)} · {verdict}</span>
验收针对教学样例。起始修订号为 0，T00 已归档，下一单应派 T01。</p>{error}
<main>
{panel(1, before, 0, "修复前 · 标签 A", f"未通过。点击后 {window:g} 秒内无 POST，T01 仍待派。", "first")}
{panel(2, after, 0, "修复后 · 标签 A", "通过。T01 已归档，下一单变为 T02。")}
{panel(3, after, 1, "修复后 · 标签 B", "旧页面仍按修订号 0 派单，服务拒绝了这次请求。T02 仍待派。", "last")}
</main>
<details><summary>运行环境与页面指纹</summary>
<p>Python {text(report.get("python"))} · Playwright {text(report.get("playwright"))}</p>
<p>修复前 SHA-256　<code>{text(before.get("html_sha256"))}</code></p>
<p>修复后 SHA-256　<code>{text(after.get("html_sha256"))}</code></p></details>
<footer><strong>杨凯迪（Cody）</strong>　深圳市千帆共创科技有限公司 CTO、TEAM AGENT 项目负责人</footer>
<dialog aria-label="放大截图"><form method="dialog"><button>关闭 ×</button></form><img alt=""></dialog>
<script>
const viewer = document.querySelector("dialog");
for (const button of document.querySelectorAll(".shot")) {{
  button.onclick = () => {{
    const image = viewer.querySelector("img");
    image.src = button.firstElementChild.src;
    image.alt = button.firstElementChild.alt;
    viewer.showModal();
    viewer.scrollTop = 0;
  }};
}}
</script></body></html>'''
