"""Exercise the desk through the same commands the operator can send."""
import unittest

from desk import Desk


def ids(rows):
    return [row["id"] for row in rows]


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.desk = Desk()

    def act(self, action, **fields):
        revision = self.desk.state()["revision"]
        return self.desk.apply(dict(action=action, revision=revision, **fields))

    def test_dispatch_moves_earliest_not_top_to_archive(self):
        before = self.desk.state()
        self.assertEqual(ids(before["board"]), ["T02", "T01"])
        self.assertEqual(before["next"]["id"], "T01")
        after = self.act("dispatch")
        self.assertEqual(ids(after["board"]), ["T02"])
        self.assertCountEqual(ids(after["archived"]), ["T00", "T01"])
        self.assertTrue(all(row["archived"] for row in after["archived"]))
        self.assertEqual(after["next"]["id"], "T02")
        self.assertEqual(after["revision"], before["revision"] + 1)

    def test_archive_targets_one_active_task_only(self):
        result = self.act("archive", id="T02")
        self.assertEqual(ids(result["board"]), ["T01"])
        self.assertCountEqual(ids(result["archived"]), ["T00", "T02"])
        before = self.desk.state()
        for task_id in ("T02", "T99"):
            with self.subTest(task_id=task_id), self.assertRaises(ValueError):
                self.act("archive", id=task_id)
        self.assertEqual(self.desk.state(), before)

    def test_archive_all_leaves_history_and_dispatch_is_a_no_op(self):
        result = self.act("archive_all")
        self.assertEqual(result["board"], [])
        self.assertCountEqual(ids(result["archived"]), ["T00", "T01", "T02"])
        self.assertIsNone(result["next"])
        before = self.desk.state()
        self.assertEqual(self.act("dispatch")["message"], "暂无可派任务")
        self.assertEqual(self.desk.state(), before)

    def test_clear_drops_history_and_seed_restores_sample_without_rewinding(self):
        original = self.desk.state()
        empty = self.act("clear")
        self.assertEqual((empty["board"], empty["archived"], empty["next"]), ([], [], None))
        restored = self.act("seed")
        for key in ("board", "archived", "next"):
            self.assertEqual(restored[key], original[key])
        self.assertEqual(restored["revision"], original["revision"] + 2)

    def test_same_minute_keeps_insertion_order_even_if_priority_and_id_disagree(self):
        self.act("clear")
        self.act("add", id="Z-9", created="09:00", priority=1)
        both = self.act("add", id="A-1", created="09:00", priority=9)
        self.assertEqual(ids(both["board"]), ["A-1", "Z-9"])
        self.assertEqual(both["next"]["id"], "Z-9")
        self.assertEqual(self.act("dispatch")["next"]["id"], "A-1")

    def test_invalid_add_cannot_change_rows_or_revision(self):
        before = self.desk.state()
        valid = dict(id="T03", created="23:59", priority=9)
        for key, values in (
            ("id", ["T00", "T01", "lower", "7", "A" * 13, ""]),
            ("created", ["9:05", "24:00", "09:60", None]),
            ("priority", [True, 2.5, "5", 0, 10]),
        ):
            for value in values:
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ValueError):
                        self.act("add", **{**valid, key: value})
                    self.assertEqual(self.desk.state(), before)

    def test_reject_bad_envelopes_without_consuming_revision(self):
        before = self.desk.state()
        for payload in ([], {"action": "clear"}, {"action": "clear", "revision": False},
                        {"action": "unknown", "revision": 0}):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    self.desk.apply(payload)
                self.assertEqual(self.desk.state(), before)

    def test_caller_cannot_edit_the_queue_by_changing_a_snapshot(self):
        before = self.desk.state()
        snapshot = self.desk.state()
        snapshot["next"]["created"] = "00:00"
        snapshot["board"][0]["priority"] = 1
        snapshot["archived"].clear()
        self.assertEqual(self.desk.state(), before)
