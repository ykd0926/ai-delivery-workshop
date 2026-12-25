"""What the operator sees. A high priority never changes dispatch order."""
from typing import NamedTuple


class Task(NamedTuple):
    id: str
    created: str
    priority: int
    archived: bool = False


def active(rows):
    return [r for r in rows if not r.archived]


def visible(rows):
    return sorted(active(rows), key=lambda r: (-r.priority, r.created))
