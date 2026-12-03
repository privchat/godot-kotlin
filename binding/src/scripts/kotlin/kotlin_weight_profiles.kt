package test.project

import godot.api.AStar2D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.StringName

class KotlinWeightProfiles : Resource() {
    @Export(exactInt64Inspector = true)
    var weights: Map<StringName, Map<Long, Double>> =
        mapOf(StringName("默认🎮") to mapOf(9007199254740993L to 0.5))

    @Export(exactInt64Inspector = true)
    var optionalWeights: Map<StringName, Map<Long, Double?>> = mapOf()

    fun echo_weights(rows: Map<StringName, Map<Long, Double>>): Map<StringName, Map<Long, Double>> = rows
    fun echo_optional_weights(rows: Map<StringName, Map<Long, Double?>>): Map<StringName, Map<Long, Double?>> = rows

    @Export(exactInt64Inspector = true)
    var indexedWeights: Map<Long, Map<Long, Double>> = mapOf(9007199254740993L to mapOf(-9007199254740993L to 0.5))

    @Export(exactInt64Inspector = true)
    var optionalIndexedWeights: Map<Long, Map<Long, Double?>> = mapOf()

    fun echo_indexed_weights(rows: Map<Long, Map<Long, Double>>): Map<Long, Map<Long, Double>> = rows
    fun echo_optional_indexed_weights(rows: Map<Long, Map<Long, Double?>>): Map<Long, Map<Long, Double?>> = rows

    @Export(exactInt64Inspector = true)
    var textWeights: Map<String, Map<Long, Double>> = mapOf("读取:🚀" to mapOf(9007199254740993L to 0.5))

    @Export(exactInt64Inspector = true)
    var optionalTextWeights: Map<String, Map<Long, Double?>> = mapOf()

    fun echo_text_weights(rows: Map<String, Map<Long, Double>>): Map<String, Map<Long, Double>> = rows
    fun echo_optional_text_weights(rows: Map<String, Map<Long, Double?>>): Map<String, Map<Long, Double?>> = rows

    @Export(exactInt64Inspector = true)
    var indexedIntegerWeights: Map<Long, Map<Long, Int>> = mapOf(9007199254740993L to mapOf(-9007199254740993L to -2147483648))

    @Export(exactInt64Inspector = true)
    var optionalIndexedIntegerWeights: Map<Long, Map<Long, Int?>> = mapOf()

    fun echo_indexed_integer_weights(rows: Map<Long, Map<Long, Int>>): Map<Long, Map<Long, Int>> = rows
    fun echo_optional_indexed_integer_weights(rows: Map<Long, Map<Long, Int?>>): Map<Long, Map<Long, Int?>> = rows

    fun apply_weights(graph: AStar2D, name: StringName): Boolean {
        val profile = optionalWeights[name] ?: return false
        if (profile.any { (id, weight) ->
                !graph.hasPoint(id) || (weight != null && (weight < 0 || !weight.toFloat().isFinite()))
            }) return false
        for ((id, weight) in profile) {
            if (weight != null) graph.setPointWeightScale(id, weight)
        }
        return true
    }
}
