package godot.scripting

import godot.api.Image

/**
 * Transfers one owning CPU Image reference from Texture2D._get_image() or TextureLayered._get_layer_data().
 * The engine takes its reference before the script relinquishes its lease. A borrowed or released Image,
 * or an Image owned by another script instance, yields no result.
 */
class TextureImageHandoff(internal val image: Image)
