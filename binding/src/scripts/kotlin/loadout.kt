// P3-2d — exports typed as wrapper classes: the Inspector offers a resource picker filtered to `Texture2D` /
// `PackedScene` / `LabelSettings` and a node picker filtered to `CharacterBody2D`, and the Kotlin field is that
// wrapper type, so `icon.getWidth()` and `level.instantiate()` are ordinary calls. A resource export owns one reference
// through the same property lease a `RefCounted?` export takes; a write of the wrong class is refused.
package test.project

import godot.api.Area2D
import godot.api.CharacterBody2D
import godot.api.LabelSettings
import godot.api.PackedScene
import godot.api.Script
import godot.api.Texture2D
import godot.scripting.Export
import godot.scripting.GodotSignal
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.Signal
import godot.scripting.StringName
import godot.scripting.Vector2

class Loadout : Node2D() {
    @Export var icon: Texture2D? = null
    @Export var level: PackedScene? = null
    @Export var settings: LabelSettings? = null
    @Export var body: CharacterBody2D? = null
    // P3-2e — a script class as a type: the Inspector filters by the global name `KotlinItem`, and the field is the
    // Kotlin object itself, so `item.kotlin_describe()` is a direct call with no engine dispatch.
    @Export var item: KotlinItem? = null
    // P5-12 — a script held by a property; the field is the generated `Script` wrapper.
    @Export var behaviour: Script? = null
    // P5-13 — containers of a Node class: the Inspector shows a typed node array (`24/34:CharacterBody2D`) and a
    // dictionary of `Area2D`; the scene file stores NodePaths and the loader turns them back into typed elements.
    @Export var riders: List<CharacterBody2D> = listOf()
    @Export var zones: Map<String, Area2D> = mapOf()
    // P5-14 — a script enum class as an export: INT with the Inspector drop-down `IDLE:0,GUARD:1,CHARGE:2`.
    @Export var stance: Stance = Stance.GUARD
    // P5-27 — a StringName export, as GDScript's `@export var tag: StringName`.
    @Export var tag: StringName = StringName("idle")
    // P5-28 — StringName elements: a typed `Array[StringName]` and a dictionary of names.
    @Export var moods: List<StringName> = listOf()
    // P5-30 — Kotlin's Int and Float, as C#'s int and float: range-checked and narrowed at the boundary.
    @Export var lives: Int = 3
    @Export var pace: Float = 1.5f
    @Export var nicknames: Map<String, StringName> = mapOf()
    // P5-23 — nullable node elements: an empty slot (what the Inspector's "Add Element" creates) is a Kotlin null.
    @Export var squad: List<CharacterBody2D?> = listOf()
    @Export var posts: Map<String, Node?> = mapOf()

    var spawned = 0L

    fun kotlin_icon_width(): Long = icon?.getWidth() ?: -1L

    fun kotlin_spawn(): Long {
        val scene = level ?: return -1L
        val node = scene.instantiate() ?: return -2L
        addChild(node)
        spawned += 1L
        return childCount
    }

    fun kotlin_body_name(): String = body?.name ?: "none"

    fun kotlin_set_icon(texture: Texture2D?) {
        icon = texture
    }

    fun kotlin_item_describe(): String = item?.kotlin_describe() ?: "none"

    fun kotlin_equip(next: KotlinItem?): String {
        item = next
        return kotlin_item_describe()
    }

    fun kotlin_item_back(): KotlinItem? = item

    fun kotlin_hero_speed(hero: HeroBody): Double = hero.speed

    /** P5-8 — a signal whose parameters are a script class, a resource wrapper and a node wrapper. */
    @Signal fun equipped(gear: KotlinItem, picture: Texture2D, rider: CharacterBody2D) {}

    /** Emits [equipped] with the current exports; answers false when one of them is unset. */
    fun kotlin_announce(): Boolean {
        val gear = item ?: return false
        val picture = icon ?: return false
        val rider = body ?: return false
        emitSignal(::equipped, gear, picture, rider)
        return true
    }

