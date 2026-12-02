package proof
class Env
class Task
fun call(env: Env, task: Task, step: context(Env) Task.(Int) -> Int): Int = step(env, task, 3)
