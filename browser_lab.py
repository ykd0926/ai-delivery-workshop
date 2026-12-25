"""第 06 章选做。命令 python browser_lab.py，禁止下载时加 --offline。"""
import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
import os
import platform
import subprocess
import sys

from lab import ROOT, folder
from labs.browser_report import render

REQUIREMENTS = ROOT / "requirements-browser.txt"
PIN = REQUIREMENTS.read_text(encoding="utf-8").strip().split("==")[1]


def installed():
    try:
        return metadata.version("playwright")
    except metadata.PackageNotFoundError:
        return None


def isolated_python(offline):
    """只在当前 Python 缺少指定版本时才需要项目私有环境。"""
    env = ROOT / "runs" / ".browser-venv"
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not exe.exists():
        if offline:
            raise RuntimeError(f"离线模式缺少 Playwright {PIN}，请先准备浏览器依赖")
        print("首次运行，将在 runs/.browser-venv 内准备 Playwright。", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True, timeout=120)
    probe = f"import importlib.metadata as m; raise SystemExit(m.version('playwright') != '{PIN}')"
    if subprocess.run([str(exe), "-I", "-c", probe], stderr=subprocess.DEVNULL).returncode:
        if offline:
            raise RuntimeError("离线环境缺少指定 Playwright 版本")
        subprocess.run([str(exe), "-I", "-m", "pip", "install", "-r", str(REQUIREMENTS)],
                       check=True, timeout=300)
    return exe


def launch(engine, offline):
    from playwright.sync_api import Error
    try:
        return engine.launch()
    except Error as exc:
        if offline or "Executable doesn't exist" not in str(exc):
            raise
    print("首次运行，将下载 Chromium 无头浏览器到 Playwright 缓存。", flush=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"],
                   env={**os.environ, "PLAYWRIGHT_SKIP_BROWSER_GC": "1"}, check=True, timeout=420)
    return engine.launch()


def summary(report):
    outcome = {"PASS": "对照复现成功", "FAIL": "实测与预期不符", "BLOCKED": "环境受阻"}
    rows = ["## 派单台 · Playwright 浏览器验收", "",
            f"**{report['result']} · {outcome[report['result']]}**　{report['started_utc']}", "",
            "| 场景 | 原检查 | POST | HTTP | 修订号 | 下一单 | 已归档 |",
            "|---|---|---:|---:|---:|---|---|"]
    for name, phase in (("修复前", report["before"]), ("修复后", report["after"])):
        for step in phase.get("steps", []):
            baseline = "同上" if step["tab"] == "B" else f"{phase['passed']}/{phase['tests']}"
            posts = step["requests"]
            http = ", ".join(str(r["status"]) for r in posts) or "—"
            rows.append(f"| {name} {step['tab']} | {baseline} | "
                        f"{len(posts)} | {http} | {step.get('revision', '—')} | "
                        f"{step.get('next', '—')} | {'、'.join(step.get('archived', []))} |")
    if report["error"]:
        rows.extend(["", "    " + report["error"].replace("\n", "\n    ")])
    else:
        window = report["no_post_window_ms"] / 1000
        rows.extend(["", f"修复前点击后 {window:g} 秒内未观察到 POST。修复后 A 派出 T01，旧页面 B 收到 409，"
                     "刷新后 T02 仍待派。PASS 表示这三种预期都已复现。"])
    return "\n".join(rows) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="只用已有环境，不下载依赖")
    args = parser.parse_args()
    report = dict(started_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  platform=platform.system(), python=platform.python_version(),
                  playwright=installed(), browser=None, before={}, after={}, error="")
    stage = "准备环境"
    out = None
    try:
        if report["playwright"] != PIN:
            exe = isolated_python(args.offline)
            if os.path.abspath(sys.executable) == str(exe):
                raise RuntimeError("项目环境版本不匹配，请检查 requirements-browser.txt")
            return subprocess.run([str(exe), "-E", "-s", "-X", "utf8", __file__, *sys.argv[1:]]).returncode

        from playwright.sync_api import sync_playwright
        from labs.browser_checks import run
        with sync_playwright() as pw, launch(pw.chromium, args.offline) as browser:
            out = folder("browser")
            report["browser"] = "Chromium " + browser.version
            stage = "执行验收"
            run(browser, report, out)
        report["result"] = "PASS"
    except Exception as exc:
        # 保留已收集的证据。依赖和系统错误不能被判为产品故障。
        blocked = stage == "准备环境" or isinstance(exc, (OSError, subprocess.SubprocessError))
        report["result"] = "BLOCKED" if blocked else "FAIL"
        if isinstance(exc, subprocess.CalledProcessError):
            detail = "安装未完成，请检查终端中的下载或权限错误"
        elif blocked and "Executable doesn't exist" in str(exc):
            detail = "缺少 Chromium，请先安装对应版本的浏览器"
        else:
            detail = str(exc).split("Call log:")[0].strip().replace(str(ROOT), ".")[:400]
        report["error"] = f"{stage} · {type(exc).__name__} · {detail}"

    out = out or folder("browser")
    code = {"PASS": 0, "FAIL": 1, "BLOCKED": 2}[report["result"]]
    report["exit"] = code
    (out / "receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    body = summary(report)
    (out / "report.md").write_text(body, encoding="utf-8")
    (out / "report.html").write_text(render(report, out), encoding="utf-8")
    print(body)
    print("报告", (out / "report.html").relative_to(ROOT).as_posix())
    return code


if __name__ == "__main__":
    sys.exit(main())
