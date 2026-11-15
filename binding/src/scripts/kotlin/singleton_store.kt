// Singleton driver for scene/singleton_probe.gd (P5-328, matrix 1.14 单例).
//
// The C# baseline column said only "全", a document inference. The official .NET generator does not emit a Kotlin
// `object`-shaped singleton: it emits a `static partial class` plus a separate `<Name>Instance` type and a lazily
// fetched `Singleton` property (modules/mono/editor/bindings_generator.cpp:2183-2184, :4443-4453, :2316-2334, with
// CS_SINGLETON_INSTANCE_SUFFIX "Instance" at :90). `EditorInterface` is the one compat singleton kept non-static
// (:3911-3914, :5202-5204). This twin spells the same reads through that static surface so one driver can measure
// both languages against the engine's own answer.
//
// Every value the engine owns is handed IN by the driver, which reads it through GDScript's own singleton globals,
// so no cell embeds an absolute id, an absolute path or a project name: the two projects live in different
// directories and have different `application/config/name`. What the store answers is whether its own typed entry
// point reaches the SAME engine object and the SAME value. Booleans are spelled true/false to match Kotlin's
// toString (the C# twin routes them through KFormat.B).
package test.project

import godot.api.*
import godot.scripting.GodotScript
import godot.scripting.StringName
import godot.scripting.Vector2

class SingletonStore : GodotScript() {
    // phase1l.gd:93 sweeps every res://scripts/*.kt and calls kotlin_state(); a store without it fails regression-1l.
    fun kotlin_state(): String = "script=SingletonStore"

    /** 1.14 — the engine's own singleton registry, read through the typed entry point. */
    fun kotlin_list(): String {
        val names = Engine.getSingletonList()
        return "size=" + names.size +
            " editor=" + Engine.hasSingleton(StringName("EditorInterface")) +
            " java=" + Engine.hasSingleton(StringName("JavaClassWrapper")) +
            " gdsp=" + Engine.hasSingleton(StringName("GDScriptLanguageProtocol"))
    }

    /** 1.14 — the Kotlin `object` holds the real engine instance id (NodeAccess.kt:12-16), not a private wrapper. */
    fun kotlin_id(engineId: Long, osId: Long, projectId: Long): String =
        "engine=" + (Engine.instanceId == engineId) +
            " os=" + (OS.instanceId == osId) +
            " project=" + (ProjectSettings.instanceId == projectId)

    /** 1.14 — a writable singleton property: write, read back, restore. The driver witnesses the restore itself. */
    fun kotlin_engine(expected: Double): String {
        val before = Engine.timeScale
        Engine.timeScale = expected
        val read = Engine.timeScale
        Engine.timeScale = before
        val after = Engine.timeScale
        return "wrote=" + (read == expected) + " restored=" + (after == before) + " editor=" + Engine.isEditorHint()
    }

    fun kotlin_os(expectedName: String): String =
        "name=" + (OS.getName() == expectedName) + " feature=" + OS.hasFeature("macos")

    /** 1.14 — globalizePath answers an absolute path, so the driver hands its own answer in instead of printing it. */
    fun kotlin_project(expectedGlobal: String, expectedName: String): String {
        val global = ProjectSettings.globalizePath("res://")
        val name = ProjectSettings.getSetting("application/config/name")?.toString() ?: "<null>"
        return "global=" + (global == expectedGlobal) +
            " name=" + (name == expectedName) +
            " has=" + ProjectSettings.hasSetting("application/config/name") +
            " absent=" + ProjectSettings.hasSetting("kotlin/no_such_setting")
    }

    fun kotlin_time(): String {
        val first = Time.getTicksMsec()
        OS.delayMsec(3L)
        val second = Time.getTicksMsec()
        return "positive=" + (first > 0L) + " advanced=" + (second > first)
    }

    fun kotlin_servers(expectedBuses: Long, expectedDisplay: String, expectedLocale: String): String =
        "buses=" + (AudioServer.busCount == expectedBuses) +
            " display=" + (DisplayServer.getName() == expectedDisplay) +
            " locale=" + (TranslationServer.getLocale() == expectedLocale)

    fun kotlin_utility(invalidUid: Long, expectedAction: Boolean): String {
        val square = listOf(Vector2(0.0, 0.0), Vector2(4.0, 0.0), Vector2(4.0, 4.0), Vector2(0.0, 4.0))
        val b64 = Marshalls.base64ToUtf8(Marshalls.utf8ToBase64("singleton")) == "singleton"
        val uid = ResourceUID.textToId("uid://not_a_real_uid") == invalidUid
        val klass = ClassDB.classExists(StringName("Node")) && !ClassDB.classExists(StringName("NoSuchKotlinClass"))
        val geo = Geometry2D.isPointInPolygon(Vector2(1.0, 1.0), square) &&
            !Geometry2D.isPointInPolygon(Vector2(9.0, 1.0), square)
        val action = InputMap.hasAction(StringName("ui_accept")) == expectedAction &&
            !InputMap.hasAction(StringName("kotlin_no_such_action"))
        return "b64=$b64 uid=$uid class=$klass geo=$geo action=$action"
    }

    fun kotlin_version(): String {
        val info = Engine.getVersionInfo()
        val keys = info.keys.map { it.toString() }.sorted()
        return "keys=" + keys.size +
            " string=" + (info["string"]?.toString() ?: "?") +
            " major=" + (info["major"]?.toString() ?: "?") +
            " status=" + (info["status"]?.toString() ?: "?")
    }
}