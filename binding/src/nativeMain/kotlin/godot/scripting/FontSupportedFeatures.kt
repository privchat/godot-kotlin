package godot.scripting

import godot.api.VariantType

/** Metadata returned by `TextServerExtension._font_supported_feature_list`, keyed by unsigned OpenType tags. */
class FontSupportedFeatures(features: Map<UInt, Feature>) {
    data class Feature(val type: VariantType, val hidden: Boolean, val label: String? = null)

    val features: Map<UInt, Feature> = features.toMap()
}
