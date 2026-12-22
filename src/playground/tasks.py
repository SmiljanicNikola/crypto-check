"""A tiny task list: example code to change, extend or delete."""

from dataclasses import dataclass, field


@dataclass
class Task:
    title: str
    done: bool = False


@dataclass
class TaskList:
    tasks: list[Task] = field(default_factory=list)

    def add(self, title: str) -> Task:
        title = title.strip()
        if not title:
            raise ValueError("A task needs a title")
        task = Task(title)
        self.tasks.append(task)
        return task

    def remaining(self) -> list[Task]:
        return [task for task in self.tasks if not task.done]

    def remaining2(self) -> list[Task]:
        """Alternative implementation of remaining()"""
        return list(filter(lambda task: not task.done, self.tasks))
