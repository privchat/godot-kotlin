package test.project

import godot.api.GodotError
import godot.api.ImageFormatLoader
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.NodePath
import godot.scripting.RID
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.Vector2i

class KotlinResourceLifecycle : Resource() {
    @Export(exactInt64Inspector = true) var group_string_long_ulong_nonnull: Map<String, Map<Long, ULong>> =
        mapOf("wide" to mapOf(-1L to 9223372036854775808uL))

    @Export(exactInt64Inspector = true) var group_string_long_ulong_nullable: Map<String, Map<Long, ULong?>> =
        mapOf("wide" to mapOf(-1L to 9223372036854775808uL))

    @Export(exactInt64Inspector = true) var group_string_ulong_long_nonnull: Map<String, Map<ULong, Long>> =
        mapOf("wide" to mapOf(18446744073709551615uL to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_string_ulong_long_nullable: Map<String, Map<ULong, Long?>> =
        mapOf("wide" to mapOf(18446744073709551615uL to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_long_long_ulong_nonnull: Map<Long, Map<Long, ULong>> =
        mapOf(-1L to mapOf(-1L to 9223372036854775808uL))

    @Export(exactInt64Inspector = true) var group_long_long_ulong_nullable: Map<Long, Map<Long, ULong?>> =
        mapOf(-1L to mapOf(-1L to 9223372036854775808uL))

    @Export(exactInt64Inspector = true) var group_long_ulong_long_nonnull: Map<Long, Map<ULong, Long>> =
        mapOf(-1L to mapOf(18446744073709551615uL to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_long_ulong_long_nullable: Map<Long, Map<ULong, Long?>> =
        mapOf(-1L to mapOf(18446744073709551615uL to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_ulong_long_long_nonnull: Map<ULong, Map<Long, Long>> =
        mapOf(18446744073709551615uL to mapOf(-1L to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_ulong_long_long_nullable: Map<ULong, Map<Long, Long?>> =
        mapOf(18446744073709551615uL to mapOf(-1L to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_ulong_long_ulong_nonnull: Map<ULong, Map<Long, ULong>> =
        mapOf(18446744073709551615uL to mapOf(-1L to 9223372036854775808uL))

    @Export(exactInt64Inspector = true) var group_ulong_long_ulong_nullable: Map<ULong, Map<Long, ULong?>> =
        mapOf(18446744073709551615uL to mapOf(-1L to 9223372036854775808uL))

    @Export(exactInt64Inspector = true) var group_ulong_ulong_long_nonnull: Map<ULong, Map<ULong, Long>> =
        mapOf(18446744073709551615uL to mapOf(18446744073709551615uL to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var group_ulong_ulong_long_nullable: Map<ULong, Map<ULong, Long?>> =
        mapOf(18446744073709551615uL to mapOf(18446744073709551615uL to -9223372036854775807L))

    @Export(exactInt64Inspector = true) var exactIndexedUnsignedGroups: Map<Long, Map<ULong, ULong>> =
        mapOf(9007199254740993L to mapOf(18446744073709551615uL to 9223372036854775808uL, 0uL to 0uL), 0L to mapOf())

    @Export(exactInt64Inspector = true) var exactIndexedNullableUnsignedGroups: Map<Long, Map<ULong, ULong?>> =
        mapOf(9007199254740993L to mapOf(18446744073709551615uL to 9223372036854775808uL, 0uL to null), 0L to mapOf())

    @Export(exactInt64Inspector = true) var exactUnsignedKeyGroups: Map<ULong, Map<ULong, ULong>> =
        mapOf(18446744073709551615uL to mapOf(18446744073709551615uL to 9223372036854775808uL, 0uL to 0uL), 0uL to mapOf())

    @Export(exactInt64Inspector = true) var exactNullableUnsignedKeyGroups: Map<ULong, Map<ULong, ULong?>> =
        mapOf(18446744073709551615uL to mapOf(18446744073709551615uL to 9223372036854775808uL, 0uL to null), 0uL to mapOf())

    @Export(exactInt64Inspector = true) var exactUnsignedGroups: Map<String, Map<ULong, ULong>> =
        mapOf("wide" to mapOf(18446744073709551615uL to 9223372036854775808uL, 0uL to 0uL), "empty" to mapOf())

    @Export(exactInt64Inspector = true) var exactNullableUnsignedGroups: Map<String, Map<ULong, ULong?>> =
        mapOf("wide" to mapOf(18446744073709551615uL to 9223372036854775808uL, 0uL to null), "empty" to mapOf())

    @Export(exactInt64Inspector = true) var exactNamedIntegerGroups: Map<String, Map<Long, Long>> =
        mapOf("wide" to mapOf(9007199254740993L to -9223372036854775807L, -7L to 0L), "empty" to mapOf())
    @Export(exactInt64Inspector = true) var exactIndexedNullableIntegerGroups: Map<Long, Map<Long, Long?>> =
        mapOf(9007199254740993L to mapOf(9007199254740993L to -9223372036854775807L, -7L to null), 0L to mapOf())
    @Export(exactInt64Inspector = true) var exactIndexedIntegerGroups: Map<Long, Map<Long, Long>> =
        mapOf(9007199254740993L to mapOf(9007199254740993L to -9223372036854775807L, -7L to 0L), 0L to mapOf())
    @Export(exactInt64Inspector = true) var exactIntegerGroups: Map<String, Map<Long, Long?>> =
        mapOf("wide" to mapOf(9007199254740993L to -9223372036854775807L, -7L to null), "empty" to mapOf())

    @Export var loadError: GodotError = GodotError.ERR_BUSY
    @Export var imageFlags: ImageFormatLoader.LoaderFlags = ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR
    @Export var loadErrors: List<GodotError> = listOf()
    @Export var imageFlagSets: Map<String, ImageFormatLoader.LoaderFlags> = mapOf()
    @Export var preferredErrors: List<GodotError> = listOf(GodotError.ERR_BUSY, godot.api.GodotError.ERR_UNAVAILABLE)
    @Export var importMasks: List<ImageFormatLoader.LoaderFlags> = listOf(
        ImageFormatLoader.LoaderFlags.FORCE_LINEAR or godot.api.ImageFormatLoader.LoaderFlags.CONVERT_COLORS,
        ImageFormatLoader.LoaderFlags.FORCE_LINEAR,
    )
    @Export var importFlags: Map<String, ImageFormatLoader.LoaderFlags> = mapOf(
        "disk" to (ImageFormatLoader.LoaderFlags.FORCE_LINEAR or ImageFormatLoader.LoaderFlags.CONVERT_COLORS),
        "editor" to ImageFormatLoader.LoaderFlags.CONVERT_COLORS,
    )
    @Export var indexedFlags: Map<Long, ImageFormatLoader.LoaderFlags> = mapOf(
        -7L to (ImageFormatLoader.LoaderFlags.FORCE_LINEAR or ImageFormatLoader.LoaderFlags.CONVERT_COLORS),
        0L to ImageFormatLoader.LoaderFlags.CONVERT_COLORS,
    )
    @Export var indexedErrors: Map<Long, GodotError> = mapOf()
    @Export var nullableIndexedFlags: Map<Long, ImageFormatLoader.LoaderFlags?> = mapOf(
        -7L to null,
        0L to (ImageFormatLoader.LoaderFlags.FORCE_LINEAR or ImageFormatLoader.LoaderFlags.CONVERT_COLORS),
    )
    @Export var nullableIndexedErrors: Map<Long, GodotError?> = mapOf()
    @Export var nullableNamedFlags: Map<String, ImageFormatLoader.LoaderFlags?> = mapOf(
        "unset" to null,
        "ready" to (ImageFormatLoader.LoaderFlags.FORCE_LINEAR or ImageFormatLoader.LoaderFlags.CONVERT_COLORS),
    )
    @Export var nullableNamedErrors: Map<String, GodotError?> = mapOf()
    @Export var nullableFlagList: List<ImageFormatLoader.LoaderFlags?> = listOf(
        null,
        ImageFormatLoader.LoaderFlags.FORCE_LINEAR or ImageFormatLoader.LoaderFlags.CONVERT_COLORS,
        null,
    )
    @Export(exactInt64Inspector = true) var exactEnumList: List<GodotError?> = listOf(null, GodotError.ERR_BUSY)
    @Export(exactInt64Inspector = true) var exactFlagList: List<ImageFormatLoader.LoaderFlags?> =
        listOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR, null)
    @Export(exactInt64Inspector = true) var exactEnumMap: Map<String, GodotError?> =
        mapOf("known" to GodotError.ERR_BUSY, "unset" to null)
    @Export(exactInt64Inspector = true) var exactFlagMap: Map<String, ImageFormatLoader.LoaderFlags?> =
        mapOf("known" to (ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR),
            "unset" to null)
    @Export(exactInt64Inspector = true) var exactEnumKeyMap: Map<Long, GodotError?> =
        mapOf(0L to GodotError.ERR_BUSY, 9007199254740992L to null)
    @Export(exactInt64Inspector = true) var exactFlagKeyMap: Map<Long, ImageFormatLoader.LoaderFlags?> =
        mapOf(0L to (ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR),
            9007199254740992L to null)
    @Export(exactInt64Inspector = true) var errorKeyedLongs: Map<GodotError, Long> =
        mapOf(GodotError.ERR_BUSY to 9007199254740993L)
    @Export(exactInt64Inspector = true) var errorKeyedOptionalLongs: Map<GodotError, Long?> =
        mapOf(GodotError.ERR_UNAVAILABLE to null, GodotError.ERR_BUSY to -1L)
    @Export(exactInt64Inspector = true) var errorKeyedErrors: Map<GodotError, GodotError> =
        mapOf(GodotError.ERR_BUSY to GodotError.ERR_UNAVAILABLE)
    @Export(exactInt64Inspector = true) var errorKeyedFlags: Map<GodotError, ImageFormatLoader.LoaderFlags?> =
        mapOf(GodotError.ERR_UNAVAILABLE to null, GodotError.ERR_BUSY to ImageFormatLoader.LoaderFlags.CONVERT_COLORS)
    @Export(exactInt64Inspector = true) var flagKeyedLongs: Map<ImageFormatLoader.LoaderFlags, Long?> =
        mapOf((ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR) to 9007199254740993L)
    @Export(exactInt64Inspector = true) var errorKeyedLongRows: Map<GodotError, List<Long>> =
        mapOf(GodotError.ERR_BUSY to listOf(-17L, 9223372036854775807L), GodotError.OK to listOf())
    @Export(exactInt64Inspector = true) var flagKeyedErrorRows: Map<ImageFormatLoader.LoaderFlags, List<GodotError?>> = mapOf(
        (ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR) to
            listOf(GodotError.ERR_BUSY, null),
        ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(),
    )
    @Export(exactInt64Inspector = true) var exactNonnullIntegerKeyMap: Map<Long, Long> =
        mapOf(9007199254740992L to 9007199254740993L, 0L to -1L)
    @Export(exactInt64Inspector = true) var exactNonnullEnumKeyMap: Map<Long, GodotError> =
        mapOf(0L to GodotError.ERR_BUSY)
    @Export(exactInt64Inspector = true) var exactNonnullIntegerList: List<Long> =
        listOf(9007199254740992L, 9007199254740993L)
    @Export(exactInt64Inspector = true) var exactNonnullEnumList: List<GodotError> =
        listOf(GodotError.ERR_BUSY)
    @Export(exactInt64Inspector = true) var exactNonnullIntegerStringMap: Map<String, Long> = mapOf()
    @Export(exactInt64Inspector = true) var exactNonnullEnumStringMap: Map<String, GodotError> =
        mapOf("known" to GodotError.ERR_BUSY)
    @Export var nullableErrorList: List<GodotError?> = listOf()
    @Export(exactInt64Inspector = true) var exactIntegerList: List<Long?> = listOf(9007199254740992L, null)
    @Export(exactInt64Inspector = true) var exactIntegerMap: Map<String, Long?> =
        mapOf("wide" to 9007199254740992L, "unset" to null)
    @Export(exactInt64Inspector = true) var exactIntegerKeyMap: Map<Long, Long?> =
        mapOf(9007199254740992L to 9007199254740993L, 0L to null)
    @Export var optionalLongs: List<Long?> = listOf(null, -13L, 0L)
    @Export var optionalNamedLongs: Map<String, Long?> = mapOf("missing" to null, "value" to -13L)
    @Export var optionalIndexedLongs: Map<Long, Long?> = mapOf()
    @Export var optionalDoubles: List<Double?> = listOf(null, -1.25, 2.5e-4)
    @Export var optionalNamedDoubles: Map<String, Double?> = mapOf("unset" to null, "half" to 0.5)
    @Export var optionalEmptyDoubles: Map<String, Double?> = mapOf()
    @Export var optionalIndexedDoubles: Map<Long, Double?> = mapOf(-7L to null, 0L to 1.25e-3)
    @Export var optionalEmptyIndexedDoubles: Map<Long, Double?> = mapOf()
    @Export var optionalBooleans: List<Boolean?> = listOf(null, false, true)
    @Export var optionalNamedBooleans: Map<String, Boolean?> = mapOf("unset" to null, "off" to false)
    @Export var optionalIndexedBooleans: Map<Long, Boolean?> = mapOf()
    @Export var optionalStrings: List<String?> = listOf(null, "", "猫\n🎮")
    @Export var optionalNamedStrings: Map<String, String?> = mapOf("unset" to null, "empty" to "")
    @Export var optionalIndexedStrings: Map<Long, String?> = mapOf()
    @Export var optionalStringNames: List<StringName?> = listOf(null, StringName(""), StringName("猫🎮"))
    @Export var optionalNodePaths: List<NodePath?> = listOf(null, NodePath(""), NodePath("/猫/🎮:属性"))
    @Export var optionalVector2s: List<Vector2?> = listOf(null, Vector2(0.0, 0.0), Vector2(-1.25, 2.5))
    @Export var optionalVector2is: List<Vector2i?> = listOf(null, Vector2i(0, 0), Vector2i(-2147483648, 2147483647))
    @Export var optionalNamedNodePaths: Map<String, NodePath?> = mapOf("unset" to null, "empty" to NodePath(""))
    @Export var optionalNamedVector2s: Map<String, Vector2?> = mapOf("unset" to null, "empty" to Vector2(0.0, 0.0))
    @Export var optionalNamedVector2is: Map<String, Vector2i?> = mapOf("unset" to null, "empty" to Vector2i(0, 0))
    @Export var optionalIndexedNodePaths: Map<Long, NodePath?> = mapOf()
    @Export var optionalIndexedVector2s: Map<Long, Vector2?> = mapOf()
    @Export var optionalIndexedVector2is: Map<Long, Vector2i?> = mapOf()
    @Export(valueRowsInspector = true) var booleanRowStorage: List<List<Boolean>> = listOf(listOf(true, false), listOf())
    @Export(valueRowsInspector = true) var packedStringRowStorage: List<List<String>> = listOf(listOf("行🎮", ""), listOf())
    @Export var longRowStorage: List<List<Long>> = listOf(listOf(-17L, 9223372036854775807L), listOf())
    @Export(exactInt64Inspector = true) var editableLongRows: List<List<Long>> = listOf(listOf(-17L, 9223372036854775807L), listOf())
    @Export(exactInt64Inspector = true) var exactIntegerRows: List<List<Long?>> =
        listOf(listOf(9007199254740992L, null), listOf(), listOf(null))
    @Export(exactInt64Inspector = true) var exactEnumRows: List<List<GodotError?>> =
        listOf(listOf(GodotError.ERR_BUSY, null), listOf(), listOf(null))
    @Export(exactInt64Inspector = true) var exactFlagRows: List<List<ImageFormatLoader.LoaderFlags?>> =
        listOf(listOf((ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR), null), listOf(), listOf(null))
    @Export(exactInt64Inspector = true) var editableNonnullEnumRows: List<List<GodotError>> =
        listOf(listOf(GodotError.ERR_BUSY), listOf())
    @Export var emptyNonnullEnumRows: List<List<GodotError>> = listOf()
    @Export var emptyEnumRows: List<List<GodotError?>> = listOf()
    @Export var nullableLongRowStorage: List<List<Long?>> = listOf(listOf(-17L, null, 9223372036854775807L), listOf())
    @Export(valueRowsInspector = true) var editableBooleanRows: List<List<Boolean?>> = listOf(listOf(true, null, false), listOf())
    @Export(valueRowsInspector = true) var editableStringRows: List<List<String?>> = listOf(listOf("行🎮", null, ""), listOf())
    @Export var nullableStringRowStorage: List<List<String?>> = listOf(listOf("行🎮", null, ""), listOf())
    @Export var nullableBooleanRowStorage: List<List<Boolean?>> = listOf(listOf(true, null, false), listOf())
    @Export var namedErrorRows: Map<String, List<GodotError?>> =
        mapOf("行🎮" to listOf(GodotError.ERR_BUSY, null), "" to listOf())
    @Export(exactInt64Inspector = true) var editableNamedErrorRowMap: Map<String, List<GodotError?>> =
        mapOf("行🎮" to listOf(GodotError.ERR_BUSY, null), "" to listOf())
    @Export var indexedFlagRows: Map<Long, List<ImageFormatLoader.LoaderFlags?>> =
        mapOf(9007199254740993L to listOf((ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR), null), 0L to listOf())
    @Export(exactInt64Inspector = true) var editableIndexedFlagRowMap: Map<Long, List<ImageFormatLoader.LoaderFlags?>> =
        mapOf(9007199254740993L to listOf((ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR), null), 0L to listOf())
    @Export(exactInt64Inspector = true) var editableNamedNonnullErrorRowMap: Map<String, List<GodotError>> =
        mapOf("行🎮" to listOf(GodotError.ERR_BUSY), "" to listOf())
    @Export(exactInt64Inspector = true) var editableIndexedNonnullFlagRowMap: Map<Long, List<ImageFormatLoader.LoaderFlags>> =
        mapOf(9007199254740993L to listOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS or ImageFormatLoader.LoaderFlags.FORCE_LINEAR), 0L to listOf())
    @Export var emptyNamedNonnullErrorRowMap: Map<String, List<GodotError>> = mapOf()
    @Export var emptyIndexedNonnullFlagRowMap: Map<Long, List<ImageFormatLoader.LoaderFlags>> = mapOf()
    @Export var emptyNamedErrorRows: Map<String, List<GodotError?>> = mapOf()
    @Export var emptyIndexedFlagRows: Map<Long, List<ImageFormatLoader.LoaderFlags?>> = mapOf()
    @Export(exactInt64Inspector = true) var int32KeyLongRows: Map<Int, List<Long>> =
        mapOf(-2147483648 to listOf(9007199254740993L, -9223372036854775807L), 2147483647 to listOf())
    @Export(valueRowsInspector = true) var int32KeyTextRows: Map<Int, List<String?>> =
        mapOf(-2147483648 to listOf("雪", null, ""), 2147483647 to listOf())
    @Export(valueRowsInspector = true) var int32KeyUInt8Rows: Map<Int, List<UByte>> =
        mapOf(-2147483648 to listOf(0u, 255u), 2147483647 to listOf())
    @Export(exactInt64Inspector = true) var int32KeyEnumRows: Map<Int, List<GodotError?>> =
        mapOf(-2147483648 to listOf(GodotError.ERR_BUSY, null), 2147483647 to listOf())
    @Export(exactInt64Inspector = true) var uint32KeyLongRows: Map<UInt, List<Long>> =
        mapOf(2147483648u to listOf(9007199254740993L, -9223372036854775807L), 4294967295u to listOf())
    @Export(valueRowsInspector = true) var uint32KeyTextRows: Map<UInt, List<String?>> =
        mapOf(2147483648u to listOf("雪", null, ""), 4294967295u to listOf())
    @Export(valueRowsInspector = true) var uint32KeyUInt8Rows: Map<UInt, List<UByte>> =
        mapOf(2147483648u to listOf(0u, 255u), 4294967295u to listOf())
    @Export(exactInt64Inspector = true) var uint32KeyEnumRows: Map<UInt, List<GodotError?>> =
        mapOf(2147483648u to listOf(GodotError.ERR_BUSY, null), 4294967295u to listOf())
    @Export(valueRowsInspector = true) var editableNamedInt32Rows: Map<String, List<Int>> =
        mapOf("row" to listOf(-2147483648, 2147483647), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableInt32Rows: Map<String, List<Int?>> =
        mapOf("row" to listOf(-2147483648, null, 2147483647), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedInt32Rows: Map<Long, List<Int>> =
        mapOf(9007199254740993L to listOf(-2147483648, 2147483647), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableInt32Rows: Map<Long, List<Int?>> =
        mapOf(9007199254740993L to listOf(-2147483648, null, 2147483647), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumInt32Rows: Map<GodotError, List<Int>> =
        mapOf(GodotError.ERR_BUSY to listOf(-2147483648, 2147483647), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableInt32Rows: Map<GodotError, List<Int?>> =
        mapOf(GodotError.ERR_BUSY to listOf(-2147483648, null, 2147483647), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsInt32Rows: Map<ImageFormatLoader.LoaderFlags, List<Int>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(-2147483648, 2147483647), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableInt32Rows: Map<ImageFormatLoader.LoaderFlags, List<Int?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(-2147483648, null, 2147483647), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableNamedUInt32Rows: Map<String, List<UInt>> =
        mapOf("row" to listOf(0u, 4294967295u), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableUInt32Rows: Map<String, List<UInt?>> =
        mapOf("row" to listOf(0u, null, 4294967295u), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedUInt32Rows: Map<Long, List<UInt>> =
        mapOf(9007199254740993L to listOf(0u, 4294967295u), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableUInt32Rows: Map<Long, List<UInt?>> =
        mapOf(9007199254740993L to listOf(0u, null, 4294967295u), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumUInt32Rows: Map<GodotError, List<UInt>> =
        mapOf(GodotError.ERR_BUSY to listOf(0u, 4294967295u), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableUInt32Rows: Map<GodotError, List<UInt?>> =
        mapOf(GodotError.ERR_BUSY to listOf(0u, null, 4294967295u), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsUInt32Rows: Map<ImageFormatLoader.LoaderFlags, List<UInt>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0u, 4294967295u), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableUInt32Rows: Map<ImageFormatLoader.LoaderFlags, List<UInt?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0u, null, 4294967295u), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableNamedInt16Rows: Map<String, List<Short>> =
        mapOf("row" to listOf(-32768, 32767), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableInt16Rows: Map<String, List<Short?>> =
        mapOf("row" to listOf(-32768, null, 32767), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedInt16Rows: Map<Long, List<Short>> =
        mapOf(9007199254740993L to listOf(-32768, 32767), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableInt16Rows: Map<Long, List<Short?>> =
        mapOf(9007199254740993L to listOf(-32768, null, 32767), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumInt16Rows: Map<GodotError, List<Short>> =
        mapOf(GodotError.ERR_BUSY to listOf(-32768, 32767), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableInt16Rows: Map<GodotError, List<Short?>> =
        mapOf(GodotError.ERR_BUSY to listOf(-32768, null, 32767), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsInt16Rows: Map<ImageFormatLoader.LoaderFlags, List<Short>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(-32768, 32767), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableInt16Rows: Map<ImageFormatLoader.LoaderFlags, List<Short?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(-32768, null, 32767), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableNamedUInt16Rows: Map<String, List<UShort>> =
        mapOf("row" to listOf(0u, 65535u), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableUInt16Rows: Map<String, List<UShort?>> =
        mapOf("row" to listOf(0u, null, 65535u), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedUInt16Rows: Map<Long, List<UShort>> =
        mapOf(9007199254740993L to listOf(0u, 65535u), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableUInt16Rows: Map<Long, List<UShort?>> =
        mapOf(9007199254740993L to listOf(0u, null, 65535u), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumUInt16Rows: Map<GodotError, List<UShort>> =
        mapOf(GodotError.ERR_BUSY to listOf(0u, 65535u), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableUInt16Rows: Map<GodotError, List<UShort?>> =
        mapOf(GodotError.ERR_BUSY to listOf(0u, null, 65535u), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsUInt16Rows: Map<ImageFormatLoader.LoaderFlags, List<UShort>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0u, 65535u), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableUInt16Rows: Map<ImageFormatLoader.LoaderFlags, List<UShort?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0u, null, 65535u), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableNamedInt8Rows: Map<String, List<Byte>> =
        mapOf("row" to listOf(-128, 127), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableInt8Rows: Map<String, List<Byte?>> =
        mapOf("row" to listOf(-128, null, 127), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedInt8Rows: Map<Long, List<Byte>> =
        mapOf(9007199254740993L to listOf(-128, 127), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableInt8Rows: Map<Long, List<Byte?>> =
        mapOf(9007199254740993L to listOf(-128, null, 127), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumInt8Rows: Map<GodotError, List<Byte>> =
        mapOf(GodotError.ERR_BUSY to listOf(-128, 127), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableInt8Rows: Map<GodotError, List<Byte?>> =
        mapOf(GodotError.ERR_BUSY to listOf(-128, null, 127), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsInt8Rows: Map<ImageFormatLoader.LoaderFlags, List<Byte>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(-128, 127), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableInt8Rows: Map<ImageFormatLoader.LoaderFlags, List<Byte?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(-128, null, 127), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableNamedUInt8Rows: Map<String, List<UByte>> =
        mapOf("row" to listOf(0u, 255u), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableUInt8Rows: Map<String, List<UByte?>> =
        mapOf("row" to listOf(0u, null, 255u), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedUInt8Rows: Map<Long, List<UByte>> =
        mapOf(9007199254740993L to listOf(0u, 255u), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableUInt8Rows: Map<Long, List<UByte?>> =
        mapOf(9007199254740993L to listOf(0u, null, 255u), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumUInt8Rows: Map<GodotError, List<UByte>> =
        mapOf(GodotError.ERR_BUSY to listOf(0u, 255u), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableUInt8Rows: Map<GodotError, List<UByte?>> =
        mapOf(GodotError.ERR_BUSY to listOf(0u, null, 255u), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsUInt8Rows: Map<ImageFormatLoader.LoaderFlags, List<UByte>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0u, 255u), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableUInt8Rows: Map<ImageFormatLoader.LoaderFlags, List<UByte?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(0u, null, 255u), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableNamedStringRowMap: Map<String, List<String>> =
        mapOf("行🎮" to listOf("é", "☃"), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedNullableStringRowMap: Map<String, List<String?>> =
        mapOf("行🎮" to listOf("é", null, "☃"), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedStringRowMap: Map<Long, List<String>> =
        mapOf(9007199254740993L to listOf("é", "☃"), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNullableStringRowMap: Map<Long, List<String?>> =
        mapOf(9007199254740993L to listOf("é", null, "☃"), 0L to listOf())
    @Export(valueRowsInspector = true) var editableEnumStringRowMap: Map<GodotError, List<String>> =
        mapOf(GodotError.ERR_BUSY to listOf("é", "☃"), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableEnumNullableStringRowMap: Map<GodotError, List<String?>> =
        mapOf(GodotError.ERR_BUSY to listOf("é", null, "☃"), GodotError.OK to listOf())
    @Export(valueRowsInspector = true) var editableFlagsStringRowMap: Map<ImageFormatLoader.LoaderFlags, List<String>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf("é", "☃"), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export(valueRowsInspector = true) var editableFlagsNullableStringRowMap: Map<ImageFormatLoader.LoaderFlags, List<String?>> =
        mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf("é", null, "☃"), ImageFormatLoader.LoaderFlags.FORCE_LINEAR to listOf())
    @Export var storedStringRowMap: Map<String, List<String?>> = mapOf()
    @Export var namedBooleanRows: Map<String, List<Boolean>> = mapOf("行🎮" to listOf(true, false), "" to listOf())
    @Export var namedNullableBooleanRows: Map<String, List<Boolean?>> = mapOf("行🎮" to listOf(true, null, false), "" to listOf())
    @Export var indexedBooleanRows: Map<Long, List<Boolean>> = mapOf(9007199254740993L to listOf(true, false), 0L to listOf())
    @Export var indexedNullableBooleanRows: Map<Long, List<Boolean?>> = mapOf(9007199254740993L to listOf(true, null, false), 0L to listOf())
    @Export(valueRowsInspector = true) var editableNamedNonnullBooleanRowMap: Map<String, List<Boolean>> = mapOf("行🎮" to listOf(true, false), "" to listOf())
    @Export(valueRowsInspector = true) var editableNamedBooleanRowMap: Map<String, List<Boolean?>> = mapOf("行🎮" to listOf(true, null, false), "" to listOf())
    @Export(valueRowsInspector = true) var editableIndexedNonnullBooleanRowMap: Map<Long, List<Boolean>> = mapOf(9007199254740993L to listOf(true, false), 0L to listOf())
    @Export(valueRowsInspector = true) var editableIndexedBooleanRowMap: Map<Long, List<Boolean?>> = mapOf(9007199254740993L to listOf(true, null, false), 0L to listOf())
    @Export var namedLongRowStorage: Map<String, List<Long>> = mapOf("行🎮" to listOf(-17L, 9223372036854775807L), "" to listOf())
    @Export(exactInt64Inspector = true) var editableNamedNonnullLongRowMap: Map<String, List<Long>> = mapOf("行🎮" to listOf(-17L, 9223372036854775807L), "" to listOf())
    @Export var namedNullableLongRowStorage: Map<String, List<Long?>> = mapOf("行🎮" to listOf(-17L, null, 9223372036854775807L), "" to listOf())
    @Export(exactInt64Inspector = true) var editableNamedLongRowMap: Map<String, List<Long?>> = mapOf("行🎮" to listOf(-17L, null, 9223372036854775807L), "" to listOf())
    @Export var indexedLongRowStorage: Map<Long, List<Long>> = mapOf(-17L to listOf(-17L, 9223372036854775807L), 0L to listOf())
    @Export(exactInt64Inspector = true) var editableIndexedNonnullLongRowMap: Map<Long, List<Long>> = mapOf(-17L to listOf(-17L, 9223372036854775807L), 0L to listOf())
    @Export var indexedNullableLongRowStorage: Map<Long, List<Long?>> = mapOf(-17L to listOf(-17L, null, 9223372036854775807L), 0L to listOf())
    @Export(exactInt64Inspector = true) var editableIndexedLongRowMap: Map<Long, List<Long?>> = mapOf(-17L to listOf(-17L, null, 9223372036854775807L), 0L to listOf())
    @Export var optionalNamedStringNames: Map<String, StringName?> = mapOf("unset" to null, "empty" to StringName(""))
    @Export var optionalIndexedStringNames: Map<Long, StringName?> = mapOf()
    @Export var optionalInts: List<Int?> = listOf(null, -2147483648, 2147483647)
    @Export var optionalNamedInts: Map<String, Int?> = mapOf("unset" to null, "max" to 2147483647)
    @Export var optionalIndexedInts: Map<Long, Int?> = mapOf()
    @Export var optionalShorts: List<Short?> = listOf(null, -32768, 32767)
    @Export var optionalNamedShorts: Map<String, Short?> = mapOf("unset" to null, "max" to 32767)
    @Export var optionalIndexedShorts: Map<Long, Short?> = mapOf()
    @Export var optionalBytes: List<Byte?> = listOf(null, -128, 127)
    @Export var optionalNamedBytes: Map<String, Byte?> = mapOf("unset" to null, "max" to 127)
    @Export var optionalIndexedBytes: Map<Long, Byte?> = mapOf()
    @Export var optionalUBytes: List<UByte?> = listOf(null, 0u, 255u)
    @Export var optionalNamedUBytes: Map<String, UByte?> = mapOf("unset" to null, "max" to 255u)
    @Export var optionalIndexedUBytes: Map<Long, UByte?> = mapOf()
    @Export var optionalUShorts: List<UShort?> = listOf(null, 0u, 65535u)
    @Export var optionalNamedUShorts: Map<String, UShort?> = mapOf("unset" to null, "max" to 65535u)
    @Export var optionalIndexedUShorts: Map<Long, UShort?> = mapOf()
    @Export var optionalUInts: List<UInt?> = listOf(null, 0u, 4294967295u)
    @Export var optionalNamedUInts: Map<String, UInt?> = mapOf("unset" to null, "max" to 4294967295u)
    @Export var optionalIndexedUInts: Map<Long, UInt?> = mapOf()

    fun kotlin_nullable_ubytes(values: List<UByte?>): List<UByte?> = values.reversed()

    fun kotlin_nullable_ubyte_names(values: Map<String, UByte?>): Map<String, UByte?> = values

    fun kotlin_nullable_ubyte_indices(values: Map<Long, UByte?>): Map<Long, UByte?> = values

    fun kotlin_nullable_ushorts(values: List<UShort?>): List<UShort?> = values.reversed()

    fun kotlin_nullable_ushort_names(values: Map<String, UShort?>): Map<String, UShort?> = values

    fun kotlin_nullable_ushort_indices(values: Map<Long, UShort?>): Map<Long, UShort?> = values

    fun kotlin_nullable_uints(values: List<UInt?>): List<UInt?> = values.reversed()

    fun kotlin_nullable_uint_names(values: Map<String, UInt?>): Map<String, UInt?> = values

    fun kotlin_nullable_uint_indices(values: Map<Long, UInt?>): Map<Long, UInt?> = values

    fun kotlin_nullable_shorts(values: List<Short?>): List<Short?> = values.reversed()

    fun kotlin_nullable_short_names(values: Map<String, Short?>): Map<String, Short?> = values

    fun kotlin_nullable_short_indices(values: Map<Long, Short?>): Map<Long, Short?> = values

    fun kotlin_nullable_bytes(values: List<Byte?>): List<Byte?> = values.reversed()

    fun kotlin_nullable_byte_names(values: Map<String, Byte?>): Map<String, Byte?> = values

    fun kotlin_nullable_byte_indices(values: Map<Long, Byte?>): Map<Long, Byte?> = values

    fun kotlin_nullable_ints(values: List<Int?>): List<Int?> = values.reversed()

    fun kotlin_nullable_int_names(values: Map<String, Int?>): Map<String, Int?> = values

    fun kotlin_nullable_int_indices(values: Map<Long, Int?>): Map<Long, Int?> = values

    fun kotlin_nullable_string_names_list(values: List<StringName?>): List<StringName?> = values.reversed()

    fun kotlin_nullable_string_name_values(values: Map<String, StringName?>): Map<String, StringName?> = values

    fun kotlin_nullable_string_name_indices(values: Map<Long, StringName?>): Map<Long, StringName?> = values

    fun kotlin_nullable_node_paths(values: List<NodePath?>): List<NodePath?> = values.reversed()

    fun kotlin_nullable_node_path_names(values: Map<String, NodePath?>): Map<String, NodePath?> = values

    fun kotlin_nullable_node_path_indices(values: Map<Long, NodePath?>): Map<Long, NodePath?> = values

    fun kotlin_nullable_vector2s(values: List<Vector2?>): List<Vector2?> = values.reversed()

    fun kotlin_nullable_vector2_names(values: Map<String, Vector2?>): Map<String, Vector2?> = values

    fun kotlin_nullable_vector2_indices(values: Map<Long, Vector2?>): Map<Long, Vector2?> = values

    fun kotlin_nullable_vector2is(values: List<Vector2i?>): List<Vector2i?> = values.reversed()

    fun kotlin_nullable_vector2i_names(values: Map<String, Vector2i?>): Map<String, Vector2i?> = values

    fun kotlin_nullable_vector2i_indices(values: Map<Long, Vector2i?>): Map<Long, Vector2i?> = values

    fun kotlin_long_rows(rows: List<List<Long>>): List<List<Long>> = rows.asReversed()

    fun kotlin_oversized_long_rows(): List<List<Long>> = listOf(List(257) { 0L })

    fun kotlin_nullable_long_rows(rows: List<List<Long?>>): List<List<Long?>> = rows.asReversed()

    fun kotlin_oversized_nullable_long_rows(): List<List<Long?>> = List(257) { listOf(null) }

    fun kotlin_boolean_rows(rows: List<List<Boolean>>): List<List<Boolean>> = rows.asReversed()
    fun kotlin_packed_string_rows(rows: List<List<String>>): List<List<String>> = rows.asReversed()

    fun kotlin_nullable_string_rows(rows: List<List<String?>>): List<List<String?>> = rows.asReversed()

    fun kotlin_oversized_nullable_string_rows(): List<List<String?>> = List(257) { listOf(null) }

    fun kotlin_nullable_boolean_rows(rows: List<List<Boolean?>>): List<List<Boolean?>> = rows.asReversed()

    fun kotlin_oversized_nullable_boolean_rows(): List<List<Boolean?>> = List(257) { listOf(null) }

    fun kotlin_int32_key_long_rows(rows: Map<Int, List<Long>>): Map<Int, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int32_key_text_rows(rows: Map<Int, List<String?>>): Map<Int, List<String?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int32_key_uint8_rows(rows: Map<Int, List<UByte>>): Map<Int, List<UByte>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_int32_key_enum_rows(rows: Map<Int, List<GodotError?>>): Map<Int, List<GodotError?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint32_key_long_rows(rows: Map<UInt, List<Long>>): Map<UInt, List<Long>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint32_key_text_rows(rows: Map<UInt, List<String?>>): Map<UInt, List<String?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint32_key_uint8_rows(rows: Map<UInt, List<UByte>>): Map<UInt, List<UByte>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_uint32_key_enum_rows(rows: Map<UInt, List<GodotError?>>): Map<UInt, List<GodotError?>> =
        rows.mapValues { (_, row) -> row.reversed() }

    fun kotlin_named_int32_rows(rows: Map<String, List<Int>>): Map<String, List<Int>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_int32_rows(rows: Map<String, List<Int?>>): Map<String, List<Int?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_int32_rows(rows: Map<Long, List<Int>>): Map<Long, List<Int>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_int32_rows(rows: Map<Long, List<Int?>>): Map<Long, List<Int?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_int32_rows(rows: Map<GodotError, List<Int>>): Map<GodotError, List<Int>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_int32_rows(rows: Map<GodotError, List<Int?>>): Map<GodotError, List<Int?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_int32_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Int>>): Map<ImageFormatLoader.LoaderFlags, List<Int>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_int32_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Int?>>): Map<ImageFormatLoader.LoaderFlags, List<Int?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_uint32_rows(rows: Map<String, List<UInt>>): Map<String, List<UInt>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_uint32_rows(rows: Map<String, List<UInt?>>): Map<String, List<UInt?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_uint32_rows(rows: Map<Long, List<UInt>>): Map<Long, List<UInt>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_uint32_rows(rows: Map<Long, List<UInt?>>): Map<Long, List<UInt?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_uint32_rows(rows: Map<GodotError, List<UInt>>): Map<GodotError, List<UInt>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_uint32_rows(rows: Map<GodotError, List<UInt?>>): Map<GodotError, List<UInt?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_uint32_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<UInt>>): Map<ImageFormatLoader.LoaderFlags, List<UInt>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_uint32_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<UInt?>>): Map<ImageFormatLoader.LoaderFlags, List<UInt?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_int16_rows(rows: Map<String, List<Short>>): Map<String, List<Short>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_int16_rows(rows: Map<String, List<Short?>>): Map<String, List<Short?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_int16_rows(rows: Map<Long, List<Short>>): Map<Long, List<Short>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_int16_rows(rows: Map<Long, List<Short?>>): Map<Long, List<Short?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_int16_rows(rows: Map<GodotError, List<Short>>): Map<GodotError, List<Short>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_int16_rows(rows: Map<GodotError, List<Short?>>): Map<GodotError, List<Short?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_int16_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Short>>): Map<ImageFormatLoader.LoaderFlags, List<Short>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_int16_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Short?>>): Map<ImageFormatLoader.LoaderFlags, List<Short?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_uint16_rows(rows: Map<String, List<UShort>>): Map<String, List<UShort>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_uint16_rows(rows: Map<String, List<UShort?>>): Map<String, List<UShort?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_uint16_rows(rows: Map<Long, List<UShort>>): Map<Long, List<UShort>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_uint16_rows(rows: Map<Long, List<UShort?>>): Map<Long, List<UShort?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_uint16_rows(rows: Map<GodotError, List<UShort>>): Map<GodotError, List<UShort>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_uint16_rows(rows: Map<GodotError, List<UShort?>>): Map<GodotError, List<UShort?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_uint16_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<UShort>>): Map<ImageFormatLoader.LoaderFlags, List<UShort>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_uint16_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<UShort?>>): Map<ImageFormatLoader.LoaderFlags, List<UShort?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_int8_rows(rows: Map<String, List<Byte>>): Map<String, List<Byte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_int8_rows(rows: Map<String, List<Byte?>>): Map<String, List<Byte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_int8_rows(rows: Map<Long, List<Byte>>): Map<Long, List<Byte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_int8_rows(rows: Map<Long, List<Byte?>>): Map<Long, List<Byte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_int8_rows(rows: Map<GodotError, List<Byte>>): Map<GodotError, List<Byte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_int8_rows(rows: Map<GodotError, List<Byte?>>): Map<GodotError, List<Byte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_int8_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Byte>>): Map<ImageFormatLoader.LoaderFlags, List<Byte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_int8_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<Byte?>>): Map<ImageFormatLoader.LoaderFlags, List<Byte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_uint8_rows(rows: Map<String, List<UByte>>): Map<String, List<UByte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_uint8_rows(rows: Map<String, List<UByte?>>): Map<String, List<UByte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_uint8_rows(rows: Map<Long, List<UByte>>): Map<Long, List<UByte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_uint8_rows(rows: Map<Long, List<UByte?>>): Map<Long, List<UByte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_uint8_rows(rows: Map<GodotError, List<UByte>>): Map<GodotError, List<UByte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_uint8_rows(rows: Map<GodotError, List<UByte?>>): Map<GodotError, List<UByte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_uint8_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<UByte>>): Map<ImageFormatLoader.LoaderFlags, List<UByte>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_uint8_rows(rows: Map<ImageFormatLoader.LoaderFlags, List<UByte?>>): Map<ImageFormatLoader.LoaderFlags, List<UByte?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_string_row_map(rows: Map<String, List<String>>): Map<String, List<String>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_string_row_map(rows: Map<String, List<String?>>): Map<String, List<String?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_string_row_map(rows: Map<Long, List<String>>): Map<Long, List<String>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_string_row_map(rows: Map<Long, List<String?>>): Map<Long, List<String?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_string_row_map(rows: Map<GodotError, List<String>>): Map<GodotError, List<String>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_enum_nullable_string_row_map(rows: Map<GodotError, List<String?>>): Map<GodotError, List<String?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_string_row_map(rows: Map<ImageFormatLoader.LoaderFlags, List<String>>): Map<ImageFormatLoader.LoaderFlags, List<String>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_flags_nullable_string_row_map(rows: Map<ImageFormatLoader.LoaderFlags, List<String?>>): Map<ImageFormatLoader.LoaderFlags, List<String?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_string_row_map_oversized(): Map<Long, List<String?>> = (0L..256L).associateWith { emptyList() }

    fun kotlin_string_row_map_contains_nul(): Map<String, List<String>> = mapOf("invalid" to listOf("a\u0000b"))

    fun kotlin_named_boolean_rows(rows: Map<String, List<Boolean>>): Map<String, List<Boolean>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_named_nullable_boolean_rows(rows: Map<String, List<Boolean?>>): Map<String, List<Boolean?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_boolean_rows(rows: Map<Long, List<Boolean>>): Map<Long, List<Boolean>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_indexed_nullable_boolean_rows(rows: Map<Long, List<Boolean?>>): Map<Long, List<Boolean?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_oversized_named_boolean_rows(): Map<String, List<Boolean>> =
        mapOf("too long" to List(257) { false })

    fun kotlin_oversized_indexed_nullable_boolean_rows(): Map<Long, List<Boolean?>> =
        (0L..256L).associateWith { emptyList() }

    fun kotlin_long_row_map(rows: Map<String, List<Long>>): Map<String, List<Long>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_oversized_long_row_map(): Map<String, List<Long>> = (0..256).associate { it.toString() to emptyList() }

    fun kotlin_nullable_long_row_map(rows: Map<String, List<Long?>>): Map<String, List<Long?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_oversized_nullable_long_row_map(): Map<String, List<Long?>> =
        (0..256).associate { it.toString() to listOf(null) }

    fun kotlin_int_key_long_row_map(rows: Map<Long, List<Long>>): Map<Long, List<Long>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_oversized_int_key_long_row_map(): Map<Long, List<Long>> = (0L..256L).associateWith { emptyList() }

    fun kotlin_int_key_nullable_long_row_map(rows: Map<Long, List<Long?>>): Map<Long, List<Long?>> =
        rows.mapValues { (_, row) -> row.asReversed() }

    fun kotlin_oversized_int_key_nullable_long_row_map(): Map<Long, List<Long?>> =
        (0L..256L).associateWith { listOf(null) }

    fun kotlin_echo_nonnull_int64_key_map(values: Map<Long, Long>): Map<Long, Long> = values

    fun kotlin_exact_enum_lists(): String =
        exactEnumList.joinToString(",") { it?.value.toString() } + ";" +
            exactFlagList.joinToString(",") { it?.value.toString() }

    fun kotlin_exact_enum_maps(key: String): String =
        "${exactEnumMap["known"]?.value},${exactEnumMap[key]?.value};" +
            "${exactFlagMap["known"]?.value},${exactFlagMap[key]?.value}"

    fun kotlin_exact_enum_rows(): String =
        "${exactEnumRows[0][0]?.value},${exactEnumRows[0][1]?.value};${exactFlagRows[0][0]?.value},${exactFlagRows[0][1]?.value}"

    fun kotlin_echo_named_error_rows(rows: Map<String, List<GodotError?>>): Map<String, List<GodotError?>> = rows
    fun kotlin_echo_indexed_flag_rows(rows: Map<Long, List<ImageFormatLoader.LoaderFlags?>>): Map<Long, List<ImageFormatLoader.LoaderFlags?>> = rows
    fun kotlin_enum_row_map_cells(): String =
        "${editableNamedErrorRowMap["行🎮"]?.get(0)?.value};${editableIndexedFlagRowMap[9007199254740993L]?.get(0)?.value}"

    fun kotlin_echo_nonnull_enum_rows(rows: List<List<GodotError>>): List<List<GodotError>> = rows.asReversed()
    fun kotlin_echo_named_nonnull_error_rows(rows: Map<String, List<GodotError>>): Map<String, List<GodotError>> = rows
    fun kotlin_echo_indexed_nonnull_flag_rows(rows: Map<Long, List<ImageFormatLoader.LoaderFlags>>): Map<Long, List<ImageFormatLoader.LoaderFlags>> = rows
    fun kotlin_nonnull_enum_row_map_cells(): String =
        "${editableNamedNonnullErrorRowMap["行🎮"]?.get(0)?.value};${editableIndexedNonnullFlagRowMap[9007199254740993L]?.get(0)?.value}"

    fun kotlin_echo_enum_rows(rows: List<List<GodotError?>>): List<List<GodotError?>> = rows
    fun kotlin_echo_flag_rows(rows: List<List<ImageFormatLoader.LoaderFlags?>>): List<List<ImageFormatLoader.LoaderFlags?>> = rows

    fun kotlin_echo_error_keys(values: Map<GodotError, Long>): Map<GodotError, Long> = values

    fun kotlin_echo_optional_error_keys(values: Map<GodotError, Long?>): Map<GodotError, Long?> = values

    fun kotlin_echo_error_keyed_flags(values: Map<GodotError, ImageFormatLoader.LoaderFlags?>): Map<GodotError, ImageFormatLoader.LoaderFlags?> = values

    fun kotlin_echo_flag_keys(values: Map<ImageFormatLoader.LoaderFlags, Long?>): Map<ImageFormatLoader.LoaderFlags, Long?> = values

    fun kotlin_echo_enum_keyed_rows(values: Map<GodotError, List<Long>>): Map<GodotError, List<Long>> = values

    fun kotlin_echo_flag_keyed_rows(
        values: Map<ImageFormatLoader.LoaderFlags, List<GodotError?>>,
    ): Map<ImageFormatLoader.LoaderFlags, List<GodotError?>> = values

    fun kotlin_read_error_keyed_values(key: Long): String {
        val error = GodotError(key)
        return "${errorKeyedErrors[error]?.value};${errorKeyedFlags[error]?.value}"
    }

    fun kotlin_read_error_keys(key: Long): String {
        val error = GodotError(key)
        return "${errorKeyedLongs[error]};${errorKeyedOptionalLongs[error]}"
    }

    fun kotlin_exact_enum_key_maps(key: Long): String =
        "${exactEnumKeyMap[0L]?.value},${exactEnumKeyMap[key]?.value};" +
            "${exactFlagKeyMap[0L]?.value},${exactFlagKeyMap[key]?.value}"

    fun kotlin_nullable_strings(values: List<String?>): List<String?> = values.reversed()

    fun kotlin_nullable_string_names(values: Map<String, String?>): Map<String, String?> = values

    fun kotlin_nullable_string_indices(values: Map<Long, String?>): Map<Long, String?> = values

    fun kotlin_nullable_booleans(values: List<Boolean?>): List<Boolean?> = values.reversed()

    fun kotlin_nullable_boolean_names(values: Map<String, Boolean?>): Map<String, Boolean?> = values

    fun kotlin_nullable_boolean_indices(values: Map<Long, Boolean?>): Map<Long, Boolean?> = values

    fun kotlin_nullable_doubles(values: List<Double?>): List<Double?> = values.reversed()

    fun kotlin_nullable_double_names(values: Map<String, Double?>): Map<String, Double?> = values

    fun kotlin_nullable_double_indices(values: Map<Long, Double?>): Map<Long, Double?> = values

    fun kotlin_nullable_longs(values: List<Long?>): List<Long?> = values.reversed()

    fun kotlin_nullable_long_names(values: Map<String, Long?>): Map<String, Long?> = values

    fun kotlin_nullable_long_indices(values: Map<Long, Long?>): Map<Long, Long?> = values

    fun kotlin_optional_errors(errors: List<GodotError>? = null): List<GodotError>? = errors

    fun kotlin_reverse_errors(errors: List<GodotError>): List<GodotError> = errors.reversed()

    fun kotlin_echo_flag_map(flags: Map<String, ImageFormatLoader.LoaderFlags>): Map<String, ImageFormatLoader.LoaderFlags> = flags

    private var nullableEnumCalls = 0L

    fun kotlin_reverse_nullable_errors(errors: List<GodotError?>): List<GodotError?> {
        nullableEnumCalls++
        return errors.reversed()
    }

    fun kotlin_echo_nullable_flag_map(flags: Map<String, ImageFormatLoader.LoaderFlags?>): Map<String, ImageFormatLoader.LoaderFlags?> {
        nullableEnumCalls++
        return flags
    }

    fun kotlin_nullable_enum_calls(): Long = nullableEnumCalls

    private var intKeyFlagCalls = 0L

    fun kotlin_int_key_flags(flags: Map<Long, ImageFormatLoader.LoaderFlags>): Map<Long, ImageFormatLoader.LoaderFlags> {
        intKeyFlagCalls++
        return flags
    }

    fun kotlin_int_key_flag_calls(): Long = intKeyFlagCalls

    fun kotlin_int_key_nullable_flags(flags: Map<Long, ImageFormatLoader.LoaderFlags?>): Map<Long, ImageFormatLoader.LoaderFlags?> {
        intKeyFlagCalls++
        return flags
    }

    private var setupScene = 0L
    private var resets = 0L
    private var cachedPath = ""
    private var resourceId = RID(0L)

    fun kotlin_state(): String = "script=KotlinResourceLifecycle"

    fun _setup_local_to_scene() {
        setupScene = getLocalScene()?.instanceId ?: 0L
    }

    fun _reset_state() {
        resets += 1L
    }

    fun _set_path_cache(path: String) {
        cachedPath = path
    }

    fun _get_rid(): RID = resourceId

    fun kotlin_set_rid(value: RID) {
        resourceId = value
    }

    fun kotlin_scene_id(): Long = setupScene

    fun kotlin_reset_count(): Long = resets

    fun kotlin_cached_path(): String = cachedPath
}
