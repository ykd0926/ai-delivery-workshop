"""Audit every ordering and archive mask of three fixed teaching tickets."""
from collections import Counter
import csv
from itertools import permutations, product
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def inputs(tasks):
    for size in range(len(tasks) + 1):
        for order in permutations(tasks, size):
            for flags in product([False, True], repeat=size):
                yield tuple(t._replace(archived=f) for t, f in zip(order, flags))


def first_active(rows, order):
    # Independently read off the published table. Do not call application logic.
    for code in order:
        for task in rows:
            if task.id == code and not task.archived:
                return task
    return None


def label(task):
    return "None" if task is None else task.id


def main():
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="matrix-", dir=runs)) / "cases.csv"
    # Do not reuse existing bytecode after a quick learner edit.
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(output.parent / "pycache")
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--app", type=Path, help="path to a trusted, checked-out application")
    options.add_argument("--work", action="store_true", help="student version")
    args = parser.parse_args()
    source = args.app.resolve() if args.app else (ROOT / "work" if args.work else ROOT)
    if not all((source / name).is_file() for name in ("board.py", "dispatch.py")):
        raise SystemExit("Missing project files. Run python lab.py start first.")
    sys.path.insert(0, str(source))
    from board import Task, active, visible
    from dispatch import next_task
    for module in ("board", "dispatch"):
        if Path(sys.modules[module].__file__).resolve() != (source / f"{module}.py").resolve():
            raise SystemExit("Unexpected module location: " + module)

    def original(rows):
        return min(active(rows), key=lambda row: row.created)

    def input_guard(rows):
        return original(rows) if rows else None

    def board_head(rows):
        board = visible(rows)
        return board[0] if board else None

    tickets = (
        Task("T00", "08:50", 1),
        Task("T01", "09:00", 1),
        Task("T02", "09:05", 9),
    )
    cases = list(inputs(tickets))
    if len(cases) != 79 or len(set(cases)) != 79:
        print("FAIL: expected 79 distinct inputs", file=sys.stderr)
        return 1
    variants = [
        ("original", original, (63, 16, 0)),
        ("input_guard", input_guard, (64, 15, 0)),
        ("board_head", board_head, (57, 0, 22)),
        ("next_task", next_task, (79, 0, 0)),
    ]
    counts = {name: Counter() for name, _, _ in variants}
    bad = []
    # A unique marker distinguishes an expected exception from a returned value.
    error = object()
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        report = csv.writer(stream)
        report.writerow(["case", "input", "expected"] + [
            column for name, _, _ in variants for column in (name, name + "_verdict")
        ])
        for index, rows in enumerate(cases, 1):
            target = first_active(rows, ("T00", "T01", "T02"))
            display = first_active(rows, ("T02", "T00", "T01"))
            # Check each faulty control's exact behavior, not just its totals.
            controls = {
                "original": target if target is not None else error,
                "input_guard": error if rows and target is None else target,
                "board_head": display,
                "next_task": target,
            }
            state = " / ".join(t.id + (" archived" if t.archived else " open") for t in rows)
            record = [index, state or "[]", label(target)]
            for name, selector, _ in variants:
                try:
                    actual = selector(list(rows))
                    value = label(actual) if type(actual) in (Task, type(None)) else "invalid"
                    status = "ok" if type(actual) is type(target) and actual == target else "wrong"
                    wanted = controls[name]
                    matches = type(actual) is type(wanted) and actual == wanted
                except Exception as exc:
                    value, status = type(exc).__name__, "error"
                    matches = controls[name] is error and type(exc) is ValueError
                counts[name][status] += 1
                record.extend([value, status])
                if not matches:
                    bad.append(f"case {index} {name}: {value}")
            report.writerow(record)

    print(output.relative_to(ROOT).as_posix())
    print("implementation    ok  error  wrong")
    for name, _, goal in variants:
        totals = tuple(counts[name][key] for key in ("ok", "error", "wrong"))
        print(f"{name:16} {totals[0]:3}  {totals[1]:5}  {totals[2]:5}")
        if totals != goal:
            bad.append(name + " unexpected totals")
    if bad:
        print("FAIL: " + "; ".join(bad[:5]) + " (see CSV)", file=sys.stderr)
        return 1
    print("MATRIX OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
