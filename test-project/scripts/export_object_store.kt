// P5-314 — matrix 3.3 (Inspector object/resource properties): the typed object export surface, shared with the
// official C# reference (ExportObjectStore.cs) and a GDScript twin declared in export_object_probe.gd. Every cell
// crosses the engine's real property path (Object.set / get / get_property_list); nothing here reads a language-private
// ledger. A Resource-derived export publishes type OBJECT / hint RESOURCE_TYPE / hint_string = class_name = the class,
// a Node-derived export hint NODE_TYPE, and DEFAULT|SCRIPT_VARIABLE usage on both sides and the twin
// (script-tables.gradle.kts:1173-1175; C# ScriptPropertiesGenerator.cs:789-810, 632-636, 697). Two runtime facts are
// recorded as data, never shared pass/fail. The wrong-class write keeps the prior value on BOTH sides, so the printed
// fingerprint matches; the divergence is that C#'s marshalled setter throws InvalidCastException (the engine prints one
// ERROR line) where Kotlin refuses silently (prop_set_fail, no ERROR line). The reference lease differs in the OWNERSHIP
// line: Kotlin takes one explicit lease per RefCounted export, released on null/replace/free (refs_after_null drops to 1),
// while C# relies on GC (refs_after_null stays 2). The readers below are ordinary field reads formatted to a
// language-independent fingerprint (width x height, node name, font size).
package test.project

import godot.api.LabelSettings
import godot.api.Texture2D
import godot.scripting.Export
import godot.scripting.Node2D

class ExportObjectStore : Node2D() {
    @Export var icon: Texture2D? = null

    @Export var body: Node2D? = null

    @Export var settings: LabelSettings? = null

    fun kotlin_state(): String = "script=ExportObjectStore"

    fun kotlin_icon(): String = icon?.let { "${it.getWidth()}x${it.getHeight()}" } ?: "none"

    fun kotlin_body(): String = body?.name ?: "none"

    fun kotlin_settings(): String = settings?.let { it.fontSize.toString() } ?: "none"
}