    /** P5-9 — containers of wrapper and script classes as parameters and returns. */
    fun kotlin_icon_widths(icons: List<Texture2D>): List<Long> = icons.map { it.getWidth() }

    fun kotlin_icons_reversed(icons: List<Texture2D>): List<Texture2D> = icons.reversed()

    fun kotlin_body_names(bodies: Map<String, CharacterBody2D>): String =
        bodies.entries.sortedBy { it.key }.joinToString(",") { it.key + "=" + it.value.name }

    fun kotlin_items_power(items: List<KotlinItem>): Long = items.sumOf { it.power }

    fun kotlin_items_by_title(items: List<KotlinItem>): Map<String, KotlinItem> = items.associateBy { it.title }

    /** P5-10 — nullable values: NIL is `null`, anything else is the value as its non-null type reads it. */
    fun kotlin_maybe_count(count: Long?): String = if (count == null) "count=none" else "count=$count"

    fun kotlin_maybe_name(name: String?): String = name ?: "anonymous"

    fun kotlin_maybe_spot(at: Vector2?): String = if (at == null) "spot=none" else "spot=${at.x},${at.y}"

    fun kotlin_maybe_rows(rows: List<Long>?): Long = rows?.sum() ?: -1L

    fun kotlin_first_even(values: List<Long>): Long? = values.firstOrNull { it % 2L == 0L }

    fun kotlin_lookup(table: Map<String, String>, key: String): String? = table[key]

    /** P5-11 — vararg of object elements: nodes, a wrapper class, a script class after a fixed parameter. */
    fun kotlin_names(vararg nodes: Node): String = nodes.joinToString(",") { it.name }

    fun kotlin_total_width(vararg icons: Texture2D): Long = icons.sumOf { it.getWidth() }

    fun kotlin_titles(prefix: String, vararg items: KotlinItem): String = prefix + items.joinToString("+") { it.title }

    fun kotlin_behaviour(): String {
        val script = behaviour ?: return "none"
        return "base=" + script.getInstanceBaseType().text + " global=" + script.getGlobalName().text +
            " tool=" + script.isTool()
    }

    fun kotlin_riders(): String =
        riders.joinToString(",") { if (it.instanceId == 0L) "<empty>" else it.name + ":" + it.velocity.x.toLong() }

    fun kotlin_zones(): String =
        zones.entries.sortedBy { it.key }.joinToString(",") { it.key + "=" + it.value.name + ":" + it.value.monitoring }

    fun kotlin_stance(): String = stance.name

    fun kotlin_tag(): String = "tag=" + tag.text

    // P5-32 — a signal with nullable arguments: Kotlin's null arrives as GDScript's null.
    @Signal fun found(target: Node?, count: Long?) {
        emitSignal(::found, target, count)
    }

    fun kotlin_emit_found(withValues: Boolean) {
        if (withValues) found(this, 3L) else found(null, null)
    }

    fun kotlin_int_math(a: Int, b: Int = 4): Int = a * b

    // P5-39 — a math struct as a parameter default.
    fun kotlin_offset(by: Vector2 = Vector2(1.5, -2.0)): String = "${by.x},${by.y}"

    fun kotlin_float_half(x: Float): Float = x / 2f

    fun kotlin_narrow(): String = "lives=$lives pace=$pace tier=$tier flags=$flags"

    // Matrix 2.6 — `Short`/`Byte` as C#'s `short`/`sbyte`: engine INT, an out-of-range value refused.
    @Export var tier: Short = 2
    @Export var flags: Byte = -3

    fun kotlin_short_sum(a: Short, b: Short = 100): Short = (a + b).toShort()

    fun kotlin_byte_negate(b: Byte): Byte = (-b).toByte()

    // Matrix 2.6 (P5-86) — the unsigned integers: engine INT, range-checked, `u`-suffixed defaults.
    @Export var mask: UInt = 7u
    @Export var big: ULong = 5uL

    fun kotlin_uint_add(a: UInt, b: UInt = 10u): UInt = a + b

