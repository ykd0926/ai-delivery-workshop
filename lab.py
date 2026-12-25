"""Run a lesson from the unpacked workshop root."""
import argparse
import difflib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
PAIR = ("board.py", "dispatch.py")
FIRST = ("oldest", "priority", "archive")
FIVE = FIRST + ("all_archived", "empty")
APP = (*PAIR, "desk.py", "server.py", "web/index.html")


def folder(prefix):
    parent = ROOT / "runs"
    parent.mkdir(exist_ok=True)
    return Path(tempfile.mkdtemp(dir=parent, prefix=prefix + "-"))


def copy_part(src, dst):
    dst.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(src, dst)


def exercise(path, cases=FIVE):
    copy_part(ROOT / "tests/test_contract.py", path / "test_contract.py")
    command = ["-m", "unittest", "-v"] + ["test_contract.Rules.test_" + name for name in cases]
    return run_python(path, command)


def run_python(path, args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    return subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8", *args],
                          cwd=path, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                          errors="replace", timeout=60)


def start():
    if WORK.exists():
        print("work/ 已存在。请继续原练习，或自行改名备份后再开始。")
        return 2
    WORK.mkdir()
    for name in APP:
        source = ROOT / "starter" if name in PAIR else ROOT
        copy_part(source / name, WORK / name)
    desk = WORK / "desk.py"
    code = desk.read_text(encoding="utf-8")
    i, j = code.index("                    chosen ="), code.index("                else:\n                    key =")
    desk.write_text(code[:i] + '                    raise NotImplementedError("接入派单动作")\n' + code[j:], encoding="utf-8")
    ui = WORK / "web/index.html"
    html = ui.read_text(encoding="utf-8")
    ui.write_text(html.replace('el("send").onclick = () => request("dispatch");',
                               '// TODO: 点击 send 时发起派单请求'), encoding="utf-8")
    print("已准备 work/。修改 work/board.py 和 work/dispatch.py，运行 python lab.py check。")
    return 0


def check(three=False):
    path = folder("student")
    for name in PAIR:
        copy_part(WORK / name, path / name)
    result = exercise(path, FIRST if three else FIVE)
    (path / "tests.log").write_text(result.stdout, encoding="utf-8")
    print(result.stdout)
    print(path.relative_to(ROOT))
    return result.returncode


def diff():
    for name in APP:
        def lines(p):
            return (p / name).read_text(encoding="utf-8-sig").splitlines(keepends=True)
        print("".join(difflib.unified_diff(lines(WORK), lines(ROOT), "work/" + name, name)))
    return 0


def full():
    base = folder("integration")
    for name in APP:
        copy_part(WORK / name, base / name)
    for name in ("test_contract.py", "test_desk.py", "test_http.py"):
        copy_part(ROOT / "tests" / name, base / "tests" / name)
    result = run_python(base, ["-m", "unittest", "discover", "-s", "tests", "-v"])
    (base / "tests.log").write_text(result.stdout, encoding="utf-8")
    print(result.stdout, base.relative_to(ROOT))
    return result.returncode or int("Ran 18 tests" not in result.stdout or
                                    not result.stdout.rstrip().endswith("OK"))


def replay():
    path = folder("boundary")
    print(path.relative_to(ROOT))
    ok = True
    for stage, source, cases, errors in [
        ("01-original", ROOT / "starter/before.py", FIRST, 0),
        ("02-boundaries", ROOT / "starter/before.py", FIVE, 2),
        ("03-fixed", ROOT / "dispatch.py", FIVE, 0),
    ]:
        phase = path / stage
        copy_part(ROOT / "board.py", phase / "board.py")
        copy_part(source, phase / "dispatch.py")
        result = exercise(phase, cases)
        out = result.stdout
        (phase / "tests.log").write_text(out, encoding="utf-8")
        matches = (result.returncode == int(bool(errors)) and
                   f"Ran {len(cases)} tests" in out and out.count(" ... ok") == len(cases) - errors)
        if errors:
            matches = (matches and "FAILED (errors=2)" in out and
                       out.count("ValueError:") == 2 and
                       all(f"ERROR: test_{s} " in out for s in ("empty", "all_archived")))
        else:
            matches = matches and out.rstrip().endswith("OK")
        print(f"{stage}   passed={out.count(' ... ok')}/{len(cases)}   "
              f"errors={out.count(' ... ERROR')}   exit={result.returncode}   expected={matches}")
        if not matches:
            print(out)
        ok &= matches
    print("REPLAY OK" if ok else "REPLAY MISMATCH")
    return 0 if ok else 1


if __name__ == "__main__":
    actions = {"start": start, "three": lambda: check(True), "check": check,
               "diff": diff, "replay": replay, "full": full}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=actions)
    try:
        sys.exit(actions[parser.parse_args().action]())
    except (OSError, subprocess.TimeoutExpired) as error:
        print("练习受阻，请检查文件、写入权限和超时。新练习先运行 python lab.py start。", error)
        sys.exit(2)
