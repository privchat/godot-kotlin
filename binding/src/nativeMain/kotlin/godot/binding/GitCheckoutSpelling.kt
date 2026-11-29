package godot.binding

/** Compare checkout names using the platform's portable path spelling. */
internal expect fun gitCheckoutSpelling(path: String): String?
