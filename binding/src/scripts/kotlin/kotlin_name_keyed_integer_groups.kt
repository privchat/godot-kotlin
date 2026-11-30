package test.project

import godot.api.Resource
import godot.scripting.Export
import godot.scripting.StringName

class KotlinNameKeyedIntegerGroups : Resource() {
    @Export(exactInt64Inspector = true) var longLongRequired: Map<StringName, Map<Long, Long>> = mapOf(StringName("默认") to mapOf(9007199254740993L to -9007199254740993L))

    fun echo_longLongRequired(input: Map<StringName, Map<Long, Long>>): Map<StringName, Map<Long, Long>> = input

    @Export(exactInt64Inspector = true) var longLongOptional: Map<StringName, Map<Long, Long?>> = mapOf()

    fun echo_longLongOptional(input: Map<StringName, Map<Long, Long?>>): Map<StringName, Map<Long, Long?>> = input

    @Export(exactInt64Inspector = true) var longULongRequired: Map<StringName, Map<Long, ULong>> = mapOf()

    fun echo_longULongRequired(input: Map<StringName, Map<Long, ULong>>): Map<StringName, Map<Long, ULong>> = input

    @Export(exactInt64Inspector = true) var longULongOptional: Map<StringName, Map<Long, ULong?>> = mapOf()

    fun echo_longULongOptional(input: Map<StringName, Map<Long, ULong?>>): Map<StringName, Map<Long, ULong?>> = input

    @Export(exactInt64Inspector = true) var ulongLongRequired: Map<StringName, Map<ULong, Long>> = mapOf()

    fun echo_ulongLongRequired(input: Map<StringName, Map<ULong, Long>>): Map<StringName, Map<ULong, Long>> = input

    @Export(exactInt64Inspector = true) var ulongLongOptional: Map<StringName, Map<ULong, Long?>> = mapOf()

    fun echo_ulongLongOptional(input: Map<StringName, Map<ULong, Long?>>): Map<StringName, Map<ULong, Long?>> = input

    @Export(exactInt64Inspector = true) var ulongULongRequired: Map<StringName, Map<ULong, ULong>> = mapOf()

    fun echo_ulongULongRequired(input: Map<StringName, Map<ULong, ULong>>): Map<StringName, Map<ULong, ULong>> = input

    @Export(exactInt64Inspector = true) var ulongULongOptional: Map<StringName, Map<ULong, ULong?>> = mapOf()

    fun echo_ulongULongOptional(input: Map<StringName, Map<ULong, ULong?>>): Map<StringName, Map<ULong, ULong?>> = input
}
