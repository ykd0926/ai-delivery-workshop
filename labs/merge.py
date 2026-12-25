"""Replay two independent changes inside a new, local-only Git sandbox."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# Each variant below becomes a file in a real Git commit.
BASE_BOARD = """def active(rows):
    return [r for r in rows if not r.archived]


def visible(rows):
    return sorted(active(rows), key=lambda r: r.created)
"""
A_BOARD = BASE_BOARD.replace("r: r.created", "r: (-r.priority, r.created)")
BASE_DISPATCH = """def next_task(rows):
    return min(rows, key=lambda r: r.created)
"""
B_DISPATCH = """from board import visible


def next_task(rows):
    return visible(rows)[0]
"""
REPAIR = """from board import active


def next_task(rows):
    return min(active(rows), key=lambda r: r.created)
"""
CHECK = """from dataclasses import dataclass
import sys
from board import visible
from dispatch import next_task


@dataclass(frozen=True)
class Task:
    id: str
    created: str
    priority: int
    archived: bool = False


t0 = Task("T00", "08:50", 1, True)
t1 = Task("T01", "09:00", 1)
t2 = Task("T02", "09:05", 9)
cases = {
    "oldest": ("T01", lambda: next_task([t1, t2]).id),
    "priority": ("T02", lambda: visible([t1, t2])[0].id),
    "archive": ("T01", lambda: next_task([t0, t1]).id),
}

failed = False
for name in sys.argv[1:] or list(cases):
    want, run = cases[name]
    got = run()
    print(name, "expected=" + want, "actual=" + got, "PASS" if want == got else "FAIL")
    failed |= want != got
sys.exit(int(failed))
"""


def exercise(work, git_exe, log):
    repo = work / "repo"
    repo.mkdir()
    hooks = work / "hooks-disabled"
    hooks.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_MERGE_AUTOEDIT="no")

    def git(*args):
        result = subprocess.run([git_exe, *args], cwd=repo, env=env,
                                capture_output=True, text=True, errors="replace")
        if result.returncode:
            print(result.stderr, file=sys.stderr)
            raise RuntimeError(f"git {args[0]} exited {result.returncode}")
        return result.stdout.strip()

    def commit(subject, **sources):
        for module, code in sources.items():
            (repo / (module + ".py")).write_bytes(code.encode("ascii"))
        git("add", "--", "*.py")
        git("commit", "-qm", subject)
        return git("rev-parse", "HEAD")

    expected = {
        "oldest": "oldest expected=T01 actual=T01 PASS",
        "priority": "priority expected=T02 actual=T02 PASS",
        "archive": "archive expected=T01 actual=T01 PASS",
    }

    def run(stage, *names):
        if git("status", "--porcelain"):
            raise RuntimeError("Unexpected changes before " + stage)
        log(stage + " " + git("rev-parse", "HEAD"))
        test = subprocess.run([sys.executable, "-E", "-B", "-S", "check.py", *names],
                              cwd=repo, env=env, capture_output=True, text=True)
        lines = test.stdout.splitlines()
        for line in lines:
            log("  " + line)
        log("  test_exit=" + str(test.returncode))
        wanted = [expected[name] for name in names]
        if stage == "MERGED":
            wanted[0] = "oldest expected=T01 actual=T02 FAIL"
        if test.stderr:
            print(test.stderr, file=sys.stderr)
        if lines != wanted or test.returncode != int(stage == "MERGED") or test.stderr:
            raise RuntimeError("Unexpected behavior at " + stage)

    log("Python " + sys.version.split()[0] + " / " + git("--version"))
    git("init", "-q", "--template=", "-b", "main")
    for key, value in {"core.hooksPath": hooks.as_posix(), "commit.gpgSign": "false",
                       "user.name": "Workshop", "user.email": "lab@example.invalid",
                       "core.autocrlf": "false"}.items():
        git("config", "--local", key, value)
    base = commit("Start with oldest first", check=CHECK, board=BASE_BOARD, dispatch=BASE_DISPATCH)
    run("BASE", "oldest")
    git("switch", "-qc", "agent-a", base)
    a = commit("Show urgent items first", board=A_BOARD)
    run("A", "oldest", "priority")
    git("switch", "-qc", "agent-b", base)
    b = commit("Skip archived tasks by using the board", dispatch=B_DISPATCH)
    run("B", "oldest", "archive")
    git("switch", "-qc", "merged", a)
    git("merge", "--no-ff", "-qm", "Combine changes", b)
    if git("merge-base", a, b) != base or git("show", "-s", "--format=%P") != a + " " + b:
        raise RuntimeError("Unexpected merge ancestry")
    log("git_merge_exit=0")
    run("MERGED", *expected)
    git("switch", "-qc", "fixed")
    commit("Share filtering but select by arrival time", dispatch=REPAIR)
    run("FIXED", *expected)
    log("REPLAY OK")


def main():
    exe = shutil.which("git")
    if not exe:
        print("BLOCKED: Git 2.32+ required. No checks ran.", file=sys.stderr)
        return 2
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="merge-", dir=runs))
    print("cd " + (work / "repo").relative_to(ROOT).as_posix(), flush=True)
    with (work / "merge.log").open("w", encoding="utf-8") as report:
        def log(line):
            print(line, flush=True)
            print(line, file=report, flush=True)

        try:
            exercise(work, exe, log)
        except RuntimeError as err:
            log("REPLAY FAILED: " + str(err))
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        print("BLOCKED: " + str(error), file=sys.stderr)
        sys.exit(2)
