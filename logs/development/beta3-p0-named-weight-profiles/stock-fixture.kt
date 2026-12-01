package test.project

import godot.api.Resource
import godot.scripting.Export
import godot.scripting.StringName

class KotlinWeightProfiles : Resource() {
    @Export(exactInt64Inspector = true)
    var weights: Map<StringName, Map<Long, Double>> = mapOf()

    @Export(exactInt64Inspector = true)
    var optionalWeights: Map<StringName, Map<Long, Double?>> = mapOf()

    fun echo_weights(rows: Map<StringName, Map<Long, Double>>): Map<StringName, Map<Long, Double>> = rows
    fun echo_optional_weights(rows: Map<StringName, Map<Long, Double?>>): Map<StringName, Map<Long, Double?>> = rows
}
