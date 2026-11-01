package godot.scripting

/**
 * The binding-side runtime surface a script class consumes.
 */

/**
 * Marks an exported property.
 */
@Target(AnnotationTarget.PROPERTY)
annotation class Export(val range: String = "")

/**
 * Base class of a script class.
 */
open class GodotScript {
    /** The script class name. */
    var scriptName: String = ""
        internal set

    /** The owner's engine object id. */
    var instanceId: Long = 0L
        internal set
}
