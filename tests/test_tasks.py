import pytest

from playground.tasks import TaskList


def test_remaining_skips_done_tasks():
    todo = TaskList()
    todo.add("first").done = True
    second = todo.add("second")

    assert todo.remaining() == [second]


def test_empty_title_is_rejected():
    with pytest.raises(ValueError):
        TaskList().add("   ")
