package proof
class Env
class Task
context(env: Env) fun call(step: (context(Env) (Int) -> Int)?): Int = if (step != null) step(3) else 0
