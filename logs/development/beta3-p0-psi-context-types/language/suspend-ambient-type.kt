package proof
class Env
class Task
context(env: Env) suspend fun call(step: suspend context(Env) (Int) -> Int): Int = step(3)
