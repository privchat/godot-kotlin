package godot.scripting

import godot.api.GLTFObjectModelProperty

/**
 * Build one glTF object-model mapping for a GLTFDocumentExtension import or export callback.
 * [configure] receives a borrowed view of the new property. Return true to offer the result.
 * Imports require node paths and exports require JSON pointers. The callback returns its
 * temporary reference after publication or rejection.
 */
class GltfObjectModelMapping(internal val configure: (GLTFObjectModelProperty) -> Boolean)
