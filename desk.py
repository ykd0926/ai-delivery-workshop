"""One in-memory, single-day queue. Operations use optimistic concurrency."""
import re
from threading import Lock

from board import Task, visible
from dispatch import next_task

SAMPLE = (Task("T00", "08:50", 1, True), Task("T01", "09:00", 1),
          Task("T02", "09:05", 9))


class Conflict(Exception):
    """Someone else changed the queue."""


def parse_task(data):
    key, time, score = (data.get(k) for k in ("id", "created", "priority"))
    if not isinstance(key, str) or not re.fullmatch(r"[A-Z][A-Z0-9-]{0,11}", key):
        raise ValueError("编号须以大写字母开头，限 1–12 位大写字母、数字或短横线")
    if not isinstance(time, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time):
        raise ValueError("请使用同一天的 24 小时制 HH:MM")
    if type(score) is not int or not 1 <= score <= 9:
        raise ValueError("优先级须为 1 至 9 的整数")
    return Task(key, time, score)


class Desk:
    def __init__(self):
        self.rows = list(SAMPLE)
        self.revision = 0
        self.lock = Lock()

    def _snapshot(self, message):
        chosen = next_task(self.rows)
        return dict(revision=self.revision, message=message,
                    board=[r._asdict() for r in visible(self.rows)],
                    archived=[r._asdict() for r in self.rows if r.archived],
                    next=chosen._asdict() if chosen else None)

    def state(self):
        with self.lock:
            return self._snapshot("")

    def apply(self, data):
        if not isinstance(data, dict) or type(data.get("revision")) is not int:
            raise ValueError("缺少有效的 revision")
        with self.lock:
            if data["revision"] != self.revision:
                raise Conflict("队列已变化，已加载最新数据，请核对后再操作")
            action = data.get("action")
            rows = self.rows
            if action == "seed":
                rows, msg = list(SAMPLE), "已恢复三张样例工单"
            elif action == "clear":
                rows, msg = [], "已清空全部工单"
            elif action == "add":
                item = parse_task(data)
                if any(r.id == item.id for r in rows):
                    raise ValueError("这个编号已使用，请换一个编号")
                rows, msg = rows + [item], f"已添加 {item.id}"
            elif action == "archive_all":
                rows = [r._replace(archived=True) for r in rows]
                msg = "当前所有工单均已归档"
            elif action in ("dispatch", "archive"):
                if action == "dispatch":
                    chosen = next_task(rows)
                    if chosen is None:
                        return self._snapshot("暂无可派任务")
                    key, msg = chosen.id, f"已派出 {chosen.id}，并移入归档"
                else:
                    key = data.get("id")
                    if not any(r.id == key and not r.archived for r in rows):
                        raise ValueError("找不到可归档的工单")
                    msg = f"已归档 {key}"
                rows = [r._replace(archived=True) if r.id == key else r for r in rows]
            else:
                raise ValueError("未知操作")
            self.rows = rows
            self.revision += 1
            return self._snapshot(msg)
