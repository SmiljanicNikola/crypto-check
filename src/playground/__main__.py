"""Entry point: runs with `python -m playground`."""

from playground.tasks import TaskList


def main() -> None:
    todo = TaskList()
    todo.add("Set up a Python project").done = True
    todo.add("Change something in tasks.py")
    todo.add("Write a test for it")

    for task in todo.tasks:
        mark = "x" if task.done else " "
        print(f"[{mark}] {task.title}")

    print(f"\n{len(todo.remaining())} left to do")


if __name__ == "__main__":
    main()
