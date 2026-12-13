// The same live script instance is available through its base and leaf types.
package test.project

class CrossHeir : CrossTarget() {
    override fun kotlin_state(): String = "script=CrossHeir ${super.kotlin_state()}"

    fun kotlin_heir(): String = "heir of $label"
}