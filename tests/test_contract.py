"""Decide the expected IDs from the requirements, never from production helpers."""
import unittest

from board import Task, visible
from dispatch import next_task


class Rules(unittest.TestCase):
    def setUp(self):
        self.old = Task("T00", "08:50", 1, True)
        self.early = Task("T01", "09:00", 1)
        self.urgent = Task("T02", "09:05", 9)

    def test_oldest(self):
        self.assertEqual(next_task([self.early, self.urgent]), self.early)

    def test_priority(self):
        self.assertEqual(visible([self.early, self.urgent]), [self.urgent, self.early])

    def test_archive(self):
        self.assertEqual(next_task([self.old, self.early]), self.early)

    def test_all_archived(self):
        self.assertIsNone(next_task([self.old]))

    def test_empty(self):
        self.assertIsNone(next_task([]))
