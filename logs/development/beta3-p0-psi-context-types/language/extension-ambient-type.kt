package proof
class Env
class Task
context(env: Env) fun call(task: Task, step: context(Env) Task.(Int) -> Int): Int = task.step(3)
