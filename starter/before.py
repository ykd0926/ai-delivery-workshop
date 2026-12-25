"""Checkpoint after splitting the board and dispatch rules."""
from board import active


def next_task(rows):
    return min(active(rows), key=lambda r: r.created)
