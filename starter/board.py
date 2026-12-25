from typing import NamedTuple


class Task(NamedTuple):
    id: str
    created: str
    priority: int
    archived: bool = False


def active(rows):
    raise NotImplementedError("过滤已归档工单")


def visible(rows):
    raise NotImplementedError("按看板规则返回新列表")
