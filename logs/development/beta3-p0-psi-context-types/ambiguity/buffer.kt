package proof
open class Env
class Left : Env()
class Right : Env()
context(_: Left, _: Right)
fun inspect(step: context(Env) (Int) -> Int): Int = step(3)
