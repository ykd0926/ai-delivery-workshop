"""第 06 章选做。对同一份派单台逐层核对页面、HTTP 和内存队列。"""
import hashlib
import re
import tempfile
from contextlib import contextmanager, redirect_stderr
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError as BrowserTimeout, expect

from lab import APP, ROOT, copy_part, run_python
from server import make_server

HANDLER = b'el("send").onclick = () => request("dispatch");'
WINDOW_MS = 1200


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def baseline(html, path, result):
    """原测试和浏览器收到的页面内容相同，不覆盖 work/。"""
    result["html_sha256"] = hashlib.sha256(html).hexdigest()
    result["steps"] = []
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for name in APP:
            copy_part(ROOT / name, base / name)
        (base / "web/index.html").write_bytes(html)
        for test in (ROOT / "tests").glob("test_*.py"):
            copy_part(test, base / "tests" / test.name)
        proc = run_python(base, ["-m", "unittest", "discover", "-s", "tests", "-v"])
    path.write_text(proc.stdout, encoding="utf-8")
    count = re.search(r"^Ran (\d+) tests? in ", proc.stdout, re.M)
    result["tests"] = int(count[1]) if count else 0
    result["passed"] = len(re.findall(r"(?:^| \.\.\. )ok$", proc.stdout, re.M))
    check(proc.returncode == 0 and result["tests"] == result["passed"] == 18
          and proc.stdout.rstrip().endswith("OK"), f"原 18 项检查未全部通过，见 {path.name}")


@contextmanager
def serve(html, log):
    """只替换本次服务的内存页面。每版用独立队列、临时端口。"""
    with log.open("w", encoding="utf-8") as stream, redirect_stderr(stream), make_server() as http:
        check(http.page == (ROOT / "web/index.html").read_bytes(), "服务载入的页面与参考文件不同")
        http.page = html
        thread = Thread(target=http.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield http
        finally:
            http.shutdown()
            thread.join()


def open_tab(context, url, html):
    page = context.new_page()
    response = page.goto(url)
    check(response.status == 200 and response.body() == html, "浏览器收到的页面与待验版本不同")
    expect(page.locator("#choice")).to_have_text("T01")
    expect(page.locator("#version")).to_have_text("修订号 0")
    expect(page.locator("#send")).to_be_enabled()
    expect(page.locator("#board tr:first-child td:first-child")).to_have_text("T02")
    return page


def click(page, http, steps, shot, expected):
    """每次点击独立记账。先保存实际证据，再判定。"""
    posts, reads = [], []

    def observe(request):
        if request.method == "POST":
            posts.append(request)
        elif request.url.endswith("/api/state"):
            reads.append(request)

    page.on("request", observe)
    step = {"tab": "B" if expected == 409 else "A", "requests": [], "screenshot": shot.name,
            "expected_http": expected, "matched": False}
    steps.append(step)
    try:
        # 点击本身超时一定失败，只有其后的“未观察到 POST”可以是预期结果。
        page.get_by_role("button", name="派出下一单", exact=True).click()
        if expected is None:
            if not posts:
                try:
                    page.wait_for_event("request", predicate=lambda r: r.method == "POST",
                                        timeout=WINDOW_MS)
                except BrowserTimeout:
                    pass
        else:
            text = "已派出 T01" if expected == 200 else "数据已变动，已刷新"
            expect(page.locator("#notice")).to_contain_text(text)
    finally:
        page.screenshot(path=shot, full_page=True, animations="disabled")
        state = http.desk.state()
        step.update(page_next=page.locator("#choice").inner_text(),
                    notice=page.locator("#notice").inner_text(), revision=state["revision"],
                    next=state["next"]["id"] if state["next"] else None,
                    board=[r["id"] for r in state["board"]],
                    archived=[r["id"] for r in state["archived"]], refreshes=len(reads))
        for req in posts:
            response = req.response()
            step["requests"].append(dict(path=urlsplit(req.url).path,
                                         status=response.status if response else None,
                                         body=req.post_data_json))
        page.remove_listener("request", observe)

    wanted = [] if expected is None else [dict(path="/api/action", status=expected,
                                               body={"action": "dispatch", "revision": 0})]
    check(step["requests"] == wanted, f"{shot.stem} 的派单请求、修订号或响应码不符合预期")
    changed = expected is not None
    board = ["T02"] if changed else ["T02", "T01"]
    archived = ["T00", "T01"] if changed else ["T00"]
    check(step["revision"] == int(changed) and step["page_next"] == step["next"] ==
          ("T02" if changed else "T01"), "页面、下一单或修订号异常")
    check(step["board"] == board and step["archived"] == archived, "服务端队列或归档不符")
    expect(page.locator("#version")).to_have_text(f"修订号 {int(changed)}")
    expect(page.locator("#archived tr td:first-child")).to_have_text(archived)
    expect(page.locator("#board tr td:first-child")).to_have_text(
        [re.compile("^" + key) for key in board])
    if expected == 409:
        check(len(reads) == 1 and reads[0].response().status == 200, "旧页面没有重新读取队列")
    step["matched"] = True


def run(browser, report, folder):
    fixed = (ROOT / "web/index.html").read_bytes()
    check(fixed.count(HANDLER) == 1, "按钮绑定须恰有一处，未能构造单行对照")
    broken = fixed.replace(HANDLER, "// TODO: 点击 send 时发起派单请求".encode("utf-8"))
    report["no_post_window_ms"] = WINDOW_MS
    for phase, html in (("before", broken), ("after", fixed)):
        result = report[phase]
        baseline(html, folder / f"{phase}.log", result)
        with serve(html, folder / f"{phase}-http.log") as http:
            url = f"http://127.0.0.1:{http.server_port}/"
            errors = []
            with browser.new_context(viewport={"width": 1200, "height": 820},
                                     locale="zh-CN", service_workers="block") as context:
                context.set_default_timeout(6000)
                context.on("weberror", lambda e: errors.append(str(e.error)))
                a = open_tab(context, url, html)
                if phase == "before":
                    click(a, http, result["steps"], folder / "before.png", None)
                else:
                    b = open_tab(context, url, html)
                    click(a, http, result["steps"], folder / "after.png", 200)
                    expect(b.locator("#version")).to_have_text("修订号 0")
                    expect(b.locator("#choice")).to_have_text("T01")
                    click(b, http, result["steps"], folder / "stale.png", 409)
            check(not errors, "页面抛出 JavaScript 异常：" + " / ".join(errors))
        result["button_acceptance"] = "FAIL" if phase == "before" else "PASS"
