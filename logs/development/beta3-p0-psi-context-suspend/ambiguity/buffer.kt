package proof.scoped
open class Service
class Left : Service()
class Right : Service()
context(service: Service)
suspend fun choose(value: Int): Int = value
context(first: Left, second: Right)
suspend fun inspect(): Int = choose(3)