    fun kotlin_ubyte_next(b: UByte): UByte = (b.toInt() + 1).toUByte()

    fun kotlin_ulong_half(x: ULong): ULong = x / 2u

    fun kotlin_unsigned(): String = "mask=$mask big=$big"

    // Matrix 2.6 (P5-97) — unsigned container elements: exports and method parameters/returns, range-checked.
    @Export var masks: List<UInt> = listOf()
    @Export var ports: Map<String, UShort> = mapOf()

    fun kotlin_unsigned_containers(): String =
        "masks=" + masks.joinToString("+") + " ports=" + ports.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value}" }

    fun kotlin_ubyte_list_next(xs: List<UByte>): List<UByte> = xs.map { (it.toInt() + 1).toUByte() }

    fun kotlin_ulong_map_half(xs: Map<String, ULong>): Map<String, ULong> = xs.mapValues { it.value / 2u }

    /** An element with no INT spelling: the return is refused, as the scalar `ULong` return above Long.MAX is. */
    fun kotlin_ulong_list_overflow(): List<ULong> = listOf(1uL, ULong.MAX_VALUE)

    // Matrix 2.6 — narrow numeric container elements on the method channel.
    fun kotlin_int_list_sum(xs: List<Int>): Int = xs.sum()

    fun kotlin_byte_list_double(xs: List<Byte>): List<Byte> = xs.map { (it * 2).toByte() }

    fun kotlin_short_map_bump(m: Map<String, Short>): Map<String, Short> = m.mapValues { (it.value + 1).toShort() }

    fun kotlin_float_list_half(xs: List<Float>): List<Float> = xs.map { it / 2f }

    fun kotlin_int_map_total(m: Map<String, Int>): Int = m.values.sum()

    fun kotlin_float_map_echo(m: Map<String, Float>): Map<String, Float> = m

    // Matrix 2.6 — nullable narrow numerics: NIL is Kotlin's null, anything else is the non-null rule.
    fun kotlin_maybe_int(x: Int?): Int? = x?.let { it + 1 }

    fun kotlin_maybe_bytes(xs: List<Byte>?): Int = xs?.size ?: -1

    fun kotlin_maybe_float(x: Float? = null): String = x?.toString() ?: "none"

    // Matrix 1.13 — Godot's `Signal` as a value: read, built, emitted and connected from Kotlin.
    var heardPings = 0L

    fun kotlin_signal_info(s: GodotSignal): String = "${s.name}@${s.owner?.className ?: "none"} null=${s.isNull}"

    fun kotlin_signal_of(target: Node): GodotSignal = GodotSignal.of(target, "renamed")

    fun kotlin_signal_emit(s: GodotSignal, value: Long) {
        s.emit(value)
    }

    fun kotlin_signal_listen(s: GodotSignal): Long = s.connect(this) { args -> heardPings += args.long(0) }

    fun kotlin_heard(): Long = heardPings

    // Matrix 2.14 (P5-70) — `Any?` (C#'s `Variant`) as a parameter and a return: what arrives, and the same value back.
    fun kotlin_variant_kind(value: Any?): String = when (value) {
        null -> "null"
        is Long -> "Long:$value"
        is Double -> "Double:$value"
        is Boolean -> "Boolean:$value"
        is String -> "String:$value"
        is StringName -> "StringName:${value.text}"
        is godot.scripting.Vector2 -> "Vector2:${value.x},${value.y}"
        is List<*> -> "List:${value.size}"
        is Map<*, *> -> "Map:${value.size}"
        is godot.scripting.GodotObject -> "Object:${value.className}"
        else -> "other:${value::class.simpleName}"
    }

    fun kotlin_variant_echo(value: Any?): Any? = value

    fun kotlin_moods(): String =
        moods.joinToString(",") { it.text } + "|" + nicknames.entries.sortedBy { it.key }.joinToString(",") { it.key + "=" + it.value.text }

    fun kotlin_reverse_names(names: List<StringName>): List<StringName> = names.reversed()

    fun kotlin_name_map(names: Map<String, StringName>): Map<String, StringName> =
        names.mapValues { StringName(it.value.text.uppercase()) }

    fun kotlin_squad(): String = squad.joinToString(",") { it?.name ?: "<empty>" }

    fun kotlin_posts(): String =
        posts.entries.sortedBy { it.key }.joinToString(",") { it.key + "=" + (it.value?.name ?: "<empty>") }

    // P5-14 — as a parameter (with and without a default) and as a return: the entry's ordinal on the engine side.
    fun kotlin_next_stance(from: Stance, step: Long = 1): Stance =
        Stance.entries[(from.ordinal + step.toInt()).mod(Stance.entries.size)]

    fun kotlin_stance_or(given: Stance = Stance.CHARGE): String = given.name

    // Matrix 1.12 (P5-100) — an enum nested in the script class, and one with a constructor and members: both cross
    // as their ordinal, both are constants of this script.
    enum class Gait { WALK, RUN }

    @Export var gait: Gait = Gait.RUN
    @Export var grade: Grade = Grade.SILVER

    fun kotlin_faster(g: Gait): Gait = if (g == Gait.WALK) Gait.RUN else g

    fun kotlin_grade_cost(g: Grade): Long = g.cost

    fun kotlin_next_grade(g: Grade = Grade.BRONZE): Grade = g.next()

    fun kotlin_grades(): String = "gait=${gait.name} grade=${grade.name}:${grade.cost}"

    // Matrix 2.9 (P5-103) — reference-bearing exports with the author's own accessors: a counting setter, a vetoing
    // setter (it may decline to store), and a getter alone. The property still owns exactly what its field holds.
    var themeSets = 0L
    var vetoed = 0L

    @Export var theme: LabelSettings? = null
        set(value) {
            themeSets++
            field = value
        }

    @Export var plate: LabelSettings? = null
        set(value) {
            if (value != null && value.fontSize > 100L) vetoed++ else field = value
        }

    @Export var badge: godot.scripting.RefCounted? = null
        get() = field

    fun kotlin_set_theme(value: LabelSettings?): String {
        theme = value
        return "theme=${theme?.fontSize}"
    }

    // Matrix 3.4 (P5-108) — Resource rows edited in the Inspector: a nullable-element list takes the empty slot "Add
    // Element" makes, a non-null one refuses it (Kotlin's non-null contract); each stored element is owned.
    @Export var looks: List<LabelSettings?> = listOf()
    @Export var strictLooks: List<LabelSettings> = listOf()

    fun kotlin_looks(): String =
        "looks=" + looks.joinToString("+") { it?.fontSize?.toString() ?: "-" } + " strict=" + strictLooks.size

    fun kotlin_clear_looks(): String {
        looks = listOf()
        theme = null
        kit = listOf()
        return "cleared"
    }

    // Matrix 3.4 (P5-124) — a script-class container with nullable slots, edited row by row in the Inspector: each
    // element is the Kotlin `KotlinItem` script object itself, owned by the property.
    @Export var kit: List<KotlinItem?> = listOf()

    fun kotlin_kit(): String = "kit=" + kit.joinToString("+") { it?.kotlin_describe() ?: "-" }

    fun kotlin_accessor_state(): String =
        "themeSets=$themeSets vetoed=$vetoed theme=${theme?.fontSize} plate=${plate?.fontSize} badge=${badge != null}"

    fun kotlin_state(): String =
        "script=Loadout icon=${icon?.instanceId ?: 0L} level=${level?.instanceId ?: 0L} " +
            "settings=${settings?.instanceId ?: 0L} body=${kotlin_body_name()} spawned=$spawned"
}

/** P5-14 — a plain top-level enum class: a boundary type for every script, crossing as its ordinal. */
enum class Stance { IDLE, GUARD, CHARGE }

/** P5-100 — an enum with a constructor and a member: still crosses as its ordinal (C#/GDScript enums are ints). */
enum class Grade(val cost: Long) {
    BRONZE(1), SILVER(5), GOLD(20);

    fun next(): Grade = entries[(ordinal + 1) % entries.size]
}
