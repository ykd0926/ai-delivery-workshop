"""One offline end-to-end replay on the reference code."""
import subprocess
import sys

from lab import ROOT, folder, run_python

STEPS = [
    ("suite", ["-m", "unittest", "discover", "-s", "tests", "-v"], ["Ran 18 tests", "OK"]),
    ("merge", ["labs/merge.py"], ["git_merge_exit=0", "actual=T02 FAIL", "REPLAY OK"]),
    ("boundary", ["lab.py", "replay"], ["passed=3/5", "REPLAY OK"]),
    ("matrix", ["labs/matrix.py"], ["MATRIX OK"]),
    ("handoff", ["handoff.py", "drill"], ["BLOCKED  checks=0", "FAIL  checks=5",
                                          "PASS  checks=18", "DRILL OK"]),
]


def main():
    base = folder("all")
    print("Logs:", base.relative_to(ROOT).as_posix(), flush=True)
    code = 0
    for name, args, markers in STEPS:
        try:
            result = run_python(ROOT, args)
            text = result.stdout
            status = result.returncode or int(not all(k in text for k in markers))
        except (OSError, subprocess.TimeoutExpired) as exc:
            status, text = 2, str(exc)
        (base / f"{name}.log").write_text(text, encoding="utf-8")
        if status:
            code = 1 if status == 1 or code == 1 else 2
            print(f"{name:10} CHECK {status}  see {name}.log", flush=True)
        else:
            print(f"{name:10} OK  {markers[0]}", flush=True)
    print("WORKSHOP OK" if not code else "INCOMPLETE")
    return code


if __name__ == "__main__":
    sys.exit(main())
