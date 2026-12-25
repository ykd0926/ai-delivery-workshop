"""Offline, disposable Git handoff. Only verify trusted workshop bundles."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

from lab import ROOT, WORK, APP, copy_part, folder, run_python

SUITE = ("test_contract.py", "test_desk.py", "test_http.py")
REQUIRED = (5, 13)


def git(where, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file")
    cmd = ["git", "-c", "core.hooksPath=" + os.devnull,
           "-c", "user.name=Workshop", "-c", "user.email=lab@example.invalid",
           "-c", "commit.gpgSign=false", "-c", "core.autocrlf=false", *args]
    out = subprocess.run(cmd, cwd=where, env=env, capture_output=True, timeout=45,
                         text=True, encoding="utf-8", errors="replace")
    if out.returncode:
        raise RuntimeError(f"git {args[0]} failed: {out.stderr.strip()}")
    return out.stdout.strip()


def pack(src, parent, before=False):
    repo = parent / "source"
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "--template=", "--object-format=sha1", "-b", "main")
    for name in APP:
        path = ROOT / "starter/before.py" if before and name == "dispatch.py" else src / name
        copy_part(path, repo / name)
    git(repo, "add", "--", *APP)
    git(repo, "commit", "-qm", "Snapshot for independent review")
    ver = git(repo, "rev-parse", "HEAD")
    git(repo, "bundle", "create", "../delivery.bundle", "main")
    (parent / "card.md").write_text(
        "# 派单台交接卡 · v1\n\n本地教学快照。仅包含五个运行文件。\n\n"
        f"待验完整提交号 `{ver}`\n\n验收条件为 5 项规则、13 项应用检查均通过。"
        "T02 看板首行，T01 先派，全归档和空列表均无下一单。"
        "如版本不符，停止运行。请另作界面验收。\n\n"
        f"在可信教程根目录执行，换成接手人收到的实际文件路径。\n\n"
        f"```sh\npython handoff.py verify delivery.bundle {ver}\n```\n", encoding="utf-8")
    return ver


def inspect_tree(repo):
    files = git(repo, "ls-tree", "-r", "--full-tree", "HEAD").splitlines()
    regular = [s.split("\t", 1)[1] for s in files if s.startswith("100644 blob ")]
    if len(files) != len(APP) or set(regular) != set(APP):
        raise RuntimeError("快照必须恰好包含教程约定的五个普通文件")


def review(bundle, expected, parent):
    parent.mkdir(parents=True, exist_ok=True)
    repo = parent / "app"
    record = dict(expected=expected, actual=None, checks=0, status="BLOCKED", exit=2,
                  when=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                  system=platform.system(), stages=[], scope="local teaching snapshot")
    try:
        bundle = bundle.resolve(strict=True)
        if not bundle.is_file() or not re.fullmatch(r"[0-9a-f]{40}", expected):
            raise RuntimeError("需要本地 bundle 文件和完整的 40 位提交号")
        record["git"] = git(parent, "--version")
        git(parent, "clone", "-q", "--no-checkout", "--template=", "-b", "main",
            "--", str(bundle), "app")
        actual = record["actual"] = git(repo, "rev-parse", "HEAD")
        if actual != expected:
            raise RuntimeError("待验与实测提交不一致，未执行用例")
        inspect_tree(repo)
        git(repo, "checkout", "-q", "--detach", actual)
        if git(repo, "status", "--porcelain"):
            raise RuntimeError("检出后目录不干净")
        for module in SUITE:
            copy_part(ROOT / "tests" / module, repo / "tests" / module)
        for name, total in zip(("rules", "app"), REQUIRED):
            args = ["-m", "unittest", "discover", "-s", "tests", "-v", "-p",
                    "test_contract.py" if name == "rules" else "test_[dh]*.py"]
            result = run_python(repo, args)
            log = result.stdout
            (parent / f"{name}.log").write_text(log, encoding="utf-8")
            ran = re.search(r"^Ran (\d+) tests? in ", log, re.M)
            count = int(ran[1]) if ran else 0
            record["stages"].append(dict(name=name, command="python " + " ".join(args),
                                         checks=count, exit=result.returncode, log=name+".log"))
            if "_FailedTest" in log or count != total:
                raise RuntimeError(f"{name} 测试没有完整加载，检查日志")
            record["checks"] += count
            if result.returncode or not log.rstrip().endswith("OK"):
                record.update(status="FAIL", exit=1, reason=f"{name} 未通过，详见 {name}.log")
                break
        else:
            if git(repo, "status", "--porcelain", "--untracked-files=no") or git(repo, "rev-parse", "HEAD") != actual:
                raise RuntimeError("测试后交付文件或版本发生变化")
            record.update(status="PASS", exit=0, reason="规则与服务检查通过，界面需人工复核")
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        record["reason"] = str(exc)
    (parent / "receipt.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{record['status']}  checks={record['checks']}  exit={record['exit']}  {record['reason']}")
    print("  expected", expected, "\n  actual  ", record["actual"])
    return record


def drill():
    base = folder("handoff")
    print(base.relative_to(ROOT))
    a, b = base / "v1", base / "v2"
    old, new = pack(ROOT, a, before=True), pack(ROOT, b)
    miss = review(a / "delivery.bundle", new, base / "blocked")
    fail = review(a / "delivery.bundle", old, base / "fail")
    good = review(b / "delivery.bundle", new, base / "pass")
    ok = (miss["actual"] == old != new and miss["checks"] == 0 and miss["exit"] == 2
          and fail["exit"] == 1 and fail["checks"] == 5
          and good["exit"] == 0 and good["checks"] == sum(REQUIRED))
    if ok:
        log = (base / "fail/rules.log").read_text(encoding="utf-8")
        ok = ("FAILED (errors=2)" in log and log.count("ValueError:") == 2
              and all(f"ERROR: test_{s} " in log for s in ("empty", "all_archived")))
    print("DRILL OK" if ok else "DRILL MISMATCH")
    return 0 if ok else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("drill")
    commands.add_parser("pack").add_argument("--work", action="store_true")
    check = commands.add_parser("verify")
    check.add_argument("bundle", type=Path)
    check.add_argument("expected")
    args = parser.parse_args()
    if args.action == "drill":
        return drill()
    if args.action == "pack":
        dest = folder("package")
        version = pack(WORK if args.work else ROOT, dest)
        print(dest.relative_to(ROOT))
        print("复制命令核对当前交付包，独立交接时用提交人另行给出的版本号。")
        print(f"python handoff.py verify {dest.relative_to(ROOT).as_posix()}/delivery.bundle {version}")
        return 0
    dest = folder("review")
    print(dest.relative_to(ROOT))
    return review(args.bundle, args.expected, dest)["exit"]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print("受阻。请检查 Git、输入文件和本地目录权限。", error)
        sys.exit(2)
