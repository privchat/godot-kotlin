#!/usr/bin/env python3
"""P5-142 — the real C# reference run (matrix C# column), beside the Kotlin product and isolated from it.

  python3 parity/csharp_reference.py

1. Provenance: tools/godot-mono/Godot_v4.8-stable_mono_macos.arm64.zip must have the size and SHA-256 that GitHub
   publishes for that asset of the official godotengine/godot-builds 4.8-stable release (tools/release-4.8-stable.json,
   the asset provenance kept in the repository), and the unpacked Godot_mono.app must pass `codesign --verify`.
2. Isolation: everything is built and run under WORK (outside the repository): the unpacked .NET editor, a copy of
   parity/csharp-reference/, NuGet's package folder and the dotnet CLI home. NuGet restores only from the editor's own
   GodotSharp/Tools/nupkgs (a project nuget.config with <clear/>), so nothing is fetched from the network. The Kotlin
   side runs from test-project/ with the Kotlin/Native library exactly as `dev.py check` does.
3. Shared probes: the GDScript drivers listed in PROBES are
   copied unchanged from test-project/scene/ except for the script paths (`res://scripts/<name>.kt` → `res://scripts/<Class>.cs`)
   and one never-executed line of probe_result.gd that names the Kotlin-only `KotlinScript` class (a GDScript parse error
   in a project without it). The criterion is the driver's own: `<PREFIX>_RESULT failures=0` and exit 0.
4. Comparison: every line the driver prints with its prefix is compared between the C# run and a Kotlin run of the
   same driver made in this invocation. Both traces must agree in order, apart from the named observations
   with documented language differences. The raw equal and different lines are also recorded.

5. Editor comparison: run a shared EditorPlugin against the live scene-tree dock in both editors.
   Observe tool warning insertion and removal after real invalidation, and check Kotlin instance cleanup.
6. Mixed debugger: load Kotlin into a separate .NET project and capture the three per-language stacks.

Writes logs/development/csharp-reference.json and the per-run logs next to it.
"""
import argparse
from functools import wraps
from itertools import zip_longest
import configparser
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs" / "development"
LOCK = json.loads((ROOT / "tools.lock.json").read_text())
ZIP = ROOT / "tools" / "godot-mono" / f"Godot_v{LOCK['godot_release']}_mono_macos.arm64.zip"
RELEASE = ROOT / "tools" / f"release-{LOCK['godot_release']}.json"
SOURCE = ROOT / "parity" / "csharp-reference"
DRIVERS = ROOT / "test-project" / "scene"
WORK = Path(os.environ.get("GODOT_KOTLIN_CSHARP_WORK", ROOT.parent / "godot-kotlin-csharp-work")).resolve()
DOTNET = Path(shutil.which("dotnet") or "/usr/local/share/dotnet/dotnet").resolve()

SCRIPTS = {
    "lifecycle_store": "LifecycleStore", "control_virtuals": "ControlVirtuals", "physics_virtuals": "PhysicsVirtuals",
    "pick_area": "PickArea", "physics_virtuals_3d": "PhysicsVirtuals3D", "pick_area_3d": "PickArea3D",
    "kotlin_texture": "KotlinTexture", "query_store": "QueryStore", "runner": "Runner", "runner3d": "Runner3D",
    "level_store": "LevelStore", "object_virtuals": "ObjectVirtuals", "button_virtuals": "ButtonVirtuals",
    "range_virtuals": "RangeVirtuals", "null_slot_store": "NullSlotStore",
    "export_scalar_store": "ExportScalarStore",
    "export_object_store": "ExportObjectStore",
    "method_meta_store": "MethodMetaStore",
    "arity_store": "ArityStore",
    "signal_meta_store": "SignalMetaStore",
    "kotlin_unicode_metadata": "KotlinUnicodeMetadata",
    "kotlin_file_dictionary_identity": "KotlinFileDictionaryIdentity",
    "member_meta_store": "MemberMetaStore",
    "container_meta_store": "ContainerMetaStore",
    "enum_meta_store": "EnumMetaStore",
    "math_meta_store": "MathMetaStore",
    "kotlin_primitive_mesh_probe": "KotlinPrimitiveMeshProbe",
    "kotlin_point_mesh_probe": "KotlinPointMeshProbe",
    "bind_meta_store": "BindMetaStore",
    "accessor_meta_store": "AccessorMetaStore",
    "cross_actor": "CrossActor",
    "cross_target": "CrossTarget",
    "cross_heir": "CrossHeir",
    "swap_store_a": "SwapStoreA",
    "swap_store_b": "SwapStoreB",
    "ref_life_store": "RefLifeStore",
    "null_semantics_store": "NullSemanticsStore",
    "signal_ownership_store": "SignalOwnershipStore",
    "singleton_store": "SingletonStore",
    "transform_store": "TransformStore",
    "fileio_store": "FileioStore",
    "threaded_store": "ThreadedStore",
    "input_store": "InputStore",
    "animation_store": "AnimationStore",
    "kotlin_mixer_post_process": "MixerPostProcess",
    "kotlin_custom_skeleton_modifier": "SkeletonModifierReference",
    "kotlin_custom_skeleton_modifier_legacy": "SkeletonModifierLegacyReference",
    "kotlin_engine_profiler": "EngineProfilerReference",
    "kotlin_label_bidi_parser": "LabelBidiParserReference",
    "kotlin_skeleton_modification_2d": "SkeletonModification2DReference",
    "kotlin_window_minimum": "WindowMinimum",
    "physics_store": "PhysicsStore",
    "kotlin_probe_logger": "KotlinProbeLogger",
    "kotlin_probe_audio_stream": "KotlinProbeAudioStream",
    "kotlin_probe_audio_playback": "KotlinProbeAudioPlayback",
    "kotlin_probe_video_stream": "KotlinProbeVideoStream",
    "kotlin_probe_video_playback": "KotlinProbeVideoPlayback",
}
# driver scene, Kotlin log name, printed-line prefix, quit-after frames (the values dev.py check uses)
PROBES = [
    ("lifecycle_probe", "lifecycle-probe", "LIFECYCLE_", 600),
    ("physics_virtuals_probe", "physics-virtuals-probe", "PHYSICS_VIRTUALS", 600),
    ("query_probe", "query-probe", "QUERY_", 600),
    ("game_probe", "game-probe", "GAME_", 3000),
    # P5-307 (matrix 3.4): the null-slot parity cell — declaration metadata, nullable acceptance, non-null divergence,
    # replacement/read-back and ownership, over the engine's real property path in both languages.
    ("null_slot_probe", "null-slot-probe", "NULL_SLOT", 600),
    # P5-313 (matrix 3.2 + 3.5): the scalar-export parity cell — declaration metadata, defaults/revert, set/get
    # round-trip, range and enum hints, over the engine's real property path in both languages. The enum hint
    # spelling, class_name, CLASS_IS_ENUM usage and the Int out-of-range write are recorded differences.
    ("export_scalar_probe", "export-scalar-probe", "EXPORT_SCALAR", 600),
    # P5-314 (matrix 3.3): the object/resource-export parity cell — declaration metadata, set/get round-trip and null
    # clearing, over the engine's real property path in both languages. The wrong-class write and the RefCounted
    # reference lease are recorded differences.
    ("export_object_probe", "export-object-probe", "EXPORT_OBJECT", 600),
    # P5-315 (matrix 2.5 + 2.6): the method-metadata parity cell — overload windows and count dispatch, a default-free
    # control, the INT argument type and a full defaulted call are shared assertions over Script.get_script_method_list
    # / Callable.get_argument_count / Object.call. The published defaults, the omitted-argument substitution and the
    # vararg shape (METHOD_FLAG_VARARG vs a single PACKED_INT64_ARRAY arg) are recorded language differences.
    ("method_meta_probe", "method-meta-probe", "METHOD_META", 600),
    # P5-316 (matrix 1.13 + 6.3): the signal & Callable parity cell — the three published signal names with their
    # argument counts and Variant types, a connect/emit/disconnect round trip counted by a GDScript handler, a Callable
    # built from a script method (is_valid + call) and the engine refusing a Callable whose host was freed are shared
    # assertions over Object.get_signal_list / connect / emit_signal / disconnect and Callable.is_valid. The published
    # argument names, signal flags and per-argument usage are recorded as data; this cell measured zero language
    # differences (all ten lines identical), the GDScript twin's arg usage=0 being a GDScript-vs-script-language note.
    ("signal_meta_probe", "signal-meta-probe", "SIGNAL_META", 600),
    # P5-317 (matrix 2.14): the property-form handle parity cell — a method name read as an attribute (holder.kotlin_hello
    # / kotlin_add) yields a real Callable that is_valid(), answers get_argument_count() from the published method list
    # (0 and 2) and calls through; a signal name (holder.kotlin_pinged) yields a real Signal whose get_name() is the
    # signal; a declared @Export property (holder.label) still reads its String value. These are shared assertions over
    # the engine's real named-property path (CSharpInstance::get csharp_script.cpp:1522-1582 / Kotlin siGet). The GDScript
    # twin's own native attribute answers are recorded as data, anchoring what the engine's native language publishes.
    ("member_meta_probe", "member-meta-probe", "MEMBER_META", 600),
    # P5-318 (matrix 1.10): the container-API parity cell — a List<Long>/List<String> parameter and a List<Long>/
    # Map<String,Long> return publish Variant ARRAY(28)/DICTIONARY(27) with hint=NONE(0)/empty hint_string and no vararg
    # flag, and the element values round-trip (sum/scale/total/tally, the empty container included); the name-keyed
    # Callable answers the published arity. These are shared assertions over Script.get_script_method_list /
    # Callable.get_argument_count / Object.call. C# hardcodes the same hint=0/"" for every method arg/return
    # (ScriptMethodsGenerator.cs:359-376) and bare-wraps the incoming untyped array (VariantUtils.ConvertToArray<T>); the
    # per-argument/return usage bits and the GDScript twin's published shape are recorded as data. The declared source
    # type is the language difference: Kotlin takes List<T>/Map<K,V> directly, C# silently drops a List<T> method
    # (MarshalUtils.cs:88-249 + ExtensionMethods.cs:338-344) and must use Godot.Collections containers.
    ("container_meta_probe", "container-meta-probe", "CONTAINER_META", 600),
    # P5-319 (matrix 1.12): a script `enum class` parameter and return cross as the ordinal INT. These are shared
    # assertions over Script.get_script_method_list / Callable.get_argument_count / Object.call. C# maps
    # MarshalType.Enum to VariantType.Int (MarshalUtils.cs:61, :124-125) and hardcodes the same hint=0/"" for every
    # method arg/return (ScriptMethodsGenerator.cs:361-375); the in-range ordinal round-trips agree. The usage bits
    # (Kotlin CLASS_IS_ENUM 65542 vs C# Default 6), class_name (Kotlin "EnumMetaStore.Posture" vs C# empty) and the
    # GDScript twin's published shape are recorded as data. The out-of-range ordinal is a source-level difference:
    # Kotlin's enumArg refuses it (KotlinScriptMethods.kt:660-663), C#'s ConvertTo<T> reinterprets it without
    # validation (VariantUtils.generic.cs:402-415); the driver only calls in-range, so neither side errors.
    ("enum_meta_probe", "enum-meta-probe", "ENUM_META", 600),
    # P5-320 (matrix 1.4): the builtin math structs cross as their own Variant types. These are shared assertions over
    # Script.get_script_method_list / Callable.get_argument_count / Object.call. C# recognizes a GodotSharp struct by
    # name (MarshalUtils.cs:127, :134-148) and maps it to the matching VariantType (:43-:57, a C# double is Float :41),
    # hardcoding the same hint=0/"" for every method arg/return (ScriptMethodsGenerator.cs:361-375); Kotlin's single
    # math codec (MathMarshalling.kt) publishes the same codes and the float32-exact values round-trip. `t * p` is the
    # engine's column-major apply on both sides (C# Transform2D.cs:483 / Transform3D.cs:422, Kotlin `xform`) and the
    # bases are non-symmetric, so a transposed apply fails. The usage bits (DEFAULT on both sides for a math slot),
    # class_name (empty on both sides) and the GDScript twin's published shape are recorded as data. Every call is
    # well-typed, so neither side errors; the wrong-type refusal is math_probe E's cell, not this driver's.
    ("math_meta_probe", "math-meta-probe", "MATH_META", 600),
    # P5-321 (matrix 6.11): the bind / connect-flag parity cell — a fully bound one-argument Callable answers remaining
    # arity 0, bound count 1, calls through to 42 and is_valid(); a signal connected to a bound method delivers the
    # caller's amount first and the two bound tails after it; the four connect flags read back bit for bit;
    # CONNECT_ONE_SHOT fires once and drops the connection; call_deferred and CONNECT_DEFERRED deliver nothing in the
    # emitting frame and the same values later; a freed receiver makes the bound Callable invalid with arity 0 and the
    # engine drops its connection; and a CONNECT_PERSIST connection survives PackedScene.pack / ResourceSaver.save /
    # free / load / instantiate with its persist bit, its method and its two bound arguments while the connection
    # without that bit does not come back. These are shared assertions over the engine's own Callable and Object
    # channels: CallableCustomBind::call appends the binds after the caller's arguments
    # (core/variant/callable_bind.cpp:141-150), get_argument_count subtracts them (:94-100) and
    # get_bound_arguments_count adds them (:102-104); the flag values are core/object/object.h:356-359; ONE_SHOT
    # disconnects after the call (core/object/object.cpp:1303-1312), DEFERRED pushes to the MessageQueue (:1361-1362);
    # a freed object disconnects everything aimed at it (:2419-2427) so Callable::is_valid answers false
    # (core/variant/callable.cpp:150-155); SceneState keeps only CONNECT_PERSIST connections
    # (scene/resources/packed_scene.cpp:1241), stores the bind tail (:1255-1266, :1399-1404) and rebuilds it on
    # instantiate (:747-763). The remaining arity is asked of the script instance on both sides
    # (CSharpInstance::get_method_argument_count modules/mono/csharp_script.cpp:1736-1762 / Kotlin siGetMethodArgumentCount
    # KotlinScript.kt:1767-1787). The text writer's omission of `flags=` for a plain CONNECT_PERSIST connection
    # (scene/resources/resource_format_text.cpp:1824-1827, reader default :337) and the GDScript twin's bound method and
    # bound lambda are recorded as data. The Kotlin-closure face of 6.11(c) and the interrupted-emission cases E/F stay
    # in the Kotlin-only bind_probe: a throwing handler prints engine ERROR lines and C# reports an exception
    # differently, so neither is a shared cell.
    ("bind_meta_probe", "bind-meta-probe", "BIND_META", 600),
    # P5-322 (matrix 2.9): the property-accessor parity cell — an export carrying the author's own get()/set(value)
    # runs the setter on every engine write and the getter on every engine read, and the construction seed does not
    # run the setter at all (writes=0 at mount). These are shared assertions over the engine's own named-property
    # channel: C#'s generated trampolines spell `((AccessorMetaStore)godotObject).@hp`
    # (ScriptPropertiesGenerator.cs:374-419) so they go through the property, and a C# property initializer writes the
    # backing store directly; Kotlin's generated read/write go through the Kotlin property and the seed is skipped for
    # an accessor-backed export (script-tables.gradle.kts:7809, the flag documented at :1619-1627); GDScript's member
    # initializer does not call the setter either, which the twin in the same file anchors. The accessor-backed
    # exports still publish hint NONE / empty hint_string / empty class_name and Default|ScriptVariable usage
    # (ScriptPropertiesGenerator.cs:697), the same bits the GDScript twin answers. Three faces are language
    # differences and are recorded as data, never as a shared pass/fail: (1) revert — Kotlin answers
    # property_can_revert / property_get_revert with the declared literal, C# generates no revert override and
    # Object::property_can_revert (core/object/object.cpp:652-666) has no fallback to the script's default-value
    # table, so C# answers false/null; C#'s GetGodotPropertyDefaultValues (ScriptPropertyDefValGenerator.cs:374-402,
    # TOOLS-only) reaches the editor through CSharpScript::get_property_default_value (csharp_script.cpp:2860), not
    # this channel. (2) A get-only [Export] is a C# compile error (ScriptPropertyDefValGenerator.cs:158-176
    # ExportedPropertyIsWriteOnlyRule / ExportedMemberIsReadOnlyRule, ScriptPropertiesGenerator.cs:512-521), so the
    # read-only computed property is spelled without [Export] on the C# side; Kotlin's read-only export answers
    # Default|ScriptVariable = 4102 (STORAGE 2 | EDITOR 4 | SCRIPT_VARIABLE 4096, core/object/property_info.h:94-124)
    # while C# publishes no row for it in this build, so its usage reads null. (3) Both languages publish only their
    # exports in the editor, by different routes and with a different category label. Kotlin lists only @Export
    # properties (script-tables.gradle.kts:6949-6966) and names the leading category after the file
    # (withScriptCategories, KotlinScriptProperties.kt:1292-1314, :1301/:1304, via listedProperties
    # KotlinScriptMethods.kt:356). C# generates a row for EVERY compatible property and field, exported or not,
    # private or public (ScriptPropertiesGenerator.cs:120-130, no accessibility filter in
    # ExtensionMethods.cs:365-396) and stores them all in member_info (csharp_script.cpp:2226), but pushes only
    # `prop.exported` into exported_members_cache (:2228-2231); the official editor is a TOOLS build, so both
    # CSharpScript::get_script_property_list (:2953-2961) and CSharpInstance::get_property_list (:1587-1590) walk that
    # export-only cache, where the non-TOOLS branch (:2962-2976 / :1591-1594) would walk member_info. The category is
    # the CLASS name there (:2207-2209). The read path consults neither list: CSharpInstance::get (:1522-1582) still
    # runs the trampoline, so the non-exported accessor reads 100 through Object.get in C# and the Kotlin
    # @GodotRead getter now answers the same value. The reference-bearing accessor ownership composition (P5-103) and
    # the Inspector GUI edit of an accessor-backed export (P5-108) stay Kotlin-only evidence, not shared cells.
    ("accessor_meta_probe", "accessor-meta-probe", "ACCESSOR_META", 600),
    # P5-323 (matrix 2.11): the cross-script-call parity cell — a typed child borrow calls the sibling script's body
    # ("target attacks for 15"), a scriptless child is refused, a path lookup calls the target and refuses a missing
    # path / a scriptless node / a native Node / a node carrying a DIFFERENT script class, the native Node2D filter
    # accepts self and a parent path and refuses a plain Node and a missing path, a cross-script write is visible
    # through Object.get with the hit counter proving the calls ran on the live instance (hits=3), two borrows of one
    # node are the same instance rather than two copies, the self node borrows as its own class and not as the
    # sibling's, the typed getter answers ok/null/null, and a freed target stops resolving. These are shared assertions
    # over the engine's own node tree: Object.call reaches the caller, the caller borrows and calls directly, Object.get
    # reads the exported property. The two languages reach the same answers by different routes. C# hands back the
    # script class's OWN managed object — InteropUtils.UnmanagedGetManaged asks for the CSharpInstance's tied handle
    # first (GodotSharp/Core/NativeInterop/InteropUtils.cs:22-26), and that object was created as the script's CLR type
    # (Bridge/ScriptManagerBridge.cs:145/:158/:160, from CSharpInstance::_internal_new_managed,
    # modules/mono/csharp_script.cpp:1879-1900) — so `as CrossTarget` is ordinary CLR type identity, and the soft
    # getters are `GetNodeOrNull(path) as T` (NodeExtensions.cs:80-83) and a bounds-checked `GetChild(idx) as T`
    # (:126-130). Kotlin resolves the current scriptUser and checks the user's Kotlin type.
    # Wrong-type exceptions are checked by each caller. The shared driver compares the result,
    # base/leaf identity, bounds, script replacement and release with no language exemptions.
    ("cross_script_probe", "cross-script-probe", "CROSS_SCRIPT", 600),
    # P5-324 (matrix 6.2): the script-swap/reclaim parity cell. The matrix's C# column said only "GC 处理", a document
    # inference; this driver measures what actually happens. Shared assertions over the engine's own mount channel:
    # the first incarnation runs its lifecycle override once on tree entry, an `(object, name)` handle formed BEFORE
    # the swap re-resolves to the new script's body afterwards, the swapped-in instance is fresh (its own exported
    # defaults and its own hit counter) and its lifecycle override has NOT re-run, removing the script leaves the node
    # alive but answering nothing through has_method / get_script / Object.get / Callable.is_valid, and a remount
    # builds another fresh instance rather than restoring the old one. The swap itself is engine code in both
    # languages: Object::set_script memdeletes the incumbent ScriptInstance synchronously before instance_create and
    # never re-sends NOTIFICATION_READY (core/object/object.cpp), which is why the declared default — not the
    # lifecycle value — is the shared read after a swap. Every channel used is silent on refusal
    # (Object::_get_bind/_set_bind pass no r_valid, core/object/object.cpp:1756-1762; Callable::is_valid for a
    # name-keyed callable is get_object() && has_method(get_method()), core/variant/callable.cpp), and no call is made
    # through a handle whose method has gone away, so the driver prints zero engine ERROR lines in both variants.
    # The cell measured ZERO language differences (all eleven lines byte-identical), and the ownership count is part
    # of that: the matrix's "GC 处理" inference is corrected by measurement, because in 4.8 the Object keeps no
    # counted Ref<Script> of its own (core/object/object.h:451 is only `ScriptInstance *script_instance`;
    # Object::get_script answers script_instance->get_script(), core/object/object.cpp:1089-1091). The ONE counted
    # reference lives in the instance — CSharpInstance::script (modules/mono/csharp_script.h:374, taken at
    # csharp_script.cpp:2587) and Kotlin's ScriptInstanceData (KotlinScript.kt:1664-1671) — so SWAP_REFS asserts a
    # mount delta of 1 in both languages and SWAP_RELEASE asserts the synchronous return to baseline when the
    # instance goes. The GDScript twin's own set_script answers anchor the same contract in the engine's native
    # scripting language. The exception boundary (6.4) stays with fault_probe, whose Kotlin-ledger criteria C# cannot
    # spell; typed cross-script borrows are cross_script_probe's cell (2.11); closure ownership is signal_meta's (6.3).
    ("swap_probe", "swap-probe", "SWAP_", 600),
    ("ref_life_probe", "ref-life-probe", "REF2_", 600),
    # P5-326 (matrix 2.8): nullability. The C# rule is not "reference types may be null" as a language courtesy —
    # VariantUtils.ConvertToGodotObjectPtr returns IntPtr.Zero for a NIL Variant and for an OBJECT Variant whose id
    # is 0 (glue/GodotSharp/GodotSharp/Core/NativeInterop/VariantUtils.cs:495-501), and ConvertToGodotObject feeds
    # that straight into UnmanagedGetManaged (:503-505), so a reference-typed parameter receives null with no class
    # check at all. Kotlin instead promises non-null by default and refuses NIL on a non-null parameter; that
    # refusal, the `string` channel (ConvertToString maps NIL to "" at :507-512, not null) and the unpublished
    # `= null` default (ScriptMethodsGenerator.cs:355-356 always emits `defaultArguments: null`) are printed as
    # language differences. Nullable-object reception, the nullable return, the OBJECT-shaped metadata and the
    # GDScript twin are shared assertions in both languages.
    ("null_semantics_probe", "null-semantics-probe", "NULL_", 600),
    # P5-327 (matrix 6.3): connection identity and teardown order. The engine keys the slot map by the callable's
    # base comparator, so binds are ignored (core/object/object.cpp:1624-1632) and CONNECT_REFERENCE_COUNTED counts
    # instead of refusing (:1626-1628, :1717-1722); an incoming connection lives on the target object (:1641-1643),
    # which is why freeing the handler shrinks the emitter's list (~Object, :2419-2427) while freeing the emitter
    # leaves the handler's callable valid (:2402-2417). Those are shared assertions, measured as DELTAS over a
    # per-emitter baseline: C# self-connects an EventSignalMiddleman for every [Signal] when the instance is tied
    # (csharp_script.cpp:1429 -> :1949-1964, no flags), so its absolute connection count is one higher everywhere.
    # Method references must deduplicate within one instance. Independent captures remain distinct.
    ("signal_ownership_probe", "signal-ownership-probe", "OWN_", 600),
    # P5-328 (matrix 1.14): the typed singleton entry points. C# does not emit a Kotlin-shaped `object`: a singleton
    # becomes `static partial class` plus a separate `<Name>Instance` type and a lazily fetched `Singleton` property
    # (modules/mono/editor/bindings_generator.cpp:2183-2184, :4443-4453, :2316-2334, suffix "Instance" at :90), with
    # `is_singleton` read from the engine's own registry at generation time (:3896) and EditorInterface the only
    # compat singleton demoted to a normal class (:3911-3914, :5202-5204). Kotlin emits one `object` per singleton
    # holding the real engine id (NodeAccess.kt:12-16). The driver hands every engine-owned value IN from GDScript's
    # own singleton globals, so the cells compare reach and value, never an absolute id, path or project name — the
    # two projects are named differently and live in different directories. No GDScript twin class is needed: the
    # driver's own reads are the language-neutral witness.
    ("singleton_probe", "singleton-probe", "SINGLE_", 600),
    # P5-329 (matrix 1.3): the node transform surface. C# emits every member as a property whose body delegates to
    # the generated accessor method (modules/mono/editor/bindings_generator.cpp:2792-2827), typed from the getter's
    # return (:2733) with real_t -> float (:3745-3757), and the accessor ptrcalls where float is marshalled as
    # double (:4812-4817) — ONE channel per member. Kotlin's Node2D SPLITS: position/rotation/scale/globalPosition
    # are hand-written over a raw ptrcall (NodeAccess.kt:371-408, :660-676) while eight more properties and 34
    # functions are generated over Variant; Node3D is entirely generated. The channel cell measures whether the two
    # routes agree. The driver hands every engine-computed value IN from GDScript's own node reads and hangs the
    # store under a transformed parent so global != local; write/readback literals are exact in float32 because
    # both Node2D and Node3D cache rotation/scale/skew as members (scene/2d/node_2d.cpp:168-205,
    # scene/3d/node_3d.cpp:788-826). No GDScript twin class is needed.
    ("transform_probe", "transform-probe", "XFORM_", 600),
    # P5-330 (matrix 1.9): files and resources. The C# column said only "全", a document inference. C# emits
    # ResourceLoader/ResourceSaver as `static partial class` because the dump marks them singletons
    # (modules/mono/editor/bindings_generator.cpp:2183-2184) and FileAccess/DirAccess as `partial class : RefCounted`
    # carrying the dump's 26 and 14 static methods beside the instance ones; PackedStringArray maps to `string[]`
    # (INSERT_ARRAY :4986 -> INSERT_ARRAY_FULL :4964) where Kotlin answers List<String>. Kotlin emits the same split as
    # an `object : GodotObject()` for the two singletons and a `companion object` whose statics take an explicit
    # `owner: GodotScript` first, because a RefCounted handout needs somewhere to register its lease
    # (EngineCall.ownedRef). The ONE hand-written face is `ResourceLoader.Load<T>`:
    # Core/Extensions/ResourceLoaderExtensions.cs:25-28 is `(T)(object)Load(path, typeHint, cacheMode)` under
    # `where T : class`, and its own doc names InvalidCastException (:21-23). Kotlin has no generic load — `load`
    # answers `Resource?` and the generated downcast asks the engine's own class test (engine-api-stats.kt
    # asPackedSceneOrNull -> NodeAccess.isClassOf), so it answers null instead of throwing. FIO_CAST catches the
    # exception on the C# side, which makes the OBSERVABLE shared and the MECHANISM the recorded language difference.
    # The driver writes its own reference files (ref.txt/ref.bin/ref.csv/ref.var/refsub/inner.txt) with the same engine
    # calls and hands every read-back value IN, so no expectation is derived from the file the language under test just
    # wrote; the resource-metadata witnesses are read from the saved .tres AFTER the save because the uid is generated
    # per save. No cell prints an absolute path, a uid literal or a project name, and the scratch directory
    # (user://fio_probe, distinct from game_probe's) is wiped at both ends. Zero refusals are asked for: a failed
    # FileAccess::open is silent (core/io/file_access.cpp:160-185 unrefs, :187-195 records last_file_open_error) and
    # DirAccess::open prints only when create_for_path fails, returning nullptr silently for a missing directory
    # (core/io/dir_access.cpp:236-248, :250-258). The lease ledger (`owns=`) is Kotlin-only and stays with 6.1.
    ("fileio_probe", "fileio-probe", "FIO_", 600),
    # P5-331 (matrix 6.5): background loading threads. The C# column said only "引擎侧线程限制", a document inference,
    # and the evidence cell named only desktop:threaded_load — a Kotlin-only driver that measures
    # KotlinFormatLoader._load's thread and the binding's ledgers, never the language-facing threaded contract.
    # C# emits ResourceLoader as `static partial class` (modules/mono/editor/bindings_generator.cpp:2183-2184) with
    # `public enum ThreadLoadStatus : long` (:2259) whose common THREAD_LOAD_ prefix is stripped (:1457-1489
    # _determine_enum_prefix, :1522 snake_to_pascal_case) -> InvalidResource/InProgress/Failed/Loaded; Kotlin emits
    # `object ResourceLoader` and a `value class ThreadLoadStatus(val value: Long)` keeping the dump's suffixes
    # (engine-resourceloader.kt:21-29). All 15 of the dump's ResourceLoader methods are generated and all 15
    # (class, name, hash) triples were re-checked against the pinned dump with zero mismatches; the threaded subset
    # is load_threaded_request (enum::Error), load_threaded_get_status (nested enum + progress Array) and
    # load_threaded_get (Resource). THR_PROGRESS compares the engine's progress Array with the detached Kotlin
    # snapshot, and THR_PROGRESS_AFTER requires 0.0 and invalid status after the load token has been collected.
    # The engine semantics the cells lean on (core/io/resource_loader.cpp): CACHE_MODE_REUSE on a cached path never
    # reaches a worker (:800-810 sets THREAD_LOAD_LOADED and progress 1.0 from ResourceCache) while CACHE_MODE_IGNORE
    # always spawns one (:845 add_native_task) and answers a DISTINCT instance; collecting erases the user token
    # (:985-996) so afterwards status is INVALID_RESOURCE (:893-896) and get is an empty Ref (:941-948), both
    # print_verbose i.e. silent, and the scripting get wrapper SWALLOWS the error (core/core_bind.cpp:73-77).
    # Main-thread polling is explicitly supported (:917-927 get_status, :963-981 get), so the driver measures BOTH
    # userland patterns: engine-frame polling for request/status/progress/get and the language's own bounded
    # synchronous loop for spin/sub/missing/cache/script. THR_SUB passes use_sub_threads = true (LOAD_THREAD_DISTRIBUTE).
    # ONE refusal pair is asked for: the missing-file cell. It is NOT _load's `Resource file not found` (:325) —
    # the base recognize_path matches by extension (:62-80) so the text loader claims .tres, :285-288 sets
    # found = true and :317 ERR_FAIL_COND_V_MSG(found, …) fires first. Measured: `Cannot open file '<path>'.`
    # (scene/resources/resource_format_text.cpp:1404) + `Failed loading resource: <path>.` (:317), pinned in
    # dev.expected_errors and counted in dev.RELEASE_ERROR_LINES. The driver saves its OWN .tres
    # references and hands every expected integer, name and instance id IN, wipes user://thr_probe (distinct from
    # fileio_probe's and game_probe's) at both ends, and prints no absolute path or project name. The Kotlin loader's
    # worker-thread identity itself stays with desktop:threaded_load, which measures it quantitatively.
    ("threaded_probe", "threaded-probe", "THR_", 600),
    # P5-333 (matrix 1.8): the input parity cell over the 19-class input family. The C# generation mechanism is
    # MEASURED from the shipped GodotSharp.dll (offline metadata reader, logs/qoder-parity/p5333-csharp-face.json)
    # and cited against the peer checkout's bindings_generator.cpp: singletons are `public static partial class`
    # with NO base class (:2182-2194) plus a `Singleton` accessor of type <Name>Instance (:2316-2334, :4443-4453);
    # properties become static typed via the getter's return cs_type (:2775-2789); scalar widths come from the
    # dump's meta (:3697-3757: int32->int, char32/int64->long, float->float) EXCEPT typed-array returns
    # (:4095-4097, :4794 INSERT_INT_TYPE int->Int32) and packed arrays (:4979 PackedInt32Array->int[]);
    # Input.MouseMode collides with the MouseMode property so the enum TYPE is Input.MouseModeEnum (:4351-4357),
    # InputEventMIDI/MIDIMessage rename to InputEventMidi/MidiMessage (naming_utils.cpp:145-190), KEY_0 becomes
    # Key.Key0 while KEY_A becomes A on both sides (:1457-1525 digit rule). The five virtuals (_Input,
    # _ShortcutInput, _UnhandledKeyInput, _UnhandledInput, Control._GuiInput) are engine-declared
    # (node.h:441-444, control.h:501) and the ENGINE turns processing on at NOTIFICATION_READY
    # (node.cpp:255-270), not the binding. Headless engine facts the driver orders around: get_joy_name's
    # non-const HashMap operator[] inserts a default entry (input.cpp:627-630, hash_map.h:572-580) so it runs
    # FIRST and silences get_joy_guid/get_joy_info's ERR_FAIL_COND_V (:2408-2416); action_add_event normalizes
    # device 0 to DEVICE_ID_KEYBOARD (input_map.cpp:203-215) so event_is_action gets a SECOND identical probe;
    # accumulate mutates so as_text/is_match are read first; one event object per parse (input.cpp:1648) so every
    # release edge is a duplicate(); GUI presses need push_input(e, true) (viewport.cpp:3520-3584). Zero refusals
    # asked for; every engine-owned value is handed IN by the GDScript twin.
    ("input_probe", "input-probe", "INPUT_", 600),
    # P5-334 (matrix 1.5): the animation parity cell over the 33-class animation family (30 Animation* +
    # AnimatedSprite2D/3D + SpriteFrames; 580 members, 570 generated, 10 skipped). The C# generation mechanism is
    # MEASURED from the shipped GodotSharp.dll (offline metadata reader, logs/qoder-parity/p5334-csharp-face.json)
    # and cited against the peer checkout's bindings_generator.cpp: ten enum TYPES take an `Enum` suffix because
    # the PascalCase name collides with a property of the same name (:4351-4357) — Animation.LoopModeEnum,
    # AnimationNodeAnimation.PlayModeEnum, BlendSpace1D/2D.BlendModeEnum+SyncModeEnum, OneShot.MixModeEnum,
    # StateMachine.StateMachineTypeEnum, Transition.SwitchModeEnum+AdvanceModeEnum; the other 17 keep the bare name.
    # Six typedarray::StringName answers become Array<StringName> (:4095-4097, :4794) where Kotlin still emits
    # List<Any?> — the P5-332(b) gap, witnessed six times by this row; four packed answers become string[]/float[]
    # (:4979). Scalar widths come from the dump's meta (:3697-3757), so FOUR of the eight probed slots narrow to
    # float in C# (Animation.Step, track_get_key_transition, AnimationPlayer.SpeedScale/GetPlayingSpeed) and four
    # keep Kotlin's Double width. AnimationNodeExtension's two statics become `public static` plus a
    # ReadOnlySpan<float> overload (:2393-2405, :4959-4975); 41 compat-carrying methods give C# 15 extra overloads,
    # four of them same-arity type pairs (SetCurrentAnimation/SetAssignedAnimation/SetAutoplay StringName vs string,
    # SetTreeRoot AnimationRootNode vs AnimationNode). The row's NAMED GAP: all ten skipped virtuals are
    # `public virtual` + `return default;` in C# (:3090-3092, :3104-3113) and emitted NOWHERE in Kotlin, so
    # kotlin_virtual compares only the engine's REGISTRATION predicates (has_method false, listed once, flags
    # 12/8/136) which both languages can reach. Headless engine facts the driver orders around: track_move_up(p)
    # swaps with p+1 and track_move_down(p) with p-1 (animation.cpp:4020-4060) — the opposite of the intuitive
    # reading; every track readback is captured BEFORE remove_track/clear (ERR_FAIL_UNSIGNED_INDEX_V at
    # animation.cpp:1042); Animation.clear() also resets length and loop_mode; BlendTree's built-in "output" node
    # makes get_node_list() return anim,output (animation_blend_tree.cpp:1545); set_autoplay WARNs on a tree-resident
    # player (animation_player.cpp:784-789) so the readback uses a detached one; BlendSpace2D names every point
    # (animation_blend_space_2d.cpp:75) and sets auto_triangles=false before add_triangle; the extension statics
    # ERR_FAIL unless node_info has exactly six floats (animation_node_extension.cpp:48-77). Zero refusals asked
    # for; every engine-computed float is handed IN by the GDScript twin and answered with a boolean.
    ("animation_probe", "animation-probe", "ANIM_", 600),
    # P5-335 (matrix 1.6): the physics parity cell — Area2D/Area3D signal families with the object parameter
    # readable, CharacterBody2D/3D move_and_slide details, the body property accessors and PhysicsMaterial
    # friction/bounce, over the engine's real physics step in both languages.
    ("physics_probe", "physics-probe", "PHYS_", 600),
    ("logger_virtuals_probe", "logger-virtuals-probe", "LOGGER_VIRTUALS_", 600),
    ("audio_stream_virtuals_probe", "audio-stream-virtuals-probe", "AUDIO_STREAM_VIRTUALS_", 600),
    ("video_stream_virtuals_probe", "video-stream-virtuals-probe", "VIDEO_STREAM_VIRTUALS_", 600),
    ("mixer_post_process_probe", "mixer-post-process-reference", "MIXER_POST_PROCESS", 600),
    ("window_minimum_probe", "window-minimum-reference", "WINDOW_MINIMUM", 600),
    ("skeleton_modifier_reference_probe", "skeleton-modifier-reference", "SKELETON_REFERENCE_", 600),
    ("skeleton_modification_2d_reference_probe", "skeleton-modification-2d-reference", "SKELETON_2D_REFERENCE_", 600),
    ("engine_profiler_reference_probe", "engine-profiler-reference", "ENGINE_PROFILER_REFERENCE_", 600),
    ("label_bidi_reference_probe", "label-bidi-reference", "LABEL_BIDI_REFERENCE_", 600),
]
DEBUGGER_SCENES = {"engine_profiler_reference_probe"}
EXTRA_SCENES = ["room_a.tscn", "room_b.tscn"]

# Reviewed paired observations, in driver order. Keep fixed regressions here even after both sides agree.
TRACE_PATH = ROOT / "parity/csharp_trace_contracts.json"
TRACE_CONTRACTS = json.loads(TRACE_PATH.read_text(encoding="utf-8"))

REFERENCE_LIFECYCLES = {
    "logger_virtuals_probe": ("LOGGER_VIRTUALS_RELEASE", "LOGGER_VIRTUALS_CONCURRENT workers=2 receiver=48 twin=48 exact=true"),
    "audio_stream_virtuals_probe": ("AUDIO_STREAM_VIRTUALS_RELEASE", "AUDIO_STREAM_VIRTUALS_CALLBACKS starts=1 stops=1 seeks=1"),
    "video_stream_virtuals_probe": ("VIDEO_STREAM_VIRTUALS_RELEASE", "VIDEO_STREAM_VIRTUALS_UPDATES updates=2 zero_delta=true finished=1"),
}


def unexpected_trace_difference(scene, csharp, kotlin):
    """Require the full ordered contract, including repeated markers and omissions on both sides."""
    required = TRACE_CONTRACTS.get(scene, ())
    markers = {line.partition(" ")[0] for pair in required for line in pair}
    cursor = 0
    for index, (cs, kt) in enumerate(zip_longest(csharp, kotlin), start=1):
        if cs is None or kt is None:
            return {"row": index, "csharp_count": len(csharp), "kotlin_count": len(kotlin)}
        if cs.partition(" ")[0] in markers or kt.partition(" ")[0] in markers:
            expected = required[cursor] if cursor < len(required) else None
            if [cs, kt] != expected:
                # A managed wrapper may already have been collected by the observation frame.
                release = REFERENCE_LIFECYCLES.get(scene, (None,))[0]
                if not (release and expected == [f"{release} immediate=false", f"{release} immediate=true"]
                        and cs == kt == f"{release} immediate=true"):
                    return {"row": index, "csharp": cs, "kotlin": kt, "expected": expected}
            cursor += 1
        elif cs != kt:
            return {"row": index, "csharp": cs, "kotlin": kt}
    if cursor < len(required):
        return {"missing": required[cursor]}
    return None


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command, log, *, cwd=None, env=None, timeout=900):
    started = time.time()
    status = ""
    try:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=timeout)
        code, output = result.returncode, result.stdout
    except subprocess.TimeoutExpired as error:
        code, output = 124, (error.stdout or b"").decode(errors="replace")
        status = f"\n[timeout after {timeout}s]"
    log.write_text(f"$ {' '.join(str(c) for c in command)}\n{output}{status}\n[exit {code}]\n")
    return code, output, round(time.time() - started, 1)


def provenance(archive):
    release = json.loads(RELEASE.read_text())
    asset = next(a for a in release["assets"] if a["name"] == ZIP.name)
    actual = sha256(archive)
    record = {"asset": ZIP.name, "release": release["html_url"], "release_date_utc": release.get("release_date_utc") or release["published_at"][:10],
              "published_size": asset["size"], "published_digest": asset["digest"],
              "local_size": archive.stat().st_size, "local_sha256": actual, "download_url": asset["browser_download_url"]}
    record["matches"] = asset["digest"] == "sha256:" + actual and asset["size"] == record["local_size"]
    if not record["matches"]:
        raise SystemExit(f"provenance: {ZIP.name} does not match the published digest: {record}")
    return record


def unpack(archive, record):
    editor_dir = WORK / "editor"
    marker = editor_dir / "SOURCE_SHA256"
    app = editor_dir / "Godot_mono.app"
    if not (marker.exists() and marker.read_text().strip() == record["local_sha256"] and app.exists()):
        if editor_dir.exists():
            shutil.rmtree(editor_dir)
        editor_dir.mkdir(parents=True)
        # `ditto -x -k` keeps the bundle's symlinks, permissions and code signature as Finder would.
        subprocess.run(["ditto", "-x", "-k", str(archive), str(editor_dir)], check=True)
        marker.write_text(record["local_sha256"] + "\n")
    code, out, _ = run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)], LOGS / "csharp-reference-codesign.log")
    if code != 0:
        raise SystemExit("Godot .NET codesign check failed; see csharp-reference-codesign.log")
    signer = subprocess.run(["codesign", "-dv", "--verbose=2", str(app)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    authority = [line.split("=", 1)[1] for line in signer.splitlines() if line.startswith("Authority=")]
    team = next((line.split("=", 1)[1] for line in signer.splitlines() if line.startswith("TeamIdentifier=")), "")
    binary = app / "Contents" / "MacOS" / "Godot"
    expected_version = LOCK["godot_release"].replace("-", ".") + ".mono.official." + LOCK["engine_commit"][:9]
    version = subprocess.check_output([str(binary), "--headless", "--version"], text=True).strip()
    if version != expected_version:
        raise SystemExit(f"Expected {expected_version}, got {version!r}")
    return binary, {"codesign_verify_exit": code, "authority": authority, "team": team, "version": version,
                    "binary_sha256": sha256(binary)}


def prepare_project(binary):
    project = WORK / "project"
    if project.exists():
        shutil.rmtree(project)
    shutil.copytree(SOURCE, project, ignore=shutil.ignore_patterns(".godot", "bin", "obj", "scene"))
    scene_dir = project / "scene"
    scene_dir.mkdir()
    changes = []
    for scene, *_ in PROBES:
        for suffix in (".gd", ".tscn"):
            text = (DRIVERS / (scene + suffix)).read_text()
            if suffix == ".gd":
                def swap(match):
                    name = match.group(1)
                    if name not in SCRIPTS:
                        raise SystemExit(f"{scene}.gd loads res://scripts/{name}.kt, which has no C# counterpart")
                    return f"res://scripts/{SCRIPTS[name]}.cs"
                text, count = re.subn(r"res://scripts/([a-z0-9_]+)\.kt", swap, text)
                changes.append({"file": scene + ".gd", "script_paths_swapped": count})
            (scene_dir / (scene + suffix)).write_text(text)
    for name in EXTRA_SCENES:
        shutil.copy2(DRIVERS / name, scene_dir / name)
    result = (DRIVERS / "probe_result.gd").read_text()
    patched = result.replace("var probe = KotlinScript.new()", 'var probe = ClassDB.instantiate("KotlinScript")')
    if patched == result:
        raise SystemExit("probe_result.gd: the KotlinScript line moved; update the copy rule")
    (scene_dir / "probe_result.gd").write_text(patched)
    changes.append({"file": "probe_result.gd", "rule": "KotlinScript.new() -> ClassDB.instantiate(\"KotlinScript\") on the "
                    "branch taken only when GODOT_KOTLIN_PROBE names the scene (never set here)"})
    nupkgs = binary.parent.parent / "Resources" / "GodotSharp" / "Tools" / "nupkgs"
    (project / "nuget.config").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n  <packageSources>\n    <clear />\n'
        f'    <add key="GodotSharp" value="{nupkgs}" />\n  </packageSources>\n</configuration>\n')
    return project, changes


def dotnet_env():
    env = os.environ.copy()
    env.update({"NUGET_PACKAGES": str(WORK / "nuget-packages"), "DOTNET_CLI_HOME": str(WORK / "dotnet-home"),
                "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_SKIP_FIRST_TIME_EXPERIENCE": "1",
                "DOTNET_ROOT": str(DOTNET.parent), "PATH": f"{DOTNET.parent}:{env.get('PATH', '')}"})
    env.pop("GODOT_KOTLIN_PROBE", None)
    return env


def prefixed(text, prefix):
    return [line for line in text.splitlines() if line.startswith(prefix)]


def kotlin_runtime_hashes(dev):
    return {
        "engine_sha256": sha256(dev.ENGINE),
        "deployed_library_sha256": sha256(dev.DEPLOYED),
        "built_library_sha256": sha256(dev.BUILT) if dev.BUILT.is_file() else None,
    }


def save_report(report):
    (LOGS / "csharp-reference.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


EDITOR_WARNING_TRACE = [
    "CSHARP_EDITOR_WARN initial=clean callback=true",
    "CSHARP_EDITOR_WARN label=edited warning=true callback=true",
    "CSHARP_EDITOR_WARN label=from-scene warning=false callback=true",
    "CSHARP_EDITOR_WARN label=edited warning=true callback=true",
    "CSHARP_EDITOR_WARN label=from-scene warning=false callback=true",
    "CSHARP_EDITOR_WARN native_packed=true",
    "CSHARP_EDITOR_WARN_RESULT failures=0",
]


def editor_warning_project(project, script_path):
    plugin = project / "addons" / "configuration_warning_probe"
    plugin.mkdir(parents=True)
    shutil.copy2(ROOT / "parity" / "csharp-editor" / "probe.gd", plugin / "probe.gd")
    (plugin / "plugin.cfg").write_text('[plugin]\nname="Configuration warning probe"\nscript="probe.gd"\n')
    with (project / "project.godot").open("a") as settings:
        settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/configuration_warning_probe/plugin.cfg")\n')
    scene = project / "configuration_warning.tscn"
    scene.write_text(
        '[gd_scene format=3]\n\n'
        f'[ext_resource type="Script" path="{script_path}" id="1"]\n\n'
        '[node name="WarningProbe" type="Node2D"]\n\n'
        '[node name="Tool" type="Node2D" parent="."]\nscript = ExtResource("1")\nlabel = "from-scene"\n')
    return "res://configuration_warning.tscn"


def stage_kotlin_extension(kotlin, script, dev):
    for source in (dev.DEPLOYED, dev.PROJECT / "addons/godot-kotlin/godot_kotlin.gdextension",
                   dev.PROJECT / "scripts" / script):
        target = kotlin / source.relative_to(dev.PROJECT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def kotlin_instance_cleanup(output):
    rows = prefixed(output, "[godot-kotlin] script counters: ")
    ledger = dict(re.findall(r"\b(\w+)=(\d+)\b", rows[0])) if len(rows) == 1 else {}
    return {key: ledger.get(key) for key in EXPECTED_KOTLIN_CLEANUP}


EXPECTED_KOTLIN_CLEANUP = {"instance_create": "1", "instance_free": "1", "instances_alive": "0",
                           "pending_release": "0", "owned_live": "0", "script_refs_held": "0"}


def compare_mixed_debugger(binary, project, env, dev):
    mixed = WORK / "mixed-debugger"
    if mixed.exists():
        shutil.rmtree(mixed)
    shutil.copytree(project, mixed)
    stage_kotlin_extension(mixed, "debug_store.kt", dev)
    for extension in ("gd", "tscn"):
        shutil.copy2(ROOT / "parity" / "csharp-mixed-debug" / f"probe.{extension}",
                     mixed / f"mixed_debug_probe.{extension}")
    prep = LOGS / "csharp-reference-mixed-debugger-import.log"
    cmd = [str(binary), "--headless", "--path", str(mixed)]
    warm_code, warm_out, warm_secs = run([*cmd, "--import", "--quit-after", "120"], prep, env=env, timeout=120)
    report = {"import_exit": warm_code, "import_seconds": warm_secs,
              "kotlin_library_sha256": sha256(dev.DEPLOYED),
              "import_diagnostics": dev.engine_diagnostic_lines(warm_out), "passed": False}
    if warm_code or report["import_diagnostics"]:
        return report
    log = LOGS / "csharp-reference-mixed-debugger.log"
    code, output, seconds = run([*cmd, "--quit-after", "600", "res://mixed_debug_probe.tscn"], log, env=env, timeout=45)
    trace = prefixed(output, "CSHARP_MIXED")
    diagnostics = dev.engine_diagnostic_lines(output)
    cleanup = kotlin_instance_cleanup(output)
    report.update(exit=code, seconds=seconds, trace=trace, diagnostics=diagnostics,
                  kotlin_cleanup=cleanup, log=str(log.relative_to(ROOT)))
    report["passed"] = (code == 0 and not diagnostics and trace[-1:] == ["CSHARP_MIXED_RESULT failures=0"]
                        and "CSHARP_MIXED_AFTER kotlin_empty=true" in trace and cleanup == EXPECTED_KOTLIN_CLEANUP)
    return report


IMPORT_EDITOR_TRACE = [
    "CSHARP_IMPORT initial=hello valid_artifact=true generated_file=true",
    "CSHARP_IMPORT changed_options=HELLO! valid_artifact=true generated_file=true",
    "CSHARP_IMPORT changed_source=WORLD! valid_artifact=true generated_file=true",
    "CSHARP_IMPORT platform_variants=2 selected=MACOS_ONLY fallback=false",
    "CSHARP_IMPORT unregistered=true",
    "CSHARP_IMPORT_RESULT failures=0",
]


def check_import_export_packs(engine, imported, lang, env, dev):
    """Pack real importer outputs without loading language plugins into the target runtime."""
    source = "editor_import_platform_output.kimp"
    metadata = configparser.ConfigParser(interpolation=None)
    metadata.read(imported / (source + ".import"))
    paths = {tag: json.loads(metadata["remap"][f"path.{tag}"]).removeprefix("res://")
             for tag in ("macos", "windows")}
    presets = (("macOS", "macos", "universal"), ("Windows Desktop", "windows", "x86_64"), ("Linux", "linux", "x86_64"))
    results = {}
    with tempfile.TemporaryDirectory(prefix="import-export-", dir=WORK) as scratch:
        project = Path(scratch) / "project"
        project.mkdir()
        (project / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Import pack selection"\n')
        for name in (source, source + ".import", *paths.values()):
            destination = project / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(imported / name, destination)
        (project / "export_presets.cfg").write_text("".join(
            f'[preset.{i}]\nname="{tag}"\nplatform="{platform}"\nexport_filter="resources"\n'
            f'export_files=PackedStringArray("res://{source}")\ninclude_filter=""\nexclude_filter=""\n'
            f'[preset.{i}.options]\nbinary_format/architecture="{arch}"\n'
            for i, (platform, tag, arch) in enumerate(presets)))
        for _, tag, _ in presets:
            output = Path(scratch) / f"{tag}.zip"
            log = LOGS / f"csharp-reference-import-pack-{lang}-{tag}.log"
            code, text, _ = run([str(engine), "--headless", "--path", str(project), "--export-pack", tag, str(output)],
                                log, env=env, timeout=120)
            row = {"exit": code, "diagnostics": dev.engine_diagnostic_lines(text), "passed": False}
            results[tag] = row
            if code or row["diagnostics"] or not zipfile.is_zipfile(output):
                continue
            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
                if source + ".import" not in names:
                    continue
                sidecar = configparser.ConfigParser(interpolation=None)
                sidecar.read_string(archive.read(source + ".import").removesuffix(b"\0").decode())
                selected = {key: json.loads(value) for key, value in sidecar["remap"].items()
                            if key == "path" or key.startswith("path.")}
                expected = paths.get(tag)
                packed = sorted(names.intersection(paths.values()))
                payload_matches = expected is None or (expected in names and
                    archive.read(expected) == (imported / expected).read_bytes())
                row.update(remap=selected, packed_variants=packed, source_payload_matches=payload_matches,
                           packed_sha256=hashlib.sha256(archive.read(expected)).hexdigest() if expected in names else None,
                           passed=source not in names and payload_matches and
                           selected == ({f"path.{tag}": "res://" + expected} if expected else {}) and
                           packed == ([expected] if expected else []))
    return results


def compare_import_metadata_widths(binary, project, env, dev):
    result = {}
    probe = (ROOT / "parity/editor-import-metadata-widths/probe.gd").read_text()
    for lang, engine, fixture in (("csharp", binary, "TextImporter.cs"),
                                  ("kotlin", dev.ENGINE, "kotlin_import_plugin.kt")):
        with tempfile.TemporaryDirectory(prefix="godot-import-widths-") as scratch:
            workspace = Path(scratch).resolve() / "project"
            if lang == "csharp":
                shutil.copytree(project, workspace)
            else:
                workspace.mkdir()
                (workspace / "project.godot").write_text("config_version=5\n")
                stage_kotlin_extension(workspace, fixture, dev)
                warmup = LOGS / "csharp-reference-import-metadata-warmup.log"
                code, output, _ = run([str(engine), "--headless", "--path", str(workspace), "--import",
                                       "--quit-after", "120"], warmup, env=env, timeout=60)
                diagnostics = dev.engine_diagnostic_lines(output)
                if code or diagnostics:
                    result[lang] = {"passed": False, "warmup_exit": code, "diagnostics": diagnostics,
                                    "log": warmup.name}
                    continue
            plugin = workspace / "addons/import_metadata_probe"
            plugin.mkdir(parents=True)
            (plugin / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{fixture}"))
            (plugin / "plugin.cfg").write_text('[plugin]\nname="Import metadata probe"\nscript="probe.gd"\n')
            with (workspace / "project.godot").open("a") as settings:
                settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/import_metadata_probe/plugin.cfg")\n')
            (workspace / "reference.widealpha").write_text("alpha\n")
            (workspace / "reference.widebeta").write_text("beta\n")
            (workspace / "import-width-symbol.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"><rect width="2" height="2"/></svg>')
            log = LOGS / f"csharp-reference-import-metadata-widths-{lang}.log"
            code, output, seconds = run(
                [str(engine), "--headless", "--editor", "--disable-crash-handler", "--path", str(workspace),
                 "--max-fps", "60", "--quit-after", "1800"], log, env=env, timeout=40)
            _, first_phase, remaining = output.partition("IMPORT_WIDTHS_PHASE ordinary")
            trace = prefixed(first_phase + remaining, "IMPORT_WIDTHS_")
            diagnostics = dev.engine_diagnostic_lines(output)
            cases = [("ordinary", ["widealpha", "widebeta"], 7)]
            if lang == "kotlin":
                cases += [(label, ["widebeta", "widealpha"], 0) for label in ("positive", "negative")]
            cases.append(("recovered", ["widebeta", "widealpha"], 2147483647))
            expected = []
            for label, order, version in cases:
                expected += [f"IMPORT_WIDTHS_PHASE {label}", *(f"IMPORT_WIDTHS_VISIT {item}" for item in order),
                             f"IMPORT_WIDTHS_STEP {label} alpha={version} beta=11 artifacts=true"]
            expected.append("IMPORT_WIDTHS_PRESETS default labels=Default passed=true")
            if lang == "kotlin":
                expected.extend(f"IMPORT_WIDTHS_PRESETS {label} labels=Default passed=true" for label in ("positive", "negative"))
            expected.extend(("IMPORT_WIDTHS_PRESETS recovered labels=Plain,Shout passed=true",
                             "IMPORT_WIDTHS_RESULT failures=0"))
            cleanup = kotlin_instance_cleanup(output) if lang == "kotlin" else None
            released = cleanup is None or (
                cleanup["instance_create"] == cleanup["instance_free"] == "2" and all(
                    cleanup[key] == "0" for key in ("instances_alive", "pending_release", "owned_live", "script_refs_held")
                )
            )
            result[lang] = {"exit": code, "seconds": seconds, "trace": trace,
                            "diagnostics": diagnostics, "cleanup": cleanup, "log": log.name,
                            "passed": code == 0 and trace == expected and not diagnostics and released}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_typed_editor_import(binary, project, env, dev):
    name = "typed-editor-import"
    expected_error = "ERROR: Error importing 'res://reference.r144schema'."
    scripts = {"kotlin": "kotlin_typed_editor_import.kt", "csharp": "TypedEditorImportReference.cs"}
    expected = [
        "CSHARP_TYPED_EDITOR_IMPORT_SHARED preset=true metadata=true artifact=true empty=true visible=true "
        "rejected=true restored=true hidden=true cleanup=true",
        "CSHARP_TYPED_EDITOR_IMPORT_RESULT failures=0",
    ]

    def prepare(workspace):
        (workspace / "reference.r144schema").write_text("example\n")
        (workspace / "malformed.r144schema").write_text("invalid\n")
        (workspace / "typed-import-dock.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"><rect width="2" height="2"/></svg>')

    probe = (ROOT / "parity/typed-editor-import/probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
                                       editor_flags=("--disable-crash-handler",), probe_source=probe)
    for language in scripts:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        output = (LOGS / trial["log"]).read_text()
        _, begin, after = output.partition("TYPED_IMPORT_EXPECTED_INVALID_BEGIN")
        expected_interval, end, _ = after.partition("TYPED_IMPORT_EXPECTED_INVALID_END")
        trial["expected_reimport_errors"] = [line for line in trial["diagnostics"] if line == expected_error]
        trial["diagnostics"] = [line for line in trial["diagnostics"] if line != expected_error]
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected and not trial["diagnostics"]
                           and bool(begin and end) and trial["expected_reimport_errors"] == [expected_error]
                           and expected_interval.count(expected_error) == 1)
        if language == "kotlin":
            trial["passed"] = trial["passed"] and trial["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for language, trial in result.items() if language in scripts)
    return result


def compare_editor_import_math_options(engine, project, env, dev, languages=("csharp", "kotlin")):
    name = "editor-import-vector2i"
    scripts = {"csharp": "EditorImportVectorReference.cs", "kotlin": "kotlin_editor_import_vector.kt"}
    expected = [
        "CSHARP_EDITOR_IMPORT_VECTOR2I_EXTENSIONS packed=true",
        "CSHARP_EDITOR_IMPORT_VECTOR2I default=true first=true vector=true inspector=true refused=true recovered=true cleanup=true",
        "CSHARP_EDITOR_IMPORT_VECTOR2I_RESULT failures=0",
    ]

    def prepare(workspace):
        (workspace / "tiles.r190crop").write_text("fixture\n")
        (workspace / "park.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"/>')
        if (workspace / "scripts/kotlin_scene_vector_refusal.kt").exists():
            (workspace / "scene.r190scene").write_text("fixture\n")

    probe = (ROOT / "parity/editor-import-vector2i/probe.gd").read_text()
    scene = ROOT / "test-project/scripts/kotlin_scene_vector_refusal.kt"
    extra = (scene.name,) if scene.is_file() else ()
    result = run_editor_asset_workflow(engine, project, env, dev, name, scripts, prepare,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe, extra_kotlin_scripts=extra)
    record_editor_artifacts(result, name, "artifact-*.png")
    for language in languages:
        trial = result.get(language)
        if not trial or trial.get("warmup_exit") != 0 or "trace" not in trial:
            return result
        raw = (LOGS / trial["log"]).read_text()
        expected_error = "ERROR: Error importing 'res://tiles.r190crop'."
        before, begin, tail = raw.partition("VECTOR2I_EXPECTED_INVALID_BEGIN")
        interval, end, after = tail.partition("VECTOR2I_EXPECTED_INVALID_END")
        trial["expected_refusal"] = bool(begin and end) and interval.count(expected_error) == 2
        trial["diagnostics"] = dev.export_log_errors(before + after)
        trial["expected_refusal_diagnostics"] = dev.export_log_errors(interval)
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected and trial["expected_refusal"]
            and trial["expected_refusal_diagnostics"] == [expected_error, expected_error]
            and not trial["diagnostics"] and len(trial["artifacts"]) == 3)
        if language == "kotlin":
            trial["metadata"] = prefixed(raw, "KOTLIN_EDITOR_IMPORT_VECTOR2I_METADATA")
            trial["math_refusal"] = prefixed(raw, "KOTLIN_EDITOR_IMPORT_MATH_REFUSAL")
            trial["scene_refusal"] = prefixed(raw, "KOTLIN_SCENE_IMPORT_MATH_SCHEMA_REFUSAL")
            trial["scene_extensions"] = prefixed(raw, "KOTLIN_SCENE_VECTOR2I_EXTENSIONS")
            wanted = dict(EXPECTED_KOTLIN_CLEANUP)
            if extra:
                wanted.update(instance_create="2", instance_free="2")
                trial["passed"] = (trial["passed"]
                    and trial["scene_refusal"] == ["KOTLIN_SCENE_IMPORT_MATH_SCHEMA_REFUSAL atomic=true cleanup=true"]
                    and trial["scene_extensions"] == ["KOTLIN_SCENE_VECTOR2I_EXTENSIONS packed=true typed=true"])
            trial["passed"] = (trial["passed"] and trial["cleanup"] == wanted
                and trial["metadata"] == ["KOTLIN_EDITOR_IMPORT_VECTOR2I_METADATA typed=true"]
                and trial["math_refusal"] == ["KOTLIN_EDITOR_IMPORT_MATH_REFUSAL before_dispatch=true schema_atomic=true"])
    result["passed"] = all(result[language]["passed"] for language in languages)
    if result["passed"] and len(languages) == 2:
        result["artifacts_match"] = result["csharp"]["artifacts"] == result["kotlin"]["artifacts"]
        result["passed"] = result["artifacts_match"]
    return result


def compare_scene_format_import_options(engine, project, env, dev, languages=("csharp", "kotlin")):
    name = "scene-format-import-options"
    scripts = {"csharp": "SceneFormatImportOptionsReference.cs", "kotlin": "kotlin_scene_format_options.kt"}
    expected = [
        "CSHARP_SCENE_FORMAT_IMPORT_OPTIONS_SHARED types=true first=true duplicate=true wide=true overflow=true visible=true "
        "hidden=true changed=true cleanup=true",
        "CSHARP_SCENE_FORMAT_IMPORT_OPTIONS_RESULT failures=0",
    ]

    def prepare(workspace):
        for name in ("visible", "hidden", "duplicate", "wide_flags", "overflow"):
            (workspace / f"{name}.r156scene").write_text("scene\n")
        (workspace / "park.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"/>')

    probe = (ROOT / "parity/scene-format-import-options/probe.gd").read_text()
    result = run_editor_asset_workflow(engine, project, env, dev, name, scripts, prepare,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe)
    record_editor_artifacts(result, name, ".godot/imported/*.r156scene-*.scn")
    for language in languages:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected
            and not trial["diagnostics"] and len(trial["artifacts"]) == 5)
        if language == "kotlin":
            trial["passed"] = trial["passed"] and trial["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(result[language]["passed"] for language in languages)
    if result["passed"] and len(languages) == 2:
        result["scene_names_match"] = [item["name"] for item in result["csharp"]["artifacts"]] == [
            item["name"] for item in result["kotlin"]["artifacts"]]
        result["passed"] = result["scene_names_match"]
    return result


def compare_editor_companion_import(engine, project, env, dev, languages=("csharp", "kotlin")):
    name = "editor-companion-import"
    scripts = {"csharp": "EditorCompanionImportReference.cs", "kotlin": "kotlin_editor_companion_import.kt"}
    expected = [
        "CSHARP_EDITOR_COMPANION_IMPORT_SHARED initial=true late=true signals=true composed=true "
        "metadata=true artifact=true rejected=true cleanup=true reload=true",
        "CSHARP_EDITOR_COMPANION_IMPORT_RESULT failures=0",
    ]

    def prepare(workspace):
        (workspace / "manifest.r153manifest").write_text("idle\n")
        (workspace / "payload.r153payload").write_text("body\n")

    probe = (ROOT / "parity/editor-companion-import/probe.gd").read_text()
    result = run_editor_asset_workflow(engine, project, env, dev, name, scripts, prepare,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe)
    for language in languages:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        log = (LOGS / trial["log"]).read_text()
        legacy = "COMPANION_KOTLIN_LEGACY_LIMIT=true" in log
        trial["raw_kotlin_variant_limit"] = legacy
        workspace = WORK / f"{name}-{language}"
        resources = sorted((workspace / ".godot/imported").glob("payload.r153payload-*.res"))
        settings = workspace / "payload.r153payload.import"
        trial["artifacts"] = [{"name": asset.name, "size": asset.stat().st_size, "sha256": sha256(asset)}
                              for asset in [*resources, settings] if asset.is_file()]
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected and not trial["diagnostics"]
            and legacy == (language == "kotlin") and len(resources) == 1 and settings.is_file())
        if language == "kotlin":
            trial["passed"] = trial["passed"] and trial["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(result[language]["passed"] for language in languages)
    if result["passed"] and len(languages) == 2:
        result["resources_match"] = result["csharp"]["artifacts"][0] == result["kotlin"]["artifacts"][0]
        result["passed"] = result["resources_match"]
    return result


def compare_editor_import(binary, project, env, dev):
    cs = WORK / "import-csharp"
    kt = WORK / "import-kotlin"
    for path in (cs, kt):
        if path.exists():
            shutil.rmtree(path)
    shutil.copytree(project, cs)
    kt.mkdir()
    (kt / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="godot-kotlin-csharp-import-reference"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(kt, "kotlin_import_plugin.kt", dev)
    prep = LOGS / "csharp-reference-importer-kotlin-warmup.log"
    code, output, seconds = run(
        [str(dev.ENGINE), "--headless", "--path", str(kt), "--import", "--quit-after", "120"],
        prep, env=env, timeout=120)
    result = {"kotlin_warmup_exit": code, "kotlin_warmup_seconds": seconds,
              "kotlin_warmup_diagnostics": dev.engine_diagnostic_lines(output), "passed": False}
    if code or result["kotlin_warmup_diagnostics"]:
        return result
    probe = (ROOT / "parity" / "csharp-import" / "probe.gd").read_text()
    for lang, launch, workspace, fixture in (
        ("csharp", binary, cs, "TextImporter.cs"),
        ("kotlin", dev.ENGINE, kt, "kotlin_import_plugin.kt"),
    ):
        plugin = workspace / "addons/import_probe"
        plugin.mkdir(parents=True)
        (plugin / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{fixture}"))
        (plugin / "plugin.cfg").write_text('[plugin]\nname="Importer probe"\nscript="probe.gd"\n')
        with (workspace / "project.godot").open("a") as settings:
            settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/import_probe/plugin.cfg")\n')
        (workspace / "work.kimp").write_text("  hello\n")
        log = LOGS / f"csharp-reference-importer-{lang}.log"
        code, output, seconds = run(
            [str(launch), "--headless", "--editor", "--path", str(workspace), "--max-fps", "60", "--quit-after", "2100"],
            log, env=env, timeout=40)
        trace = prefixed(output, "CSHARP_IMPORT")
        artifacts = sorted((workspace / ".godot/imported").glob("work.kimp-*.res"))
        generated = sorted((workspace / ".godot/imported").glob("work.kimp-*.note.txt"))
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace,
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": str(log.relative_to(ROOT)),
                        "artifacts": [{"name": path.name, "size": path.stat().st_size, "sha256": sha256(path)}
                                      for path in artifacts],
                        "generated": [{"name": path.name, "size": path.stat().st_size, "sha256": sha256(path)}
                                      for path in generated]}
        if lang == "kotlin":
            result[lang]["cleanup"] = kotlin_instance_cleanup(output)
            result[lang]["import_callback_count"] = next(
                (int(count) for count in re.findall(r"(?:hits=|,)_import:(\d+)", output)), None)
    result["passed"] = (result["kotlin"]["cleanup"] == EXPECTED_KOTLIN_CLEANUP
                        and result["kotlin"]["import_callback_count"] == 4
                        and all(result[lang]["exit"] == 0 and not result[lang]["diagnostics"]
                                and result[lang]["trace"] == IMPORT_EDITOR_TRACE and len(result[lang]["artifacts"]) == 1
                                and len(result[lang]["generated"]) == 1
                                for lang in ("csharp", "kotlin")))
    if result["passed"]:
        result["passed"] = result["kotlin"]["generated"][0]["sha256"] == result["csharp"]["generated"][0]["sha256"]
        for lang, workspace in (("kotlin", kt), ("csharp", cs)):
            packs = check_import_export_packs(dev.ENGINE, workspace, lang, env, dev)
            result[lang]["target_packs"] = packs
            result["passed"] = result["passed"] and all(row["passed"] for row in packs.values())
    result["metadata_widths"] = compare_import_metadata_widths(binary, project, env, dev)
    result["passed"] = result["passed"] and result["metadata_widths"]["passed"]
    return result


POSTIMPORT_EDITOR_TRACE = [
    "CSHARP_POSTIMPORT baseline=true",
    "CSHARP_POSTIMPORT script_round=0 artifact=true callback=true cleared=true cleaned=true",
    "CSHARP_POSTIMPORT script_round=1 artifact=true callback=true cleared=true cleaned=true",
    "CSHARP_POSTIMPORT wrong_base_refused=true",
    "CSHARP_POSTIMPORT plugin_round=0 default=true edited=true callbacks=true cleaned=true unregistered=true",
    "CSHARP_POSTIMPORT plugin_round=1 default=true edited=true callbacks=true cleaned=true unregistered=true",
    "CSHARP_POSTIMPORT_RESULT failures=0",
]


def compare_editor_postimport(binary, project, env, dev):
    """One driver, real .escn artifacts, both post-import entry points; no importer restart after failure."""
    result = {"passed": False}
    probe = (ROOT / "parity/csharp-postimport/probe.gd").read_text()
    for lang, engine in (("csharp", binary), ("kotlin", dev.ENGINE)):
        workspace = WORK / ("postimport-" + lang)
        if workspace.exists():
            shutil.rmtree(workspace)
        if lang == "csharp":
            shutil.copytree(project, workspace)
            script, plugin, wrong = "ScenePostImportScript.cs", "ScenePostImportPlugin.cs", "TextImporter.cs"
        else:
            workspace.mkdir()
            (workspace / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="godot-kotlin-postimport-reference"\n'
                '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
            script, plugin, wrong = "kotlin_post_import_script.kt", "kotlin_post_import_plugin.kt", "kotlin_scene_importer.kt"
            for fixture in (script, plugin, wrong):
                stage_kotlin_extension(workspace, fixture, dev)
        warm = LOGS / f"csharp-reference-postimport-{lang}-warmup.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--path", str(workspace), "--import", "--quit-after", "120"],
            warm, env=env, timeout=120)
        item = result[lang] = {"warmup_exit": code, "warmup_diagnostics": dev.engine_diagnostic_lines(output),
                              "warmup_log": str(warm.relative_to(ROOT))}
        if code or item["warmup_diagnostics"]:
            return result
        addon = workspace / "addons/postimport_probe"
        addon.mkdir(parents=True)
        driver = probe.replace("@POST_SCRIPT@", "res://scripts/" + script).replace(
            "@POST_PLUGIN@", "res://scripts/" + plugin).replace("@WRONG_SCRIPT@", "res://scripts/" + wrong)
        (addon / "probe.gd").write_text(driver)
        if lang == "kotlin":
            shutil.copy2(ROOT / "parity/csharp-postimport/kotlin_ledger.gd", addon / "kotlin_ledger.gd")
        (addon / "plugin.cfg").write_text('[plugin]\nname="Scene post-import reference"\nscript="probe.gd"\n')
        with (workspace / "project.godot").open("a") as settings:
            settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/postimport_probe/plugin.cfg")\n')
        source = workspace / "escn/sample.escn"
        source.parent.mkdir()
        source.write_text(dev.ESCN_SAMPLE)
        callback_log = workspace / "callbacks.log"
        launch_env = dict(env, GODOT_KOTLIN_PIPELINE_LOG=str(callback_log))
        log = LOGS / f"csharp-reference-postimport-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--editor", "--path", str(workspace), "--max-fps", "60", "--quit-after", "2100"],
            log, env=launch_env, timeout=55)
        trace = prefixed(output, "CSHARP_POSTIMPORT")
        artifacts = sorted((workspace / ".godot/imported").glob("sample.escn-*.scn"))
        item.update(exit=code, seconds=seconds, trace=trace, diagnostics=dev.engine_diagnostic_lines(output),
                    log=str(log.relative_to(ROOT)), callbacks=callback_log.read_text() if callback_log.exists() else "",
                    artifacts=[{"name": p.name, "size": p.stat().st_size, "sha256": sha256(p)} for p in artifacts])
        if lang == "kotlin":
            item["cleanup"] = kotlin_instance_cleanup(output)
        if code or item["diagnostics"]:
            return result
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="4", instance_free="4")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(
        result[lang]["trace"] == POSTIMPORT_EDITOR_TRACE and len(result[lang]["artifacts"]) == 1
        for lang in ("csharp", "kotlin"))
    return result


def compare_dependency_rename(binary, project, env, dev):
    """Move a real resource through the FileSystem dock and verify the dependent file."""
    scripts = {"csharp": "DependencyRenameLoader.cs", "kotlin": "kotlin_resource_loader.kt"}
    result = run_editor_asset_workflow(binary, project, env, dev, "dependencyrename", scripts,
                                       lambda _project: None)
    record_editor_artifacts(result, "dependencyrename", "dependency_owner.kres")
    expected = ["CSHARP_DEPENDENCYRENAME first=true second=true unregistered=true released=true"]
    digest = hashlib.sha256(b"res://dependency_third.tres").hexdigest()
    result["passed"] = result.get("kotlin", {}).get("cleanup") == EXPECTED_KOTLIN_CLEANUP and all(
        item.get("exit") == 0 and not item["diagnostics"] and item["trace"] == expected
        and len(item["artifacts"]) == 1 and item["artifacts"][0]["sha256"] == digest
        for item in (result.get("csharp", {}), result.get("kotlin", {})))

    original = hashlib.sha256(b"res://dependency_first.tres").hexdigest()
    result["failure_modes"] = failures = {}
    for mode, languages in (("legal", ("csharp", "kotlin")), ("wrap-zero", ("kotlin",)),
                            ("negative-wrap-zero", ("kotlin",))):
        name = f"dependencyrename-{mode}"
        failure = failures[mode] = run_editor_asset_workflow(
            binary, project, dict(env, GODOT_DEPENDENCY_RENAME_RESULT=mode), dev, name, scripts,
            lambda _project: None, probe_name="dependencyrename", languages=languages, editor_flags=("--language", "en"))
        record_editor_artifacts(failure, name, "dependency_owner.kres")
        marker = (f"CSHARP_DEPENDENCYRENAME_RESULT mode={mode} moved=true owner_preserved=true "
                  "error_reported=true detached=true")
        failure["passed"] = all(
            failure.get(lang, {}).get("exit") == 0 and not failure[lang]["diagnostics"]
            and failure[lang]["trace"] == [marker] and len(failure[lang]["artifacts"]) == 1
            and failure[lang]["artifacts"][0]["sha256"] == original for lang in languages)
    result["passed"] = result["passed"] and all(failure["passed"] for failure in failures.values())
    return result


def compare_resource_uid(binary, project, env, dev):
    """Check the editor ResourceLoader UID query and fallback through two registered loaders."""
    scripts = {"csharp": "ResourceUidLoaderReference.cs", "kotlin": "kotlin_resource_loader.kt"}

    def prepare_fixture(workspace):
        # The loader probe uses only its own temporary resource. Exclude the copied
        # game scenes, which can carry unrelated UID cache work into this editor.
        scenes = workspace / "scene"
        if scenes.is_dir():
            shutil.rmtree(scenes)

    result = run_editor_asset_workflow(binary, project, env, dev, "resourceuid", scripts,
                                       prepare_fixture, editor_flags=("--disable-crash-handler",))
    common = [
        "CSHARP_RESOURCEUID case=large observed=9223372036854775807 expected=9223372036854775807",
        "CSHARP_RESOURCEUID case=zero observed=0 expected=0",
        "CSHARP_RESOURCEUID case=sentinel observed=282353 expected=282353",
    ]
    detached = "CSHARP_RESOURCEUID_RESULT unregistered=true absent=true"
    refused = [
        "CSHARP_RESOURCEUID case=negative observed=282353 expected=282353",
        "CSHARP_RESOURCEUID case=minimum observed=282353 expected=282353",
    ]
    invalid_env = dict(env, GODOT_KOTLIN_UID_INVALID_PROBE="1")
    invalid = run_editor_asset_workflow(binary, project, invalid_env, dev, "resourceuid-invalid", scripts,
        lambda _project: None, probe_name="resourceuid", languages=("kotlin",),
        editor_flags=("--disable-crash-handler",))
    result["invalid"] = invalid = invalid.get("kotlin", {})
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = (
        all(item.get("exit") == 0 and not item["diagnostics"] and item["trace"] == common + [detached]
            for item in (result.get("csharp", {}), result.get("kotlin", {})))
        and result.get("kotlin", {}).get("cleanup") == cleanup
        and invalid.get("exit") == 0 and not invalid["diagnostics"]
        and invalid["trace"] == common + refused + [detached] and invalid["cleanup"] == cleanup
    )
    return result


def compare_editor_resource_picker(binary, project, env, dev):
    """Exercise two native resource picker lifecycles through the same menu driver."""
    scripts = {"csharp": "ResourcePickerReference.cs", "kotlin": "kotlin_resource_picker_probe.kt"}
    result = run_editor_asset_workflow(binary, project, env, dev, "resourcepicker", scripts,
                                       lambda _project: None)
    expected = [
        f"CSHARP_RESOURCEPICKER round={round} custom=true replaced=true before=true selected=true "
        "handled=true cleared=true restored=true released=true"
        for round in range(2)
    ] + ["CSHARP_RESOURCEPICKER_RESULT failures=0"]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result.get("kotlin", {}).get("cleanup") == cleanup and all(
        item.get("exit") == 0 and not item["diagnostics"] and item["trace"] == expected
        for item in (result.get("csharp", {}), result.get("kotlin", {})))
    return result


def compare_gltf_supported_extensions(binary, project, env, dev):
    driver = ROOT / "parity/gltf-supported/probe.gd"
    reference = project / "gltf_supported_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_extension.kt", "GltfSupportedReference.cs"))
    expected = ("GLTF_SUPPORTED absent_before=true listed=true required_import=true "
                "unregistered=true released=true")
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-supported-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "GLTF_SUPPORTED"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and not item["diagnostics"] and item["trace"] == [expected]
                           for item in (result["csharp"], result["kotlin"]))
    return result


def compare_export_customization(archive, env, dev):
    tools = ROOT / "parity/export-customization"
    report = {}
    probes = (
        ("kotlin", tools / "run.py", ["--engine", str(dev.ENGINE), "--binding-project", str(dev.PROJECT)]),
        ("csharp", tools / "csharp.py", ["--mono-archive", str(archive), "--runtime-engine", str(dev.ENGINE)]),
    )
    for language, driver, options in probes:
        output = LOGS / f"export-customization-reference-{language}"
        log = LOGS / f"csharp-reference-export-customization-{language}.log"
        code, _, elapsed = run([sys.executable, str(driver), *options, "--logs", str(output)], log,
                               env=env, timeout=700)
        report[language] = {"exit": code, "seconds": elapsed, "log": log.name}
        if code == 0:
            evidence = json.loads((output / "evidence.json").read_text())
            report[language].update(authored=evidence["authored"], exports=evidence["exports"],
                                    lifecycle_rounds=evidence["lifecycle_rounds"])
    kotlin, csharp = report["kotlin"], report["csharp"]
    report["passed"] = (kotlin["exit"] == csharp["exit"] == 0 and kotlin["authored"] == csharp["authored"]
                        and kotlin["lifecycle_rounds"] == csharp["lifecycle_rounds"] == 2
                        and all(kotlin["exports"][name]["mode"] == csharp["exports"][name]["mode"]
                                for name in ("first", "cached", "changed", "disabled")))
    return report


def compare_stylebox_draw_rect(binary, project, env, dev):
    driver = ROOT / "parity/stylebox-draw-rect/run.py"
    report = {}
    for lang, engine, workspace, flags in (("csharp", binary, project, ["--csharp"]),
                                            ("kotlin", dev.ENGINE, dev.PROJECT, [])):
        detail = LOGS / f"csharp-reference-stylebox-draw-rect-{lang}-engine.log"
        summary = LOGS / f"csharp-reference-stylebox-draw-rect-{lang}.log"
        code, output, elapsed = run(
            [sys.executable, str(driver), "--engine", str(engine), "--project", str(workspace),
             "--log", str(detail), *flags], summary, env=env, timeout=100,
        )
        report[lang] = {"exit": code, "seconds": elapsed, "trace": prefixed(output, "STYLEBOX_DRAW_RECT "),
                        "log": detail.name}
    result = (["STYLEBOX_DRAW_RECT dispatched=true positive=true replaced=true restored=true released=true"])
    report["passed"] = all(report[lang]["exit"] == 0 and report[lang]["trace"] == result for lang in ("kotlin", "csharp"))
    return report


def compare_game_control_tooltip(binary, project, env, dev):
    driver = ROOT / "parity/game-control-tooltip/probe.gd"
    reference = project / "game_control_tooltip_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_control_tooltip.kt", "ControlTooltipReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-game-control-tooltip-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=30)
        trace = prefixed(output, "GAME_CONTROL_TOOLTIP_")
        enum_trace = prefixed(output, "TOOLTIP_TRANSLATION_ENUM ")
        expected_enum_trace = [dev.TOOLTIP_TRANSLATION_ENUM] if lang == "kotlin" else []
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "enum_trace": enum_trace,
                        "diagnostics": diagnostics, "log": log.name,
                        "passed": code == 0 and trace == [dev.GAME_CONTROL_TOOLTIP_TRANSLATION,
                                                         dev.GAME_CONTROL_TOOLTIP_WORKFLOW,
                                                         dev.GAME_CONTROL_TOOLTIP_RESULT]
                        and enum_trace == expected_enum_trace and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_node_injection(binary, project, env, dev):
    driver = ROOT / "parity/gltf-node-injection/probe.gd"
    reference = project / "gltf_node_injection_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_node_injection.kt", "GltfNodeInjectionReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-node-injection-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=30)
        trace = prefixed(output, "GLTF_NODE_INJECTION_")
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
                        "passed": code == 0 and trace == [dev.GLTF_NODE_INJECTION_WORKFLOW, dev.GLTF_NODE_INJECTION_RESULT]
                        and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_export_settings(binary, project, env, dev):
    scripts = {"csharp": "GltfExportSettingsReference.cs", "kotlin": "kotlin_gltf_export_settings.kt"}

    def prepare(workspace):
        (workspace / "root.tscn").write_text('[gd_scene format=3]\n\n[node name="ExportPropertyWitness" type="Node3D"]\n')

    result = run_editor_asset_workflow(binary, project, env, dev, "gltf-export-settings", scripts, prepare,
                                       editor_flags=("--disable-crash-handler", "--language", "en"))
    expected = "CSHARP_GLTF_EXPORT_SETTINGS settings=true appeared=true changed=true removed=true"
    expected_kotlin = "CSHARP_GLTF_EXPORT_SETTINGS_KOTLIN typed=true refused=true recovered=true"
    result["passed"] = all(result.get(lang, {}).get("exit") == 0 and not result[lang]["diagnostics"]
                           for lang in scripts)
    if result["passed"]:
        result["passed"] = (result["csharp"]["trace"] == [expected] and
                            result["kotlin"]["trace"] == [expected_kotlin, expected]
                            and result["kotlin"].get("cleanup") == EXPECTED_KOTLIN_CLEANUP)
    return result


def compare_gltf_export_conversion(binary, project, env, dev):
    driver = ROOT / "parity/gltf-export-conversion/probe.gd"
    reference = project / "gltf_export_conversion_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_export_conversion.kt", "GltfExportConversionReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-export-conversion-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "GLTF_EXPORT_CONVERSION_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.gltf_export_conversion_passed(output)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_import_policy(binary, project, env, dev):
    driver = ROOT / "parity/gltf-import-policy/probe.gd"
    reference = project / "gltf_import_policy_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_import_policy.kt", "GltfImportPolicyReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-import-policy-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "GLTF_IMPORT_POLICY_"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name,
                        "passed": code == 0 and dev.gltf_import_policy_passed(output)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_scene_node(binary, project, env, dev):
    driver = ROOT / "parity/gltf-scene-node/probe.gd"
    reference = project / "gltf_scene_node_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_scene_node.kt", "GltfSceneNodeReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-scene-node-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=30)
        trace = prefixed(output, "GLTF_SCENE_NODE_")
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
                        "passed": code == 0 and trace == [dev.GLTF_SCENE_NODE_WORKFLOW, dev.GLTF_SCENE_NODE_RESULT]
                        and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_image_export(binary, project, env, dev):
    driver = ROOT / "parity/gltf-image-export/probe.gd"
    reference = project / "gltf_image_export_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_image_export.kt", "GltfImageExportReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-image-export-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        trace = prefixed(output, "GLTF_IMAGE_EXPORT_")
        expected = [*dev.GLTF_IMAGE_EXPORT_CALLBACKS, dev.GLTF_IMAGE_EXPORT_WORKFLOW, dev.GLTF_IMAGE_EXPORT_RESULT]
        if lang == "kotlin":
            expected.insert(len(dev.GLTF_IMAGE_EXPORT_CALLBACKS), dev.GLTF_IMAGE_EXPORT_REFUSAL)
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
                        "passed": code == 0 and trace == expected and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_image_decoder(binary, project, env, dev):
    driver = ROOT / "parity/gltf-image-decoder/probe.gd"
    reference = project / "gltf_image_decoder_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_extension.kt", "GltfImageDecoderReference.cs"))
    expected = ("GLTF_IMAGE_DECODER exact=true wrong_signature=true wrong_mime=true "
                "unregistered=true released=true")
    pixels = "GLTF_CODEC pixels=255,4,5,255,0,19,250,127"
    events = [pixels, "GLTF_CODEC extension=.ktpx"] * 2
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-image-decoder-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "GLTF_IMAGE_DECODER "),
                        "events": prefixed(output, "GLTF_CODEC "), "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["trace"] == [expected] and item["events"] == events
                           and not item["diagnostics"]
                           for item in (result["csharp"], result["kotlin"]))
    return result


def compare_gltf_index_dictionaries(binary, project, env, dev):
    driver = ROOT / "parity/gltf-index-dictionaries/probe.gd"
    reference = project / "gltf_index_dictionaries_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_index_dictionaries.kt", "GltfIndexDictionariesReference.cs"))
    expected = ("GLTF_INDEX_DICT_SHARED appended=true remapped=true animated=true skinned=true reimported=true "
                "replaced=true text=true binary=true cleared=true cleaned=true")
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-index-dictionaries-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "GLTF_INDEX_DICT_SHARED ")
        completed = prefixed(output, "GLTF_INDEX_DICT_RESULT ")
        native = prefixed(output, "GLTF_INDEX_DICT_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["GLTF_INDEX_DICT_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["GLTF_INDEX_DICT_NATIVE refused=true captured_once=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_text_span_features(binary, project, env, dev):
    driver = ROOT / "parity/text-span-features/probe.gd"
    reference = project / "text_span_features_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_text_span_features.kt", "TextSpanFeaturesReference.cs"))
    expected = ("TEXT_SPAN_FEATURES_SHARED added=true glyphs_before=12 glyphs_after=8 "
                "names=true legacy=true metadata=true freed=true")
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-text-span-features-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "TEXT_SPAN_FEATURES_SHARED ")
        completed = prefixed(output, "TEXT_SPAN_FEATURES_RESULT ")
        native = prefixed(output, "TEXT_SPAN_FEATURES_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["TEXT_SPAN_FEATURES_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["TEXT_SPAN_FEATURES_NATIVE refused=true unchanged=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_triangle_mesh_hits(binary, project, env, dev):
    driver = ROOT / "parity/triangle-mesh-hits/probe.gd"
    reference = project / "triangle_mesh_hits_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_triangle_mesh_hits.kt", "TriangleMeshHitsReference.cs"))
    expected = ("TRIANGLE_MESH_HITS_SHARED empty=true built=true hits=true legacy=true "
                "rebuilt=true missed=true retained=true freed=true detached=true")
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-triangle-mesh-hits-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "TRIANGLE_MESH_HITS_SHARED ")
        completed = prefixed(output, "TRIANGLE_MESH_HITS_RESULT ")
        native = prefixed(output, "TRIANGLE_MESH_HITS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["TRIANGLE_MESH_HITS_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["TRIANGLE_MESH_HITS_NATIVE invalid=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_meshlibrary_null_slots(binary, project, env, dev):
    driver = ROOT / "parity/meshlibrary-null-slots/probe.gd"
    reference = project / "meshlibrary_null_slots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_meshlibrary_null_slots.kt", "MeshLibraryNullSlotsReference.cs"))
    expected = ("MESHLIBRARY_NULL_SLOTS_SHARED set=true replaced=true cleared=true signaled=true preserved=true "
                "text=true binary=true old_released=true released=true")
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-meshlibrary-null-slots-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "MESHLIBRARY_NULL_SLOTS_SHARED ")
        completed = prefixed(output, "MESHLIBRARY_NULL_SLOTS_RESULT ")
        native = prefixed(output, "MESHLIBRARY_NULL_SLOTS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["MESHLIBRARY_NULL_SLOTS_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["MESHLIBRARY_NULL_SLOTS_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_surface_material_slots(binary, project, env, dev):
    driver = ROOT / "parity/surface-material-slots/probe.gd"
    reference = project / "surface_material_slots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_surface_material_slots.kt", "SurfaceMaterialSlotsReference.cs"))
    expected = dev.SURFACE_MATERIAL_SLOTS_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-surface-material-slots-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "SURFACE_MATERIAL_SLOTS ")
        completed = prefixed(output, "SURFACE_MATERIAL_SLOTS_RESULT ")
        native = prefixed(output, "SURFACE_MATERIAL_SLOTS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["SURFACE_MATERIAL_SLOTS_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["SURFACE_MATERIAL_SLOTS_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_render_texture_clear(binary, project, env, dev):
    driver = ROOT / "parity/render-texture-clear/probe.gd"
    reference = project / "render_texture_clear_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_render_texture_clear.kt", "RenderTextureClearReference.cs"))
    expected = dev.RENDER_TEXTURE_CLEAR_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-render-texture-clear-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "RENDER_TEXTURE_CLEAR ")
        completed = prefixed(output, "RENDER_TEXTURE_CLEAR_RESULT ")
        native = prefixed(output, "RENDER_TEXTURE_CLEAR_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["RENDER_TEXTURE_CLEAR_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["RENDER_TEXTURE_CLEAR_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gridmap_shape_write(binary, project, env, dev):
    driver = ROOT / "parity/gridmap-shape-write/probe.gd"
    reference = project / "gridmap_shape_write_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gridmap_shape_write.kt", "GridMapShapeWriteReference.cs"))
    expected = dev.GRIDMAP_SHAPE_WRITE_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gridmap-shape-write-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "GRIDMAP_SHAPE_WRITE ")
        completed = prefixed(output, "GRIDMAP_SHAPE_WRITE_RESULT ")
        native = prefixed(output, "GRIDMAP_SHAPE_WRITE_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["GRIDMAP_SHAPE_WRITE_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["GRIDMAP_SHAPE_WRITE_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_animation_method_keys(binary, project, env, dev):
    driver = ROOT / "parity/animation-method-keys/probe.gd"
    reference = project / "animation_method_keys_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_animation_method_keys.kt", "AnimationMethodKeysReference.cs"))
    expected = dev.ANIMATION_METHOD_KEYS_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-animation-method-keys-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "ANIMATION_METHOD_KEYS ")
        completed = prefixed(output, "ANIMATION_METHOD_KEYS_RESULT ")
        native = prefixed(output, "ANIMATION_METHOD_KEYS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["ANIMATION_METHOD_KEYS_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["ANIMATION_METHOD_KEYS_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_csg_mesh_ownership(binary, project, env, dev):
    driver = ROOT / "parity/csg-mesh-ownership/probe.gd"
    reference = project / "csg_mesh_ownership_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_csg_mesh_ownership.kt", "CsgMeshOwnershipReference.cs"))
    expected = dev.CSG_MESH_OWNERSHIP_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-csg-mesh-ownership-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "CSG_MESH_OWNERSHIP ")
        completed = prefixed(output, "CSG_MESH_OWNERSHIP_RESULT ")
        native = prefixed(output, "CSG_MESH_OWNERSHIP_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["CSG_MESH_OWNERSHIP_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["CSG_MESH_OWNERSHIP_NATIVE refused_borrow=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_nav_indexed_source(binary, project, env, dev):
    driver = ROOT / "parity/nav-indexed-source/probe.gd"
    reference = project / "nav_indexed_source_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_nav_indexed_source.kt", "NavIndexedSourceReference.cs"))
    expected = dev.NAV_INDEXED_SOURCE_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-nav-indexed-source-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "NAV_INDEXED_SOURCE ")
        completed = prefixed(output, "NAV_INDEXED_SOURCE_RESULT ")
        native = prefixed(output, "NAV_INDEXED_SOURCE_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["NAV_INDEXED_SOURCE_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["NAV_INDEXED_SOURCE_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_builder_material_clear(binary, project, env, dev):
    driver = ROOT / "parity/builder-material-clear/probe.gd"
    reference = project / "builder_material_clear_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_builder_material_clear.kt", "BuilderMaterialClearReference.cs"))
    expected = dev.BUILDER_MATERIAL_CLEAR_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-builder-material-clear-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "BUILDER_MATERIAL_CLEAR ")
        completed = prefixed(output, "BUILDER_MATERIAL_CLEAR_RESULT ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["BUILDER_MATERIAL_CLEAR_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_ui_item_icon_clear(binary, project, env, dev):
    driver = ROOT / "parity/ui-item-icon-clear/probe.gd"
    reference = project / "ui_item_icon_clear_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_ui_item_icon_clear.kt", "UiItemIconClearReference.cs"))
    expected = dev.UI_ITEM_ICON_CLEAR_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-ui-item-icon-clear-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "UI_ITEM_ICON_CLEAR ")
        completed = prefixed(output, "UI_ITEM_ICON_CLEAR_RESULT ")
        native = prefixed(output, "UI_ITEM_ICON_CLEAR_NATIVE ")
        inline_image = prefixed(output, "RICH_TEXT_MASKED_IMAGE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["UI_ITEM_ICON_CLEAR_RESULT failures=0"]
                  and inline_image == [dev.RICH_TEXT_MASKED_IMAGE_WORKFLOW]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["UI_ITEM_ICON_CLEAR_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "inline_image": inline_image, "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_sprite_blank_frames(binary, project, env, dev):
    driver = ROOT / "parity/sprite-blank-frames/probe.gd"
    reference = project / "sprite_blank_frames_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_sprite_blank_frames.kt", "SpriteBlankFramesReference.cs"))
    expected = dev.SPRITE_BLANK_FRAMES_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-sprite-blank-frames-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--fixed-fps", "120", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "SPRITE_BLANK_FRAMES ")
        playback = prefixed(output, "SPRITE_BLANK_FRAMES_PLAY ")
        completed = prefixed(output, "SPRITE_BLANK_FRAMES_RESULT ")
        native = prefixed(output, "SPRITE_BLANK_FRAMES_NATIVE ")
        animated_texture = prefixed(output, "ANIMATED_TEXTURE_FRAME_CLEAR ")
        animated_texture_native = prefixed(output, "ANIMATED_TEXTURE_FRAME_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["SPRITE_BLANK_FRAMES_RESULT failures=0"] and len(playback) == 3
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["SPRITE_BLANK_FRAMES_NATIVE refused=true intact=true"] if lang == "kotlin" else [])
                  and animated_texture == [dev.ANIMATED_TEXTURE_FRAME_CLEAR_WORKFLOW]
                  and animated_texture_native == (["ANIMATED_TEXTURE_FRAME_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "playback": playback, "native": native,
                        "animated_texture": animated_texture, "animated_texture_native": animated_texture_native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_method_key_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/method-key-snapshots/probe.gd"
    reference = project / "method_key_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_method_key_snapshots.kt", "MethodKeySnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-method-key-snapshots-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "METHOD_KEY_SNAPSHOTS ")
        completed = prefixed(output, "METHOD_KEY_SNAPSHOTS_RESULT ")
        native = prefixed(output, "METHOD_KEY_SNAPSHOTS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.METHOD_KEY_SNAPSHOTS_WORKFLOW]
                  and completed == ["METHOD_KEY_SNAPSHOTS_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["METHOD_KEY_SNAPSHOTS_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_physics_shape_data(binary, project, env, dev):
    driver = ROOT / "parity/physics-shape-data/probe.gd"
    reference = project / "physics_shape_data_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_physics_shape_data.kt", "PhysicsShapeDataReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-physics-shape-data-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "PHYSICS_SHAPE_DATA ")
        completed = prefixed(output, "PHYSICS_SHAPE_DATA_RESULT ")
        native = prefixed(output, "PHYSICS_SHAPE_DATA_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.PHYSICS_SHAPE_DATA_WORKFLOW]
                  and completed == ["PHYSICS_SHAPE_DATA_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["PHYSICS_SHAPE_DATA_NATIVE legacy=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_packed_morph_transfer(binary, project, env, dev):
    driver = ROOT / "parity/packed-morph-transfer/probe.gd"
    reference = project / "packed_morph_transfer_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_packed_morph_transfer.kt", "PackedMorphTransferReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-packed-morph-transfer-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "PACKED_MORPH_TRANSFER ")
        completed = prefixed(output, "PACKED_MORPH_TRANSFER_RESULT ")
        native = prefixed(output, "PACKED_MORPH_TRANSFER_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.PACKED_MORPH_TRANSFER_WORKFLOW]
                  and completed == ["PACKED_MORPH_TRANSFER_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["PACKED_MORPH_TRANSFER_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_meshdata_metadata(binary, project, env, dev):
    driver = ROOT / "parity/meshdata-metadata/probe.gd"
    reference = project / "meshdata_metadata_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_meshdata_metadata.kt", "MeshdataMetadataReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-meshdata-metadata-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "MESHDATA_METADATA ")
        completed = prefixed(output, "MESHDATA_METADATA_RESULT ")
        native = prefixed(output, "MESHDATA_METADATA_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.MESHDATA_METADATA_WORKFLOW]
                  and completed == ["MESHDATA_METADATA_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["MESHDATA_METADATA_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_skeleton_damping_curves(binary, project, env, dev):
    driver = ROOT / "parity/skeleton-damping-curves/probe.gd"
    reference = project / "skeleton_damping_curves_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_skeleton_damping_curves.kt", "SkeletonDampingCurvesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-skeleton-damping-curves-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "SKELETON_DAMPING_CURVES ")
        completed = prefixed(output, "SKELETON_DAMPING_CURVES_RESULT ")
        native = prefixed(output, "SKELETON_DAMPING_CURVES_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.SKELETON_DAMPING_CURVES_WORKFLOW]
                  and completed == ["SKELETON_DAMPING_CURVES_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["SKELETON_DAMPING_CURVES_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_option_button_resources(binary, project, env, dev):
    driver = ROOT / "parity/option-button-resources/probe.gd"
    reference = project / "option_button_resources_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_option_button_resources.kt", "OptionButtonResourcesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-option-button-resources-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "OPTION_BUTTON_RESOURCES ")
        completed = prefixed(output, "OPTION_BUTTON_RESOURCES_RESULT ")
        native = prefixed(output, "OPTION_BUTTON_RESOURCES_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.OPTION_BUTTON_RESOURCES_WORKFLOW]
                  and completed == ["OPTION_BUTTON_RESOURCES_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["OPTION_BUTTON_RESOURCES_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_option_metadata_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/option-button-resources/typed.gd"
    reference = project / "option_metadata_snapshot_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_option_button_resources.kt", "OptionButtonResourcesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-option-metadata-snapshots-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        trace = prefixed(output, "OPTION_METADATA_SNAPSHOT")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = code == 0 and dev.option_metadata_snapshots_passed(output, shared=lang == "csharp")
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_codeedit_gutter_resources(binary, project, env, dev):
    driver = ROOT / "parity/codeedit-gutter-resources/probe.gd"
    reference = project / "codeedit_gutter_resources_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_codeedit_gutter_resources.kt", "CodeEditGutterResourcesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-codeedit-gutter-resources-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "CODEEDIT_GUTTER_RESOURCES ")
        completed = prefixed(output, "CODEEDIT_GUTTER_RESOURCES_RESULT ")
        native = prefixed(output, "CODEEDIT_GUTTER_RESOURCES_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.CODEEDIT_GUTTER_RESOURCES_WORKFLOW]
                  and completed == ["CODEEDIT_GUTTER_RESOURCES_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["CODEEDIT_GUTTER_RESOURCES_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_graph_port_resources(binary, project, env, dev):
    driver = ROOT / "parity/graph-port-resources/probe.gd"
    reference = project / "graph_port_resources_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_graph_port_resources.kt", "GraphPortResourcesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-graph-port-resources-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "GRAPH_PORT_RESOURCES ")
        completed = prefixed(output, "GRAPH_PORT_RESOURCES_RESULT ")
        native = prefixed(output, "GRAPH_PORT_RESOURCES_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.GRAPH_PORT_RESOURCES_WORKFLOW]
                  and completed == ["GRAPH_PORT_RESOURCES_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["GRAPH_PORT_RESOURCES_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_tab_null_icons(binary, project, env, dev):
    driver = ROOT / "parity/tab-null-icons/probe.gd"
    reference = project / "tab_null_icons_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_tab_null_icons.kt", "TabNullIconsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-tab-null-icons-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "TAB_NULL_ICONS ")
        completed = prefixed(output, "TAB_NULL_ICONS_RESULT ")
        native = prefixed(output, "TAB_NULL_ICONS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.TAB_NULL_ICONS_WORKFLOW]
                  and completed == ["TAB_NULL_ICONS_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["TAB_NULL_ICONS_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_randomizer_null_streams(binary, project, env, dev):
    driver = ROOT / "parity/randomizer-null-streams/probe.gd"
    reference = project / "randomizer_null_streams_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_randomizer_null_streams.kt", "RandomizerNullStreamsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-randomizer-null-streams-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "RANDOMIZER_NULL_STREAMS ")
        completed = prefixed(output, "RANDOMIZER_NULL_STREAMS_RESULT ")
        native = prefixed(output, "RANDOMIZER_NULL_STREAMS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.RANDOMIZER_NULL_STREAMS_WORKFLOW]
                  and completed == ["RANDOMIZER_NULL_STREAMS_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["RANDOMIZER_NULL_STREAMS_NATIVE rejected=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_packed_mesh_surfaces(binary, project, env, dev):
    driver = ROOT / "parity/packed-mesh-surfaces/probe.gd"
    reference = project / "packed_mesh_surfaces_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_packed_mesh_surfaces.kt", "PackedMeshSurfacesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-packed-mesh-surfaces-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "PACKED_MESH_SURFACES ")
        completed = prefixed(output, "PACKED_MESH_SURFACES_RESULT ")
        native = prefixed(output, "PACKED_MESH_SURFACES_NATIVE ")
        integral = prefixed(output, "PACKED_INTEGRAL_ARGUMENTS ")
        integral_native = prefixed(output, "PACKED_INTEGRAL_ARGUMENTS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [dev.PACKED_MESH_SURFACES_WORKFLOW]
                  and completed == ["PACKED_MESH_SURFACES_RESULT failures=0"] and not diagnostics
                  and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["PACKED_MESH_SURFACES_NATIVE rejected=true"] if lang == "kotlin" else [])
                  and integral == [dev.PACKED_INTEGRAL_ARGUMENTS_WORKFLOW]
                  and integral_native == (["PACKED_INTEGRAL_ARGUMENTS_NATIVE refused=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "integral": integral, "integral_native": integral_native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_tile_resource_slots(binary, project, env, dev):
    driver = ROOT / "parity/tile-resource-slots/probe.gd"
    reference = project / "tile_resource_slots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_tile_resource_slots.kt", "TileResourceSlotsReference.cs"))
    expected = dev.TILE_RESOURCE_SLOTS_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-tile-resource-slots-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "TILE_RESOURCE_SLOTS ")
        completed = prefixed(output, "TILE_RESOURCE_SLOTS_RESULT ")
        native = prefixed(output, "TILE_RESOURCE_SLOTS_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and completed == ["TILE_RESOURCE_SLOTS_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["TILE_RESOURCE_SLOTS_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_stream_slot_clear(binary, project, env, dev):
    driver = ROOT / "parity/stream-slot-clear/probe.gd"
    reference = project / "stream_slot_clear_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_stream_slot_clear.kt", "StreamSlotClearReference.cs"))
    expected = dev.STREAM_SLOT_CLEAR_WORKFLOW
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                           ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-stream-slot-clear-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=45)
        workflow = prefixed(output, "STREAM_SLOT_CLEAR ")
        pcm = prefixed(output, "STREAM_SLOT_PCM ")
        completed = prefixed(output, "STREAM_SLOT_CLEAR_RESULT ")
        native = prefixed(output, "STREAM_SLOT_CLEAR_NATIVE ")
        diagnostics = dev.engine_diagnostic_lines(output)
        passed = (code == 0 and workflow == [expected] and len(pcm) == 1 and completed == ["STREAM_SLOT_CLEAR_RESULT failures=0"]
                  and not diagnostics and not re.search(r"Leaked instance|leaked at exit", output)
                  and native == (["STREAM_SLOT_CLEAR_NATIVE refused=true intact=true"] if lang == "kotlin" else []))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "pcm": pcm, "native": native,
                        "diagnostics": diagnostics, "log": log.name, "passed": passed}
        if lang == "kotlin":
            cleanup = kotlin_instance_cleanup(output)
            result[lang]["cleanup"] = cleanup
            result[lang]["passed"] &= cleanup == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_animation_pointer(binary, project, env, dev):
    driver = ROOT / "parity/gltf-animation-pointer/probe.gd"
    reference = project / "gltf_animation_pointer_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_animation_pointer.kt", "GltfAnimationPointerReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-animation-pointer-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        workflow = prefixed(output, "GLTF_ANIMATION_POINTER_WORKFLOW ")
        completed = prefixed(output, "GLTF_ANIMATION_POINTER_RESULT ")
        typed = prefixed(output, "GLTF_ANIMATION_POINTER_TYPED ")
        errors = dev.engine_diagnostic_lines(output)
        warnings = dev.gltf_animation_pointer_warnings(output)
        typed_ok = not errors and not typed if lang == "csharp" else (
            len(errors) == 1 and "Cannot convert argument 3 from Array to Array" in errors[0]
            and typed == ["GLTF_ANIMATION_POINTER_TYPED untyped_refused=true"])
        passed = (code == 0 and workflow == [dev.GLTF_ANIMATION_POINTER_WORKFLOW]
                  and completed == ["GLTF_ANIMATION_POINTER_RESULT failures=0"] and typed_ok
                  and dev.valid_gltf_animation_pointer_warnings(warnings)
                  and not re.search(r"Leaked instance|leaked at exit", output))
        result[lang] = {"exit": code, "seconds": seconds, "workflow": workflow, "result": completed, "typed": typed,
                        "diagnostics": errors, "warnings": warnings, "log": log.name, "passed": passed}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_gltf_document_extras(binary, project, env, dev):
    driver = ROOT / "parity/gltf-document-extras/probe.gd"
    reference = project / "gltf_document_extras_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_document_extras.kt", "GltfDocumentExtrasReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-document-extras-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "GLTF_DOCUMENT_EXTRAS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.GLTF_DOCUMENT_EXTRAS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_gltf_node_export(binary, project, env, dev):
    driver = ROOT / "parity/gltf-export-node/probe.gd"
    reference = project / "gltf_node_export_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_gltf_extension.kt", "GltfNodeExportReference.cs"))
    expected = ("GLTF_NODE_EXPORT committed=true cancelled=true invalid_refused=true oversized_refused=true "
                "gated=true unregistered=true released=true")
    expected_error = 'Condition "err != OK" is true. Continuing.'
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-gltf-node-export-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "GLTF_NODE_EXPORT "),
                        "artifacts": prefixed(output, "GLTF_NODE_EXPORT_GLB "),
                        "data": prefixed(output, "GLTF_NODE_EXPORT_DATA "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    def repeated(values):
        return len(values) == 4 and values[0] == values[2] and values[1] == values[3] and values[0] != values[1]

    # The official .NET and Standard builds encode different asset.generator strings.
    exact_data = result["kotlin"]["data"] == result["csharp"]["data"]
    result["passed"] = exact_data and all(repeated(item["artifacts"]) and repeated(item["data"])
                           and item["exit"] == 0 and item["trace"] == [expected] and len(item["diagnostics"]) == 6
                           and all(expected_error in line for line in item["diagnostics"])
                           for item in (result["csharp"], result["kotlin"]))
    return result


def compare_astar3d(binary, project, env, dev):
    driver = ROOT / "parity/astar3d/probe.gd"
    reference = project / "astar3d_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_astar3d.kt", "AStar3DReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-astar3d-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "ASTAR3D_WORKFLOW "),
                        "release": prefixed(output, "ASTAR3D_RELEASE "), "result": prefixed(output, "ASTAR3D_RESULT "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.ASTAR3D_WORKFLOW]
                           and item["result"] == ["ASTAR3D_RESULT failures=0"] and not item["diagnostics"]
                           for item in result.values())
    result["passed"] = (result["passed"]
                        and result["kotlin"]["release"] == ["ASTAR3D_RELEASE immediate=true"]
                        and result["csharp"]["release"] in (["ASTAR3D_RELEASE immediate=false"],
                                                             ["ASTAR3D_RELEASE immediate=true"]))
    return result


def compare_astar2d_routes(binary, project, env, dev):
    driver = ROOT / "parity/astar2d-routes/probe.gd"
    reference = project / "astar2d_routes_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_astar2d.kt", "AStar2DReference.cs")
                         .replace("kotlin_astar_grid2d.kt", "AStarGrid2DReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-astar2d-routes-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "ASTAR2D_WORKFLOW "),
                        "release": prefixed(output, "ASTAR2D_RELEASE "), "dispose": prefixed(output, "ASTAR2D_DISPOSE "),
                        "result": prefixed(output, "ASTAR2D_RESULT "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.ASTAR2D_WORKFLOW]
                           and item["result"] == ["ASTAR2D_RESULT failures=0"] and not item["diagnostics"]
                           for item in result.values())
    # These wrappers are garbage-collected by the Mono runtime. The native Kotlin references release immediately.
    result["passed"] = (result["passed"]
                        and result["kotlin"]["release"] == ["ASTAR2D_RELEASE graph=true grid=true"]
                        and not result["kotlin"]["dispose"]
                        and result["csharp"]["dispose"] == ["ASTAR2D_DISPOSE graph=true grid=true"]
                        and len(result["csharp"]["release"]) == 1
                        and re.fullmatch(r"ASTAR2D_RELEASE graph=(true|false) grid=(true|false)",
                                         result["csharp"]["release"][0]) is not None)
    return result


def compare_export_device_options(binary, project, env, dev):
    driver = (ROOT / "parity/editor-export-device-options/probe.gd").read_text()
    presets = """[runnable_presets]
"Kotlin Pack"="Device Parity"

[preset.0]
name="Device Parity"
platform="Kotlin Pack"
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""

[preset.0.options]
fixture_enabled=true
"""
    result = {}
    for lang, engine, fixture in (("csharp", binary, "PortableDataExportReference.cs"),
                                  ("kotlin", dev.ENGINE, "kotlin_custom_export_platform.kt")):
        with tempfile.TemporaryDirectory(prefix="godot-export-device-") as scratch:
            workspace = Path(scratch).resolve() / "project"
            if lang == "csharp":
                shutil.copytree(project, workspace)
            else:
                workspace.mkdir()
                (workspace / "project.godot").write_text("config_version=5\n")
                stage_kotlin_extension(workspace, fixture, dev)
                log = LOGS / "csharp-reference-export-device-warmup.log"
                code, output, seconds = run([str(engine), "--headless", "--disable-crash-handler",
                                             "--path", str(workspace), "--import", "--quit-after", "120"],
                                            log, env=env, timeout=60)
                diagnostics = dev.engine_diagnostic_lines(output)
                if code or diagnostics:
                    result[lang] = {"passed": False, "warmup_exit": code, "diagnostics": diagnostics,
                                    "seconds": seconds, "log": log.name}
                    continue
            plugin = workspace / "addons/export_device_probe"
            plugin.mkdir(parents=True)
            (plugin / "probe.gd").write_text(driver.replace("@SCRIPT@", f"res://scripts/{fixture}"))
            (plugin / "plugin.cfg").write_text('[plugin]\nname="Export device probe"\nscript="probe.gd"\n')
            (workspace / "export_presets.cfg").write_text(presets)
            with (workspace / "project.godot").open("a") as settings:
                settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/export_device_probe/plugin.cfg")\n')
            log = LOGS / f"csharp-reference-export-device-options-{lang}.log"
            code, output, seconds = run([str(engine), "--headless", "--editor", "--disable-crash-handler",
                                         "--path", str(workspace), "--max-fps", "60", "--quit-after", "1200"],
                                        log, env=env, timeout=35)
            trace = prefixed(output, "EXPORT_DEVICE_OPTIONS")
            expected = ["EXPORT_DEVICE_OPTIONS initial entries=1:1,2:2 passed=true",
                        "EXPORT_DEVICE_OPTIONS empty entries= passed=true"]
            if lang == "kotlin":
                expected.extend(f"EXPORT_DEVICE_OPTIONS {label} entries= passed=true" for label in ("positive", "negative"))
            expected.extend(("EXPORT_DEVICE_OPTIONS recovered entries=1:1 passed=true",
                             "EXPORT_DEVICE_OPTIONS retired entries= passed=true",
                             "EXPORT_DEVICE_OPTIONS cleanup released_logo=true cleared=true",
                             "EXPORT_DEVICE_OPTIONS_RESULT failures=0"))
            diagnostics = dev.engine_diagnostic_lines(output)
            cleanup = kotlin_instance_cleanup(output) if lang == "kotlin" else None
            result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics,
                            "cleanup": cleanup, "log": log.name,
                            "passed": code == 0 and trace == expected and not diagnostics
                            and (cleanup is None or cleanup == EXPECTED_KOTLIN_CLEANUP)}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_export_preset_options(binary, project, env, dev):
    from parity import export_preset_options

    result = {}
    with tempfile.TemporaryDirectory(prefix="godot-csharp-export-preset-options-") as directory:
        for lang, engine, source in (("csharp", binary, project), ("kotlin", dev.ENGINE, dev.PROJECT)):
            workspace = Path(directory) / lang
            managed = lang == "csharp"
            export_preset_options.prepare(workspace, source, managed=managed)
            log = LOGS / f"csharp-reference-export-preset-options-{lang}.log"
            code, output, seconds = run(export_preset_options.command(engine, workspace), log, env=env, timeout=60)
            trace = export_preset_options.trace(output)
            math = prefixed(output, "PLATFORM_EXPORT_MATH ")
            diagnostics = dev.engine_diagnostic_lines(output)
            result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "math": math, "diagnostics": diagnostics,
                            "log": log.name, "passed": code == 0 and not diagnostics
                            and export_preset_options.trace_passed(trace, managed=managed)
                            and math == ["PLATFORM_EXPORT_MATH defaults=true edited=true refused=true independent=true persisted=true"]}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_graph_ports(binary, project, env, dev):
    driver = ROOT / "parity/graph-ports/probe.gd"
    reference = project / "graph_ports_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_graph_lines.kt", "GraphPortsReference.cs"))
    shutil.copy2(DRIVERS / "graph_port_workflow.gd", project / "scene" / "graph_port_workflow.gd")
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-graph-ports-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "EXTENSION_GRAPH_PORTS "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = ["EXTENSION_GRAPH_PORTS accepted=true refused=true callbacks=true cleaned=true"]
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == expected and not item["diagnostics"]
                           for item in result.values())
    return result


def compare_graph_node_draw(binary, project, env, dev):
    driver = ROOT / "parity/graph-node-draw/probe.gd"
    reference = project / "graph_node_draw_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_graph_node_draw.kt", "GraphNodeDrawReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-graph-node-draw-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "GRAPH_NODE_DRAW "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = ["GRAPH_NODE_DRAW sides=true hidden=true changed=true cleaned=true"]
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == expected and not item["diagnostics"]
                           for item in result.values())
    return result


def compare_projected_obstructions(binary, project, env, dev, *, three_dimensional=False):
    suffix = "_3d" if three_dimensional else ""
    probe_name = "projected-obstructions-3d" if three_dimensional else "projected-obstructions"
    reference_class = "ProjectedObstructions3D" if three_dimensional else "ProjectedObstructions"
    marker = "PROJECTED_OBSTRUCTIONS_3D_SHARED " if three_dimensional else "PROJECTED_OBSTRUCTIONS_SHARED "
    expected = (dev.PROJECTED_OBSTRUCTIONS_3D_SHARED_RESULT if three_dimensional
                else dev.PROJECTED_OBSTRUCTIONS_SHARED_RESULT)
    driver = ROOT / "parity" / probe_name / "probe.gd"
    reference = project / f"projected_obstructions{suffix}_probe.gd"
    reference.write_text(driver.read_text().replace(
        f"kotlin_projected_obstructions{suffix}.kt", f"{reference_class}Reference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-{probe_name}-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, marker),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [expected]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_node_child_options(binary, project, env, dev):
    driver = ROOT / "parity/node-child-options/probe.gd"
    reference = project / "node_child_options_probe.gd"
    shutil.copyfile(driver, reference)
    result = {}
    for language, engine, workspace, probe, arguments in (
            ("csharp", binary, project, reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-node-child-options-{language}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace),
                                     "--script", str(probe), *arguments], log, env=env, timeout=60)
        result[language] = {"exit": code, "seconds": seconds, "log": log.name,
                            "workflow": prefixed(output, "NODE_CHILD_OPTIONS_SHARED "),
                            "diagnostics": dev.engine_diagnostic_lines(output)}
    result["passed"] = all(item["exit"] == 0 and not item["diagnostics"]
                           and item["workflow"] == [dev.NODE_CHILD_OPTIONS_SHARED_RESULT]
                           for item in result.values())
    return result


def compare_navigation_path_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/navigation-path-snapshots/probe.gd"
    reference = project / "navigation_path_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_navigation_path_snapshots.kt", "NavigationPathSnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-navigation-path-snapshots-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAVIGATION_PATH_SNAPSHOTS_"),
                        "widths": prefixed(output, "NAVIGATION_INTEGER_WIDTHS "),
                        "passed": code == 0 and dev.navigation_path_snapshots_passed(output), "log": log.name}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_named_2d_paths(binary, project, env, dev):
    driver = ROOT / "parity/named-paths-2d/probe.gd"
    reference = project / "named_paths_2d_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_paths_2d.kt", "NamedPaths2DReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-2d-paths-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAMED_2D_PATHS_SHARED "),
                        "geometry": prefixed(output, "GEOMETRY_WIDTHS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.NAMED_2D_PATHS_SHARED_RESULT]
                           and item["geometry"] == [dev.GEOMETRY_WIDTHS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_named_mesh_indices(binary, project, env, dev):
    driver = ROOT / "parity/named-mesh-indices/probe.gd"
    reference = project / "named_mesh_indices_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_mesh_indices.kt", "NamedMeshIndicesReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-mesh-indices-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAMED_MESH_INDICES_SHARED "),
                        "widths": prefixed(output, "MESH_WIDTHS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.NAMED_MESH_INDICES_SHARED_RESULT]
                           and item["widths"] == [dev.MESH_WIDTHS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_named_translation_rows(binary, project, env, dev):
    driver = ROOT / "parity/named-translation-rows/probe.gd"
    reference = project / "named_translation_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_translation_rows.kt", "NamedTranslationRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-translation-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAMED_TRANSLATION_ROWS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.NAMED_TRANSLATION_ROWS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_named_animation_samples(binary, project, env, dev):
    driver = ROOT / "parity/named-animation-samples/probe.gd"
    reference = project / "named_animation_samples_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_animation_samples.kt", "NamedAnimationSamplesReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-animation-samples-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAMED_ANIMATION_SAMPLES_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.NAMED_ANIMATION_SAMPLES_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_named_astar_routes(binary, project, env, dev):
    driver = ROOT / "parity/named-astar-routes/probe.gd"
    reference = project / "named_astar_routes_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_astar_routes.kt", "NamedAStarRoutesReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-astar-routes-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAMED_ASTAR_ROUTES_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.NAMED_ASTAR_ROUTES_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_named_mesh_tangents(binary, project, env, dev):
    driver = ROOT / "parity/named-mesh-tangents/probe.gd"
    reference = project / "named_mesh_tangents_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_mesh_tangents.kt", "NamedMeshTangentsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-mesh-tangents-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "NAMED_MESH_TANGENTS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.NAMED_MESH_TANGENTS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_animation_track_values(binary, project, env, dev):
    driver = ROOT / "parity/animation-track-values/probe.gd"
    reference = project / "animation_track_values_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_animation_track_values.kt", "AnimationTrackValuesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-animation-track-values-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "ANIMATION_TRACK_VALUES_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.animation_track_values_passed(output, shared=True)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_animation_value_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/animation-track-values/snapshot.gd"
    reference = project / "animation_value_snapshot_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_animation_track_values.kt", "AnimationTrackValuesReference.cs"))
    report = {}
    for language, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-animation-value-snapshots-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=60)
        report[language] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "ANIMATION_VALUE_SNAPSHOT"),
                            "diagnostics": dev.export_log_errors(output), "log": log.name,
                            "passed": code == 0 and dev.animation_value_snapshots_passed(output, shared=language == "csharp")}
    report["passed"] = all(case["passed"] for case in report.values())
    return report


def compare_animation_node_extension(binary, project, env, dev):
    driver = ROOT / "parity/animation-node-extension/probe.gd"
    reference = project / "animation_node_extension_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_animation_extension.kt", "AnimationNodeExtensionReference.cs"))
    expected = [
        "ANIMATION_NODE_EXTENSION_SHARED dispatched=true timing=true packed_widths=true cleanup=true",
        "ANIMATION_NODE_EXTENSION_RESULT failures=0",
    ]
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-animation-node-extension-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        trace = prefixed(output, "ANIMATION_NODE_EXTENSION_")
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics,
                        "log": log.name, "passed": code == 0 and trace == expected and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_xr_interface_extension(binary, project, env, dev):
    driver = ROOT / "parity/xr-interface-extension/probe.gd"
    reference = project / "xr_interface_extension_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_xr_area.kt", "XrInterfaceExtensionReference.cs"))
    expected = [
        "XR_INTERFACE_EXTENSION_TRACKING_TRANSITIONS found=true absent=true lost=true recovered=true detached=true replaced=true cleanup=true",
        "XR_INTERFACE_EXTENSION_SHARED registration=true area=true projection=true packed_snapshots=true camera_views=true cleanup=true",
        "XR_INTERFACE_EXTENSION_SYSTEM_INFO empty=true initialized=true exact=true generated=true detached=true stopped=true reopened=true",
        "XR_INTERFACE_EXTENSION_STATE identity=true limits=true tracking=true play_mode=true anchors=true reset=true",
        "XR_INTERFACE_EXTENSION_VIEW_INPUTS transform=true edges=true",
        "XR_INTERFACE_EXTENSION_HAPTICS direct=true bound=true routed=true unrouted=true restored=true reset=true",
        "XR_INTERFACE_EXTENSION_HEAD_POSE query=true full_reset=true keep_height=true unrouted=true restored=true reset=true",
        "XR_INTERFACE_EXTENSION_FRAME_TRACKING registration=true idle=true pose=true stopped=true restarted=true removed=true cleanup=true",
        "XR_INTERFACE_EXTENSION_RESULT failures=0",
    ]
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-xr-interface-extension-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        trace = prefixed(output, "XR_INTERFACE_EXTENSION_")
        diagnostics = dev.export_log_errors(output)
        numeric = prefixed(output, "XR_NUMERIC_KOTLIN ")
        bounds_ok = not numeric if lang == "csharp" else numeric == [
            "XR_NUMERIC_KOTLIN high_refused=true low_refused=true exact_max=true"
        ]
        view_inputs = prefixed(output, "XR_VIEW_INPUTS_KOTLIN ")
        inputs_ok = not view_inputs if lang == "csharp" else view_inputs == ["XR_VIEW_INPUTS_KOTLIN rejected_before_dispatch=true"]
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics,
                        "numeric_bounds": numeric, "view_inputs": view_inputs, "log": log.name,
                        "passed": code == 0 and trace == expected and bounds_ok and inputs_ok and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_audio_player_parameters(binary, project, env, dev):
    driver = (ROOT / "parity/audio-player-parameters/probe.gd").read_text()
    scripts = {
        "csharp": ("AudioPlayerParametersStream.cs", "AudioPlayerParametersPlayback.cs"),
        "kotlin": ("kotlin_audio_parameters.kt", "kotlin_probe_audio_playback.kt"),
    }
    result = {}
    for lang, engine in (("csharp", binary), ("kotlin", dev.ENGINE)):
        workspace = WORK / f"audio-player-parameters-{lang}"
        if workspace.exists():
            shutil.rmtree(workspace)
        stream, playback = scripts[lang]
        if lang == "csharp":
            shutil.copytree(project, workspace)
        else:
            workspace.mkdir()
            (workspace / "project.godot").write_text("config_version=5\n")
            stage_kotlin_extension(workspace, stream, dev)
            (workspace / ".godot").mkdir(exist_ok=True)
            (workspace / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
            shutil.copy2(dev.PROJECT / "scripts" / playback, workspace / "scripts")
        probe = workspace / "audio_player_parameters.gd"
        probe.write_text(driver.replace("@STREAM@", f"res://scripts/{stream}")
                         .replace("@PLAYBACK@", f"res://scripts/{playback}"))
        log = LOGS / f"csharp-reference-audio-player-parameters-{lang}.log"
        code, stdout, seconds = run([str(engine), "--headless", "--audio-driver", "Dummy",
                                    "--disable-crash-handler", "--path", str(workspace), "--script", str(probe),
                                    "--max-fps", "60"], log, env=env, timeout=40)
        trace = prefixed(stdout, "AUDIO_TUNING")
        diagnostics = dev.engine_diagnostic_lines(stdout)
        item = result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics,
                               "log": log.name, "passed": code == 0 and not diagnostics
                               and len(trace) == 4 and trace[-1] == "AUDIO_TUNING_RESULT passed=true"}
        if lang == "kotlin":
            item["cleanup"] = kotlin_instance_cleanup(stdout)
            item["passed"] &= item["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="6", instance_free="6")
    result["passed"] = (all(item["passed"] for item in result.values())
                        and result["kotlin"]["trace"] == result["csharp"]["trace"])
    return result


def compare_video_worker_pause(binary, project, env, dev):
    name = "video-worker-pause"
    scripts = {
        "csharp": ("VideoWorkerPauseReference.cs", "KotlinProbeVideoStream.cs"),
        "kotlin": ("kotlin_video_worker_pause.kt", "kotlin_probe_video_stream.kt"),
    }
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    kotlin_project = WORK / f"{name}-kotlin"
    if kotlin_project.exists():
        shutil.rmtree(kotlin_project)
    kotlin_project.mkdir()
    (kotlin_project / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="godot-kotlin-video-worker-pause"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(kotlin_project, scripts["kotlin"][0], dev)
    extra = scripts["kotlin"][1]
    shutil.copy2(dev.PROJECT / "scripts" / extra, kotlin_project / "scripts" / extra)
    warm = LOGS / f"csharp-reference-{name}-kotlin-warmup.log"
    rc, output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(kotlin_project),
         "--import", "--quit-after", "120"], warm, env=env, timeout=45)
    problems = dev.engine_diagnostic_lines(output)
    if rc or problems:
        return {"passed": False, "kotlin_warmup": {"exit": rc, "log": warm.name, "diagnostics": problems}}

    expected = ["VIDEO_WORKER_PAUSE started=true paused=true resumed=true stopped=true cleanup=true"]
    result = {}
    for lang, engine, workspace in (("csharp", binary, project), ("kotlin", dev.ENGINE, kotlin_project)):
        playback, stream = scripts[lang]
        driver = WORK / f"{name}-{lang}.gd"
        driver.write_text(source.replace("@PLAYBACK@", f"res://scripts/{playback}")
                          .replace("@STREAM@", f"res://scripts/{stream}"))
        log = LOGS / f"csharp-reference-{name}-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--audio-driver", "Dummy",
             "--max-fps", "60", "--quit-after", "1800", "--path", str(workspace), "--script", str(driver)],
            log, env=env, timeout=35)
        item = result[lang] = {
            "exit": code, "seconds": seconds, "trace": prefixed(output, "VIDEO_WORKER_PAUSE "),
            "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name,
        }
        item["passed"] = code == 0 and item["trace"] == expected and not item["diagnostics"]
        if lang == "kotlin":
            item["cleanup"] = kotlin_instance_cleanup(output)
            item["passed"] &= item["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_video_playback_audio(binary, project, env, dev):
    audio = compare_reference_script(
        "video-playback-audio", "VIDEO_PLAYBACK_AUDIO_", [
            "VIDEO_PLAYBACK_AUDIO_RATE low=4095 output=10000 recovered=true",
            "VIDEO_PLAYBACK_AUDIO_SHARED unattached=true empty=true mix_rate_callback=true frames_consumed=true cleanup=true",
            "VIDEO_PLAYBACK_AUDIO_RESULT failures=0",
        ], binary, project, env, dev)
    widths = compare_reference_script(
        "media-callback-integer-widths", "MEDIA_CALLBACK_WIDTH_", [
            "MEDIA_CALLBACK_WIDTH_LOOPS [3, -2147483648, 2147483647, 0, 0]",
            "MEDIA_CALLBACK_WIDTH_VIDEO [false, true, true, true, true, true, false, false]",
            "MEDIA_CALLBACK_WIDTH_RESULT loops=true video=true",
        ], binary, project, env, dev)
    positions = compare_reference_script(
        "media-playback-position", "MEDIA_POSITION_SHARED ", [
            "MEDIA_POSITION_SHARED route=true ordinary=true recovered=true duration=true detached=true released=true",
        ], binary, project, env, dev)
    audio["media_callback_integer_widths"] = widths
    audio["media_playback_position"] = positions
    audio["passed"] = audio["passed"] and widths["passed"] and positions["passed"]
    return audio


def compare_reference_script(name, prefix, expected, binary, project, env, dev):
    driver = ROOT / "parity" / name / "probe.gd"
    reference = project / f"{name.replace('-', '_')}_probe.gd"
    body = driver.read_text()
    for stem, class_name in SCRIPTS.items():
        body = body.replace(f"res://scripts/{stem}.kt", f"res://scripts/{class_name}.cs")
    reference.write_text(body)
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-{name}-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        trace = prefixed(output, prefix)
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics,
                        "log": log.name, "passed": code == 0 and trace == expected and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result

def compare_callable_result_value(binary, project, env, dev):
    driver = ROOT / "parity/callable-result/probe.gd"
    reference = project / "callable_result_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_callable_result.kt", "CallableResultReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-callable-result-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "CALLABLE_RESULT_VALUE_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.callable_result_value_passed(output, shared=True)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_owned_metadata(binary, project, env, dev):
    driver = ROOT / "parity/owned-metadata/probe.gd"
    reference = project / "owned_metadata_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_owned_metadata.kt", "OwnedMetadataReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-owned-metadata-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "OWNED_METADATA_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.owned_metadata_passed(output, shared=True)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_typed_metadata(binary, project, env, dev):
    driver = ROOT / "parity/owned-metadata/typed.gd"
    reference = project / "typed_owned_metadata_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_owned_metadata.kt", "OwnedMetadataReference.cs"))
    report = {}
    for language, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-typed-owned-metadata-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=60)
        report[language] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "TYPED_METADATA"),
                            "diagnostics": dev.export_log_errors(output), "log": log.name,
                            "passed": code == 0 and dev.typed_metadata_passed(output, shared=language == "csharp")}
    report["passed"] = all(case["passed"] for case in report.values())
    return report


def compare_stream_packet_variants(binary, project, env, dev):
    driver = ROOT / "parity/stream-packet-variants/probe.gd"
    reference = project / "stream_packet_variants_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_stream_packet_variants.kt", "StreamPacketVariantsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-stream-packet-variants-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "STREAM_PACKET_VARIANTS_"),
                        "borrowed_keys": prefixed(output, "BORROWED_PEER_KEYS "),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.stream_packet_variants_passed(output)}
    expected = ['BORROWED_PEER_KEYS written=true freed=true stream=true packet=true']
    result["passed"] = all(trial["passed"] and trial["borrowed_keys"] == expected for trial in result.values())
    return result


def compare_file_integral_keys(binary, project, env, dev):
    driver = ROOT / "parity/file-integral-keys/probe.gd"
    reference = project / "file_integral_keys_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_file_integral_keys.kt", "FileIntegralKeysReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-file-integral-keys-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "FILE_INTEGRAL_KEYS_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.file_integral_keys_passed(output)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_file_name_path_keys(binary, project, env, dev):
    driver = ROOT / "parity/file-name-path-keys/probe.gd"
    reference = project / "file_name_path_keys_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_file_name_path_keys.kt", "FileNamePathKeysReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-file-name-path-keys-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "FILE_NAME_PATH_KEYS_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.file_name_path_keys_passed(output, shared=True)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_file_dictionary_types(binary, project, env, dev):
    driver = ROOT / "parity/file-dictionary-types/probe.gd"
    reference = project / "file_dictionary_types_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_file_dictionary_types.kt", "FileDictionaryTypesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-file-dictionary-types-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "FILE_DICTIONARY_TYPES_"),
                        "borrowed_keys": prefixed(output, "FILE_BORROWED_COMPOUND "),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.file_dictionary_types_passed(output)}
    expected = ['FILE_BORROWED_COMPOUND stored=true ids=true freed=true consumed=true cleaned=true readback=true exact=true']
    result["passed"] = all(trial["passed"] and trial["borrowed_keys"] == expected for trial in result.values())
    return result


def compare_file_dictionary_keys(binary, project, env, dev):
    driver = ROOT / "parity/file-dictionary-keys/probe.gd"
    reference = project / "file_dictionary_keys_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_file_dictionary_keys.kt", "FileDictionaryKeysReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-file-dictionary-keys-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "FILE_DICTIONARY_KEYS_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.file_dictionary_keys_passed(output, shared=True)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_packed_file_variants(binary, project, env, dev):
    driver = ROOT / "parity/packed-file-variants/probe.gd"
    reference = project / "packed_file_variants_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_packed_file_variants.kt", "PackedFileVariantsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-packed-file-variants-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "PACKED_FILE_VARIANTS_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.packed_file_variants_passed(output)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_visual_shader_port_types(binary, project, env, dev):
    return compare_native_extension_widths(
        "visual-shader-port-types", "VISUAL_SHADER_PORT_ENUM",
        {"kotlin_visual_shader_hooks": "VisualShaderHooksReference"},
        "stock=true exact=true recovered=true released=true", 8, binary, project, env, dev,
    )


def compare_visual_shader_hooks(binary, project, env, dev):
    driver = ROOT / "parity/visual-shader-hooks/probe.gd"
    reference = project / "visual_shader_hooks_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_visual_shader_hooks.kt", "VisualShaderHooksReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-visual-shader-hooks-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "VISUAL_SHADER_HOOKS_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name,
                        "passed": code == 0 and dev.visual_shader_hooks_passed(output)}
    result["passed"] = all(trial["passed"] for trial in result.values())
    width_driver = ROOT / "parity/visual-shader-callback-widths/probe.gd"
    width_reference = project / "visual_shader_callback_widths_probe.gd"
    width_reference.write_text(width_driver.read_text().replace("kotlin_visual_shader_hooks.kt", "VisualShaderHooksReference.cs"))
    result["widths"] = {}
    expected = ("VISUAL_SHADER_CALLBACK_WIDTHS_SHARED ordinary=true absent=true min_signed=true "
                "max_signed=true recovered=true")
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, width_reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, width_driver, [])):
        log = LOGS / f"csharp-reference-visual-shader-callback-widths-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
                                    "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        workflow = prefixed(output, "VISUAL_SHADER_CALLBACK_WIDTHS_SHARED ")
        refusals = prefixed(output, "VISUAL_SHADER_CALLBACK_WIDTHS_REFUSALS ")
        expected_refusals = "typed" if lang == "csharp" else ",".join(["true"] * 8)
        diagnostics = dev.engine_diagnostic_lines(output)
        result["widths"][lang] = {
            "exit": code, "seconds": seconds, "workflow": workflow, "refusals": refusals, "diagnostics": diagnostics,
            "log": log.name,
            "passed": code == 0 and workflow == [expected] and not diagnostics
            and refusals == [f"VISUAL_SHADER_CALLBACK_WIDTHS_REFUSALS {expected_refusals}"]
            and prefixed(output, "VISUAL_SHADER_CALLBACK_WIDTHS_RESULT ") == ["VISUAL_SHADER_CALLBACK_WIDTHS_RESULT failures=0"],
        }
    result["passed"] = result["passed"] and all(trial["passed"] for trial in result["widths"].values())
    return result


def compare_visual_shader_code(binary, project, env, dev):
    driver = ROOT / "parity/visual-shader-code/probe.gd"
    reference = project / "visual_shader_code_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_visual_shader_code.kt", "VisualShaderCodeReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-visual-shader-code-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "VISUAL_SHADER_CODE_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.VISUAL_SHADER_CODE_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_outline_rows(binary, project, env, dev):
    driver = ROOT / "parity/outline-rows/probe.gd"
    reference = project / "outline_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_outline_rows.kt", "OutlineRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-outline-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-outline-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "OUTLINE_ROWS_SHARED "),
                        "named": prefixed(output, "PACKED_VECTOR3_MAP_SHARED "),
                        "palette": prefixed(output, "PACKED_COLOR_MAP_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.OUTLINE_ROWS_SHARED_RESULT]
                           and item["named"] == [dev.PACKED_VECTOR3_MAP_SHARED_RESULT]
                           and item["palette"] == [dev.PACKED_COLOR_MAP_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_packed_byte_rows(binary, project, env, dev):
    driver = ROOT / "parity/packed-byte-rows/probe.gd"
    reference = project / "packed_byte_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_packed_byte_rows.kt", "PackedByteRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-packed-byte-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-packed-byte-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "PACKED_BYTE_ROWS_SHARED "),
                        "named": prefixed(output, "PACKED_BYTE_MAP_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.PACKED_BYTE_ROWS_SHARED_RESULT]
                           and item["named"] == [dev.PACKED_BYTE_MAP_SHARED_RESULT] and not item["diagnostics"] for item in result.values())
    return result


def compare_ulong_rows(binary, project, env, dev):
    driver = ROOT / "parity/ulong-rows/probe.gd"
    reference = project / "ulong_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_ulong_rows.kt", "ULongRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-ulong-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-ulong-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "ULONG_ROWS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.ULONG_ROWS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_nullable_ulong_rows(binary, project, env, dev):
    driver = ROOT / "parity/nullable-ulong-rows/probe.gd"
    reference = project / "nullable_ulong_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_nullable_ulong_rows.kt", "NullableULongRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-nullable-ulong-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-nullable-ulong"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "NULLABLE_ULONG_ROWS_"),
                        "diagnostics": dev.export_log_errors(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["trace"] == [dev.NULLABLE_ULONG_ROWS_SHARED, dev.NULLABLE_ULONG_ROWS_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_ulong_key_rows(binary, project, env, dev):
    driver = ROOT / "parity/ulong-key-rows/probe.gd"
    reference = project / "ulong_key_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_ulong_key_rows.kt", "ULongKeyRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-ulong-key-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-ulong-key-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "ULONG_KEY_ROWS_SHARED "),
                        "result": prefixed(output, "ULONG_KEY_ROWS_RESULT "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.ULONG_KEY_ROWS_SHARED_RESULT]
                           and item["result"] == ["ULONG_KEY_ROWS_RESULT failures=0"]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_int32_rows(binary, project, env, dev):
    driver = ROOT / "parity/int32-rows/probe.gd"
    reference = project / "int32_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_int32_rows.kt", "Int32RowReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-int32-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-int32-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "INT32_ROWS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.INT32_ROWS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_unsigned_boolean_rows(binary, project, env, dev):
    driver = ROOT / "parity/unsigned-boolean-rows/probe.gd"
    reference = project / "unsigned_boolean_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_unsigned_boolean_rows.kt", "UnsignedBooleanRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-unsigned-boolean-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-unsigned-boolean-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "UNSIGNED_BOOLEAN_ROWS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.UNSIGNED_BOOLEAN_ROWS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_unsigned_string_rows(binary, project, env, dev):
    driver = ROOT / "parity/unsigned-string-rows/probe.gd"
    reference = project / "unsigned_string_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_unsigned_string_rows.kt", "UnsignedStringRowsReference.cs"))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-unsigned-string-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", "--shared-unsigned-string-reference"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "UNSIGNED_STRING_ROWS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.UNSIGNED_STRING_ROWS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_integral_row_contract(binary, project, env, dev, name, fixture, marker, argument, expected):
    driver = ROOT / "parity" / name / "probe.gd"
    reference = project / f"{name.replace('-', '_')}_probe.gd"
    reference.write_text(driver.read_text().replace(*fixture))
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-{name}-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script),
                                     "--", argument], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, marker),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == expected
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_unsigned_row_bounds(binary, project, env, dev, kind, expected):
    return compare_integral_row_contract(binary, project, env, dev, f"unsigned-{kind}-rows",
                                         (f"kotlin_unsigned_{kind}_rows.kt", f"Unsigned{kind.title()}RowsReference.cs"),
                                         f"UNSIGNED_{kind.upper()}_ROWS_SHARED ",
                                         f"--shared-unsigned-{kind}-reference", expected)


def compare_keyed_ulong_rows(binary, project, env, dev):
    return compare_integral_row_contract(binary, project, env, dev, "keyed-ulong-rows",
                                         ("kotlin_keyed_ulong_rows.kt", "KeyedULongRowsReference.cs"),
                                         "KEYED_ULONG_ROWS_SHARED ", "--shared-keyed-ulong-reference",
                                         dev.KEYED_ULONG_ROWS_SHARED_RESULT)


def compare_unsigned_integral_rows(binary, project, env, dev):
    return compare_unsigned_row_bounds(binary, project, env, dev, "integral", dev.UNSIGNED_INTEGRAL_ROWS_SHARED_RESULT)


def compare_unsigned_narrow_rows(binary, project, env, dev):
    return compare_unsigned_row_bounds(binary, project, env, dev, "narrow", dev.UNSIGNED_NARROW_ROWS_SHARED_RESULT)


def compare_unsigned_enum_rows(binary, project, env, dev):
    return compare_unsigned_row_bounds(binary, project, env, dev, "enum", dev.UNSIGNED_ENUM_ROWS_SHARED_RESULT)


def compare_float32_rows(binary, project, env, dev):
    driver = ROOT / "parity/float32-rows/probe.gd"
    reference = project / "float32_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_float32_rows.kt", "Float32RowReference.cs"))
    result = {}
    for lang, engine, workspace, script, extra in (
            ("csharp", binary, project, reference, ["--", "--csharp-float32-reference"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-float32-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script), *extra],
                                    log, env=env, timeout=60)
        diagnostics = dev.engine_diagnostic_lines(output)
        if lang == "kotlin":
            diagnostics = [line for line in diagnostics if not any(
                f"Cannot convert argument 1 from {kind} to {kind}" in line for kind in ("Array", "Dictionary"))]
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "FLOAT32_ROWS_SHARED "),
                        "diagnostics": diagnostics, "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.FLOAT32_ROWS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_unsigned_double_rows(binary, project, env, dev):
    driver = ROOT / "parity/double-row-maps/shared_probe.gd"
    reference = project / "unsigned_double_rows_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_double_row_maps.kt", "UnsignedDoubleRowsReference.cs"))
    expected = ("UNSIGNED_DOUBLE_ROWS_SHARED defaults=true exact=true typed=true detached=true "
                "lookup=true binary=true cleaned=true")
    result = {}
    for lang, engine, workspace, script in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-unsigned-double-rows-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(script)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "UNSIGNED_DOUBLE_ROWS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [expected]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_tile_runtime(binary, project, env, dev):
    driver = ROOT / "parity/tile-runtime/probe.gd"
    reference = project / "tile_runtime_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_tile_runtime.kt", "TileRuntimeReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-tile-runtime-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "TILE_RUNTIME "),
                        "widths": prefixed(output, "TILE_RUNTIME_INTEGER_WIDTHS "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.TILE_RUNTIME_PROBE_RESULT]
                           and item["widths"] == [dev.TILE_RUNTIME_INTEGER_WIDTHS]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_wav_import(binary, project, env, dev):
    driver = ROOT / "parity/wav-import/probe.gd"
    reference = project / "wav_import_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_wav_import.kt", "WavImportReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-wav-import-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "WAV_IMPORT_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.WAV_IMPORT_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_audio_playlist_metadata(binary, project, env, dev):
    driver = ROOT / "parity/audio-playlist-metadata/probe.gd"
    reference = project / "audio_playlist_metadata_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_audio_playlist_metadata.kt", "AudioPlaylistMetadataReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-audio-playlist-metadata-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "AUDIO_PLAYLIST_METADATA "),
                        "width": prefixed(output, "AUDIO_PLAYLIST_BEAT_WIDTH "),
                        "finite": prefixed(output, "AUDIO_PLAYLIST_FINITE "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.AUDIO_PLAYLIST_METADATA_PROBE_RESULT]
                           and item["width"] == ["AUDIO_PLAYLIST_BEAT_WIDTH int_min=true int_max=true wide_guard="
                                                  + ("true" if lang == "kotlin" else "not_applicable")]
                           and item["finite"] == ["AUDIO_PLAYLIST_FINITE "
                                                  + ("bpm=true duration=true" if lang == "kotlin" else "shared_only")]
                           and not item["diagnostics"] for lang, item in result.items())
    return result


def compare_mesh_blend_shapes(binary, project, env, dev):
    driver = ROOT / "parity/mesh-blend-shapes/probe.gd"
    reference = project / "mesh_blend_shapes_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_blend_shape_mesh.kt", "BlendShapeMeshReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-mesh-blend-shapes-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "MESH_BLEND_SHAPES_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.MESH_BLEND_SHAPES_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    counts = ROOT / "parity/mesh-callback-counts/probe.gd"
    counts_reference = project / "mesh_callback_counts_probe.gd"
    counts_reference.write_text(counts.read_text().replace("kotlin_blend_shape_mesh.kt", "BlendShapeMeshReference.cs"))
    result["counts"] = {}
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, counts_reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, counts, [])):
        log = LOGS / f"csharp-reference-mesh-callback-counts-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
                                    "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        trace = prefixed(output, "MESH_CALLBACK_COUNTS ")
        expected = "MESH_CALLBACK_COUNTS range=true real_shape=true recovered=true wide_guard=" + (
            "true" if lang == "kotlin" else "not_applicable")
        diagnostics = dev.engine_diagnostic_lines(output)
        result["counts"][lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
                                  "passed": code == 0 and trace == [expected] and not diagnostics and
                                  prefixed(output, "MESH_CALLBACK_COUNTS_RESULT ") == ["MESH_CALLBACK_COUNTS_RESULT failures=0"]}
    result["passed"] = result["passed"] and all(item["passed"] for item in result["counts"].values())
    surface = ROOT / "parity/mesh-surface-widths/probe.gd"
    surface_reference = project / "mesh_surface_widths_probe.gd"
    surface_reference.write_text(surface.read_text().replace("kotlin_blend_shape_mesh.kt", "BlendShapeMeshReference.cs"))
    result["surface_widths"] = {}
    expected_surface = (
        "MESH_SURFACE_WIDTHS_SHARED indexed=true unindexed=true uint32_format=true empty=true skipped=true recovered=true"
    )
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, surface_reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, surface, [])):
        log = LOGS / f"csharp-reference-mesh-surface-widths-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
                                    "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        workflow = prefixed(output, "MESH_SURFACE_WIDTHS_SHARED ")
        refusals = prefixed(output, "MESH_SURFACE_WIDTHS_REFUSALS ")
        diagnostics = dev.engine_diagnostic_lines(output)
        expected_refusals = "typed" if lang == "csharp" else ",".join(["true"] * 8)
        result["surface_widths"][lang] = {
            "exit": code, "seconds": seconds, "workflow": workflow, "refusals": refusals, "diagnostics": diagnostics,
            "log": log.name,
            "passed": code == 0 and workflow == [expected_surface] and not diagnostics
            and refusals == [f"MESH_SURFACE_WIDTHS_REFUSALS {expected_refusals}"]
            and prefixed(output, "MESH_SURFACE_WIDTHS_RESULT ") == ["MESH_SURFACE_WIDTHS_RESULT failures=0"],
        }
    result["passed"] = result["passed"] and all(item["passed"] for item in result["surface_widths"].values())
    return result


def compare_text_server_enum_policy(binary, project, env, dev, name, scripts, marker, invalid_rows):
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    shared = [f"{marker}_POLICY registered=true defaults=true settings=true isolated=true "
              "released=true reset=true removed=true"]
    refused = [f"{marker}_REFUSALS checked={len(invalid_rows)} refused=true values={invalid_rows}"]
    result = {}
    for language, engine, workspace in (("csharp", binary, project), ("kotlin", dev.ENGINE, dev.PROJECT)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace("@SCRIPT@", f"res://scripts/{scripts[language]}"))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(driver)],
            log, env=env, timeout=30,
        )
        item = result[language] = {
            "exit": code, "seconds": seconds, "workflow": prefixed(output, f"{marker}_POLICY "),
            "refusals": prefixed(output, f"{marker}_REFUSALS "), "diagnostics": dev.engine_diagnostic_lines(output),
            "log": log.name,
        }
        item["passed"] = code == 0 and item["workflow"] == shared and not item["diagnostics"]
        if language == "kotlin":
            item["cleanup"] = kotlin_instance_cleanup(output)
            item["passed"] &= item["refusals"] == refused and item["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_font_rasterization_policy(binary, project, env, dev):
    scripts = {"csharp": "FontRasterizationPolicyReference.cs", "kotlin": "kotlin_font_rasterization_policy.kt"}
    return compare_text_server_enum_policy(binary, project, env, dev, "font-rasterization-policy",
                                           scripts, "FONT_RASTERIZATION", [[0, 0, 0, 0]] * 6)


def compare_text_layout_policy(binary, project, env, dev):
    scripts = {"csharp": "TextLayoutPolicyReference.cs", "kotlin": "kotlin_text_layout_policy.kt"}
    return compare_text_server_enum_policy(binary, project, env, dev, "text-layout-policy",
                                           scripts, "TEXT_LAYOUT", [[0, 1, 0, 0]] * 4)


def compare_font_metrics_text_server(binary, project, env, dev):
    driver = ROOT / "parity/font-metrics-text-server/probe.gd"
    reference = project / "font_metrics_text_server_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_font_metrics_text_server.kt", "FontMetricsTextServerReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-font-metrics-text-server-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "FONT_METRICS_TEXT_SERVER "),
                        "cache_info": prefixed(output, "FONT_CACHE_INFO_SHARED "),
                        "contours": prefixed(output, "FONT_GLYPH_CONTOURS_SHARED "),
                        "catalog": prefixed(output, "FONT_GLYPH_CATALOG_SHARED "),
                        "support_overrides": prefixed(output, "FONT_SUPPORT_OVERRIDES_SHARED "),
                        "support_overrides_native": prefixed(output, "FONT_SUPPORT_OVERRIDES_NATIVE "),
                        "variation_axes": prefixed(output, "FONT_VARIATION_AXES_SHARED "),
                        "stock_variation_axes": prefixed(output, "FONT_STOCK_VARIATION_AXES_SHARED "),
                        "variation_lookup": prefixed(output, "FONT_VARIATION_LOOKUP_SHARED "),
                        "variation_lookup_native": prefixed(output, "FONT_VARIATION_LOOKUP_NATIVE "),
                        "variation_coordinates": prefixed(output, "FONT_VARIATION_COORDINATES_SHARED "),
                        "resource_opentype": prefixed(output, "FONT_RESOURCE_OPENTYPE_SHARED "),
                        "feature_callbacks": prefixed(output, "FONT_FEATURE_CALLBACKS_SHARED "),
                        "open_type_names": prefixed(output, "FONT_OPEN_TYPE_NAMES_SHARED "),
                        "supported_features": prefixed(output, "FONT_SUPPORTED_FEATURES_SHARED "),
                        "variation_callbacks": prefixed(output, "FONT_VARIATION_CALLBACKS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.FONT_METRICS_TEXT_SERVER_PROBE_RESULT]
                           and item["cache_info"] == [dev.FONT_CACHE_INFO_SHARED_RESULT]
                           and item["contours"] == [dev.FONT_GLYPH_CONTOURS_SHARED_RESULT]
                           and item["catalog"] == [dev.FONT_GLYPH_CATALOG_SHARED_RESULT]
                           and item["support_overrides"] == [dev.FONT_SUPPORT_OVERRIDES_SHARED_RESULT]
                           and item["support_overrides_native"] == [dev.FONT_SUPPORT_OVERRIDES_NATIVE_RESULT]
                           and item["variation_axes"] == [dev.FONT_VARIATION_AXES_SHARED_RESULT]
                           and item["stock_variation_axes"] == [dev.FONT_STOCK_VARIATION_AXES_SHARED_RESULT]
                           and item["variation_lookup"] == [dev.FONT_VARIATION_LOOKUP_SHARED_RESULT]
                           and item["variation_lookup_native"] == (
                               [dev.FONT_VARIATION_LOOKUP_KOTLIN_RESULT] if lang == "kotlin" else [])
                           and item["variation_coordinates"] == [dev.FONT_VARIATION_COORDINATES_SHARED_RESULT]
                           and item["resource_opentype"] == [dev.FONT_RESOURCE_OPENTYPE_SHARED_RESULT]
                           and item["feature_callbacks"] == [dev.FONT_FEATURE_CALLBACKS_SHARED_RESULT]
                           and item["open_type_names"] == [dev.FONT_OPEN_TYPE_NAMES_SHARED_RESULT]
                           and item["supported_features"] == [dev.FONT_SUPPORTED_FEATURES_SHARED_RESULT]
                           and item["variation_callbacks"] == [dev.FONT_VARIATION_CALLBACKS_SHARED_RESULT]
                           and not item["diagnostics"] for lang, item in result.items())
    return result


def compare_locale_text_server(binary, project, env, dev):
    driver = ROOT / "parity/locale-text-server/probe.gd"
    reference = project / "locale_text_server_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_locale_text_server.kt", "LocaleTextServerReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-locale-text-server-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "LOCALE_TEXT_SERVER "),
                        "shaping": prefixed(output, "TEXT_SERVER_SHAPING_SHARED "),
                        "object_keys": prefixed(output, "TEXT_SERVER_OBJECT_KEYS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.LOCALE_TEXT_SERVER_PROBE_RESULT]
                           and item["shaping"] == [dev.TEXT_SERVER_SHAPING_SHARED_RESULT]
                           and item["object_keys"] == [dev.TEXT_SERVER_OBJECT_KEYS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_integer_widths(binary, project, env, dev, name, fixture, marker):
    driver = ROOT / "parity" / name / "probe.gd"
    stem = name.replace("-", "_")
    reference = project / f"{stem}_probe.gd"
    reference.write_text(driver.read_text().replace(f"kotlin_{stem}.kt", f"{fixture}Reference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-{name}-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, f"{marker} "),
                        "passed": code == 0 and dev.integer_widths_passed(output, marker, kotlin=lang == "kotlin"),
                        "log": log.name}
        if marker == "NATIVE_INTEGER_WIDTHS":
            result[lang]["float_widths"] = prefixed(output, "NATIVE_FLOAT_WIDTHS ")
            result[lang]["float_refusal"] = prefixed(output, "NATIVE_FLOAT_WIDTHS_KOTLIN ")
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_rendering_integer_widths(binary, project, env, dev):
    return compare_integer_widths(binary, project, env, dev, "rendering-integer-widths",
                                  "RenderingIntegerWidths", "RENDERING_INTEGER_WIDTHS")


def compare_native_integer_widths(binary, project, env, dev):
    return compare_integer_widths(binary, project, env, dev, "native-integer-widths",
                                  "NativeIntegerWidths", "NATIVE_INTEGER_WIDTHS")


def compare_handwritten_integer_widths(binary, project, env, dev):
    return compare_integer_widths(binary, project, env, dev, "handwritten-integer-widths",
                                  "HandwrittenIntegerWidths", "HANDWRITTEN_INTEGER_WIDTHS")


def compare_camera_feed(binary, project, env, dev):
    driver = ROOT / "parity/camera-feed/probe.gd"
    reference = project / "camera_feed_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_camera_feed.kt", "CameraFeedReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-camera-feed-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "CAMERA_FEED "),
                        "format_options": prefixed(output, "CAMERA_FEED_FORMAT_OPTIONS "),
                        "format_options_native": prefixed(output, "CAMERA_FEED_FORMAT_OPTIONS_NATIVE "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.CAMERA_FEED_PROBE_RESULT]
                           and item["format_options"] == [
                               "CAMERA_FEED_FORMAT_OPTIONS accepted=true applied=true isolated=true atomic=true"]
                           and not item["diagnostics"] for item in result.values())
    result["passed"] &= result["kotlin"]["format_options_native"] == [
        "CAMERA_FEED_FORMAT_OPTIONS_NATIVE refused=true callback_skipped=true unchanged=true released=true"]
    return result


def compare_image_format_loader(binary, project, env, dev):
    driver = ROOT / "parity/image-format-loader/probe.gd"
    reference = project / "image_format_loader_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_image_format_loader.kt", "ImageFormatLoaderReference.cs"))
    result = {}
    expected = ("IMAGE_LOADER_SHARED unavailable=true held=true decoded=true rejected=true "
                "image_refs_released=true removed=true reinstalled=true counted=true freed=true fixtures_removed=true")
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        diagnostic_paths = ["error"] * (6 if lang == "kotlin" else 1) + ["corrupt"]
        expected_diagnostics = [
            rf"ERROR: Error loading image: 'user://parity-loader-{kind}-[0-9]+\.kpix'\."
            for kind in diagnostic_paths
        ]
        log = LOGS / f"csharp-reference-image-format-loader-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=45)
        diagnostics = dev.engine_diagnostic_lines(output)
        result[lang] = {"exit": code, "seconds": seconds, "workflow": prefixed(output, "IMAGE_LOADER_SHARED "),
                        "result": prefixed(output, "IMAGE_LOADER_RESULT "),
                        "lifetime": prefixed(output, "IMAGE_LOADER_LIFETIME "),
                        "dimensions": prefixed(output, "IMAGE_INT32_SHARED "),
                        "width_refusal": prefixed(output, "IMAGE_INT32_KOTLIN "),
                        "errors": prefixed(output, "IMAGE_LOADER_ERROR_SHARED "),
                        "invalid_errors": prefixed(output, "IMAGE_LOADER_ERROR_KOTLIN "),
                        "diagnostics": diagnostics,
                        "expected_diagnostics": len(diagnostics) == len(expected_diagnostics) and all(
                            re.fullmatch(pattern, line) for pattern, line in zip(expected_diagnostics, diagnostics)),
                        "log": log.name,
                        "leaks": bool(re.search(r"ObjectDB instances were leaked|RIDs? .*were leaked|RID allocations.*leaked", output))}
    result["passed"] = all(
        row["exit"] == 0 and row["workflow"] == [expected] and row["result"] == ["IMAGE_LOADER_RESULT failures=0"]
        and row["expected_diagnostics"] and row["errors"] == ["IMAGE_LOADER_ERROR_SHARED preserved=true"]
        and not row["leaks"] and row["dimensions"] == ["IMAGE_INT32_SHARED dimensions=true"]
        for row in result.values()) and (
        result["kotlin"]["width_refusal"] == ["IMAGE_INT32_KOTLIN refused_without_mutation=true"]
        and not result["csharp"]["width_refusal"]
        and result["kotlin"]["invalid_errors"] == ["IMAGE_LOADER_ERROR_KOTLIN rejected_invalid=true"]
        and not result["csharp"]["invalid_errors"]
        and result["kotlin"]["lifetime"] == ["IMAGE_LOADER_LIFETIME immediate_image_release=true managed_dispose=false"]
        and result["csharp"]["lifetime"] == ["IMAGE_LOADER_LIFETIME immediate_image_release=false managed_dispose=true"])
    return result


def compare_physics_shape_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/physics-shape-snapshots/probe.gd"
    reference = project / "physics_shape_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_physics_shape_snapshots.kt", "PhysicsShapeSnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-physics-shape-snapshots-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "PHYSICS_SHAPE_SNAPSHOTS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.PHYSICS_SHAPE_SNAPSHOTS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_physics_ray_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/physics-ray-snapshots/probe.gd"
    reference = project / "physics_ray_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_physics_ray_snapshots.kt", "PhysicsRaySnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-physics-ray-snapshots-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "PHYSICS_RAY_SNAPSHOTS_SHARED "),
                        "widths": prefixed(output, "PHYSICS_INTEGER_WIDTHS "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.PHYSICS_RAY_SNAPSHOTS_SHARED_RESULT]
                           and item["widths"] == [dev.PHYSICS_INTEGER_WIDTHS_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_physics_motion_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/physics-motion-snapshots/probe.gd"
    reference = project / "physics_motion_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_physics_motion_snapshots.kt", "PhysicsMotionSnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-physics-motion-snapshots-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "PHYSICS_MOTION_SNAPSHOTS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.PHYSICS_MOTION_SNAPSHOTS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_physics_contact_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/physics-contact-snapshots/probe.gd"
    reference = project / "physics_contact_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_physics_contact_snapshots.kt", "PhysicsContactSnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-physics-contact-snapshots-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "PHYSICS_CONTACT_SNAPSHOTS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.PHYSICS_CONTACT_SNAPSHOTS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_physics_body_motion_snapshots(binary, project, env, dev):
    driver = ROOT / "parity/physics-body-motion-snapshots/probe.gd"
    reference = project / "physics_body_motion_snapshots_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_physics_body_motion_snapshots.kt", "PhysicsBodyMotionSnapshotsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-physics-body-motion-snapshots-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "PHYSICS_BODY_MOTION_SNAPSHOTS_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.PHYSICS_BODY_MOTION_SNAPSHOTS_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_rpc_payload(binary, project, env, dev):
    driver = ROOT / "parity/rpc-payload/probe.gd"
    reference = project / "rpc_payload_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_rpc_payload_api.kt", "RpcPayloadApiReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-rpc-payload-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "RPC_PAYLOAD_SHARED "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == [dev.RPC_PAYLOAD_SHARED_RESULT]
                           and not item["diagnostics"] for item in result.values())
    return result


def compare_multiplayer_callback_ids(binary, project, env, dev):
    driver = ROOT / "parity/multiplayer-callback-ids/probe.gd"
    reference = project / "multiplayer_callback_ids_probe.gd"
    reference.write_text(driver.read_text())
    shared = ["42:314", "2147483647:-2147483648", "-2147483648:2147483647"]
    result = {}
    for lang, engine, workspace, probe, extra in (
            ("csharp", binary, project, reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-multiplayer-callback-ids-{lang}.log"
        command = [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
                   "--quit-after", "600", "--script", str(probe), *extra]
        code, output, seconds = run(command, log, env=env, timeout=30)
        trace = prefixed(output, "MULTIPLAYER_CALLBACK_ID ")
        diagnostics = dev.engine_diagnostic_lines(output)
        expected = shared if lang == "csharp" else shared + ["1:0", "1:0", "1:314", "42:0"]
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
                        "passed": code == 0 and trace == [f"MULTIPLAYER_CALLBACK_ID {pair}" for pair in expected]
                        and prefixed(output, "MULTIPLAYER_CALLBACK_ID_RESULT ") ==
                        ["MULTIPLAYER_CALLBACK_ID_RESULT defaults=true failures=0"] and not diagnostics}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_multiplayer_admission(binary, project, env, dev):
    driver = ROOT / "parity/multiplayer-admission/probe.gd"
    reference = project / "multiplayer_admission_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_packet_peer.kt", "MultiplayerAdmissionReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-multiplayer-admission-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds,
                        "workflow": prefixed(output, "MULTIPLAYER_ADMISSION "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = ["MULTIPLAYER_ADMISSION assigned=true initial=true enabled=true relay_disabled=true "
                "reset=true commands=true detached=true disconnected=true"]
    result["passed"] = all(item["exit"] == 0 and item["workflow"] == expected and not item["diagnostics"]
                           for item in result.values())
    widths = ROOT / "parity/multiplayer-peer-widths/probe.gd"
    widths_reference = project / "multiplayer_peer_widths_probe.gd"
    widths_reference.write_text(widths.read_text().replace("kotlin_packet_peer.kt", "MultiplayerAdmissionReference.cs"))
    result["widths"] = {}
    expected_widths = ("MULTIPLAYER_PEER_WIDTHS_SHARED assigned=true ordinary=true exact=true zero=true "
                       "recovered=true detached=true released=true")
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, widths_reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, widths, [])):
        log = LOGS / f"csharp-reference-multiplayer-peer-widths-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
             "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        workflow = prefixed(output, "MULTIPLAYER_PEER_WIDTHS_SHARED ")
        refusals = prefixed(output, "MULTIPLAYER_PEER_WIDTHS_REFUSALS ")
        expected_refusals = "typed" if lang == "csharp" else ",".join(["true"] * 10)
        expected_enums = "typed" if lang == "csharp" else ",".join(["true"] * 12)
        enums = prefixed(output, "MULTIPLAYER_PEER_ENUMS ")
        diagnostics = dev.engine_diagnostic_lines(output)
        result["widths"][lang] = {
            "exit": code, "seconds": seconds, "workflow": workflow, "refusals": refusals, "enums": enums, "diagnostics": diagnostics,
            "log": log.name, "passed": code == 0 and workflow == [expected_widths] and not diagnostics
            and refusals == [f"MULTIPLAYER_PEER_WIDTHS_REFUSALS {expected_refusals}"]
            and enums == [f"MULTIPLAYER_PEER_ENUMS exact=true recovered=true refusals={expected_enums}"]
            and prefixed(output, "MULTIPLAYER_PEER_WIDTHS_RESULT ") == ["MULTIPLAYER_PEER_WIDTHS_RESULT failures=0"],
        }
    result["packet_errors"] = compare_native_extension_widths(
        "multiplayer-packet-errors", "MULTIPLAYER_PACKET_ERRORS", {},
        "valid=true payload=true recovered=true calls=true released=true", 6, binary, project, env, dev,
    )
    result["passed"] = (result["passed"] and all(item["passed"] for item in result["widths"].values())
                        and result["packet_errors"]["passed"])
    return result


def compare_web_rtc_channel_widths(binary, project, env, dev):
    driver = ROOT / "parity/webrtc-channel-widths/probe.gd"
    reference = project / "webrtc_channel_widths_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_webrtc_channel_widths.kt", "WebRtcChannelWidthsReference.cs"))
    expected = ("WEBRTC_CHANNEL_WIDTHS_SHARED poll=true ordinary=true signed=true zero=true "
                "sentinel=true recovered=true closed=true released=true")
    result = {}
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-webrtc-channel-widths-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
             "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        workflow = prefixed(output, "WEBRTC_CHANNEL_WIDTHS_SHARED ")
        refusals = prefixed(output, "WEBRTC_CHANNEL_WIDTHS_REFUSALS ")
        expected_refusals = "typed" if lang == "csharp" else ",".join(["true"] * 10)
        expected_enums = "typed" if lang == "csharp" else ",".join(["true"] * 8)
        enums = prefixed(output, "WEBRTC_CHANNEL_ENUMS ")
        diagnostics = dev.engine_diagnostic_lines(output)
        result[lang] = {
            "exit": code, "seconds": seconds, "workflow": workflow, "refusals": refusals, "enums": enums, "diagnostics": diagnostics,
            "log": log.name, "passed": code == 0 and workflow == [expected] and not diagnostics
            and refusals == [f"WEBRTC_CHANNEL_WIDTHS_REFUSALS {expected_refusals}"]
            and enums == [f"WEBRTC_CHANNEL_ENUMS modes_states=true recovered=true refusals={expected_enums}"]
            and prefixed(output, "WEBRTC_CHANNEL_WIDTHS_RESULT ") == ["WEBRTC_CHANNEL_WIDTHS_RESULT failures=0"],
        }
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_xr_status_widths(binary, project, env, dev):
    return compare_native_extension_widths(
        "xr-status", "XR_STATUS_ENUM", {"kotlin_xr_status_modes": "XrStatusModesReference"},
        "stock=true registered=true exact=true recovered=true released=true", 11, binary, project, env, dev,
    )


def compare_resource_saver_errors(binary, project, env, dev):
    return compare_native_extension_widths(
        "resource-saver-errors", "RESOURCE_SAVER_ERROR_ENUM",
        {"kotlin_resource_saver_errors": "ResourceSaverErrorsReference"},
        "stock=true exact=true recovered=true unregistered=true released=true", 10, binary, project, env, dev,
    )


def compare_multiplayer_command_errors(binary, project, env, dev):
    return compare_native_extension_widths(
        "multiplayer-command-errors", "MULTIPLAYER_COMMAND_ENUM",
        {"kotlin_multiplayer_command_errors": "MultiplayerCommandErrorsReference"},
        "stock=true exact=true recovered=true refused=true released=true", 20, binary, project, env, dev,
    )


def verify_webrtc_mesh_reference(binary, env):
    log = LOGS / "csharp-reference-webrtc-mesh.log"
    code, output, seconds = run(
        [sys.executable, "-B", "parity/webrtc_mesh.py", "--dotnet-app", str(binary.parents[2]),
         "--dotnet", str(DOTNET)], log, cwd=ROOT, env=env, timeout=180)
    trace = prefixed(output, "WEBRTC_MESH_RESULT ")
    return {
        "exit": code, "seconds": seconds, "trace": trace, "log": log.name,
        "passed": code == 0 and trace == ["WEBRTC_MESH_RESULT created_channels=3 peers=2 reconnect=true failures=0"]
        and prefixed(output, "WEBRTC_MESH_VIEW ") == ["WEBRTC_MESH_VIEW mode=csharp-native verified=true"],
    }


def verify_scene_state_snapshot_reference(binary, env):
    from parity.scene_state_snapshots import EXPECTED

    log = LOGS / "csharp-reference-scene-state-snapshots.log"
    code, output, seconds = run(
        [sys.executable, "-B", "parity/scene_state_snapshots.py", "--dotnet-app", str(binary.parents[2]),
         "--dotnet", str(DOTNET)], log, cwd=ROOT, env=env, timeout=180)
    trace = prefixed(output, "SCENE_STATE_RESULT ")
    return {
        "exit": code, "seconds": seconds, "trace": trace, "log": log.name,
        "passed": code == 0 and trace == [EXPECTED]
        and prefixed(output, "SCENE_STATE_LEGACY ") == ["SCENE_STATE_LEGACY mode=csharp-native verified=true"],
    }


def compare_web_rtc_peer_commands(binary, project, env, dev):
    return compare_native_extension_widths(
        "webrtc-peer-commands", "WEBRTC_PEER_COMMAND_ENUM", {"kotlin_webrtc_peer_states": "WebRtcPeerStatesReference"},
        "stock=true exact=true recovered=true released=true", 25, binary, project, env, dev,
    )


def compare_web_rtc_peer_widths(binary, project, env, dev):
    return compare_native_extension_widths(
        "webrtc-peer", "WEBRTC_PEER_ENUM", {"kotlin_webrtc_peer_states": "WebRtcPeerStatesReference"},
        "stock=true exact=true recovered=true closed=true released=true", 12, binary, project, env, dev,
    )


def compare_stream_packet_extension_widths(binary, project, env, dev):
    driver = ROOT / "parity/stream-packet-extension-widths/probe.gd"
    reference = project / "peer_extension_widths_probe.gd"
    reference.write_text(driver.read_text()
                         .replace("kotlin_packet_extension_width.kt", "PacketExtensionWidthReference.cs")
                         .replace("kotlin_stream_extension_width.kt", "StreamExtensionWidthReference.cs"))
    expected = "PEER_EXTENSION_WIDTHS_SHARED ordinary=true zero=true signed=true recovered=true released=true"
    result = {}
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-peer-extension-widths-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
             "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        workflow = prefixed(output, "PEER_EXTENSION_WIDTHS_SHARED ")
        refusals = prefixed(output, "PEER_EXTENSION_WIDTHS_REFUSALS ")
        expected_refusals = "typed" if lang == "csharp" else ",".join(["true"] * 4)
        diagnostics = dev.engine_diagnostic_lines(output)
        result[lang] = {
            "exit": code, "seconds": seconds, "workflow": workflow, "refusals": refusals, "diagnostics": diagnostics,
            "log": log.name, "passed": code == 0 and workflow == [expected] and not diagnostics
            and refusals == [f"PEER_EXTENSION_WIDTHS_REFUSALS {expected_refusals}"]
            and prefixed(output, "PEER_EXTENSION_WIDTHS_RESULT ") == ["PEER_EXTENSION_WIDTHS_RESULT failures=0"],
        }
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_render_text_extension_widths(binary, project, env, dev):
    return compare_native_extension_widths(
        "render-text", "RENDER_TEXT_WIDTHS",
        {"kotlin_render_scene_width": "RenderSceneWidthReference", "kotlin_text_run_width": "TextRunWidthReference",
         "kotlin_render_data_probe": "RenderDataReference"},
        "views=true sizes=true directions=true arguments=true recovered=true released=true "
        "defaults=true camera=true eye_offsets=true view_projections=true uniform=true "
        "data_defaults=true data_dispatch=true data_wrapper=true data_cleared=true data_preserved=true", 12,
        binary, project, env, dev)


def compare_direct_body_extension_widths(binary, project, env, dev):
    return compare_native_extension_widths(
        "direct-body", "DIRECT_BODY_WIDTHS",
        {"kotlin_direct_body_2d_width": "DirectBody2DWidthReference",
         "kotlin_direct_body_3d_width": "DirectBody3DWidthReference"},
        "ordinary=true signed=true unsigned=true indices=true recovered=true released=true", 14,
        binary, project, env, dev)


def compare_cursor_layer_extension_widths(binary, project, env, dev):
    return compare_native_extension_widths(
        "cursor-layer", "CURSOR_LAYER_WIDTHS",
        {"kotlin_cursor_width": "CursorWidthReference", "kotlin_layer_type_width": "LayerTypeWidthReference"},
        "selected=true arguments=true enum=true recovered=true released=true", 20,
        binary, project, env, dev)


def compare_native_extension_widths(name, marker, scripts, workflow_text, refusal_count, binary, project, env, dev):
    driver = ROOT / "parity" / f"{name}-extension-widths" / "probe.gd"
    reference = project / f"{name.replace('-', '_')}_extension_widths_probe.gd"
    source = driver.read_text()
    for kotlin, csharp in scripts.items():
        source = source.replace(f"{kotlin}.kt", f"{csharp}.cs")
    reference.write_text(source)
    expected = f"{marker}_SHARED {workflow_text}"
    result = {}
    for lang, engine, workspace, probe, options in (
            ("csharp", binary, project, reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-{name}-widths-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
             "--quit-after", "600", "--script", str(probe), *options], log, env=env, timeout=45)
        workflow = prefixed(output, f"{marker}_SHARED ")
        refusals = prefixed(output, f"{marker}_REFUSALS ")
        expected_refusals = "typed" if lang == "csharp" else "[" + ", ".join(["true"] * refusal_count) + "]"
        diagnostics = dev.engine_diagnostic_lines(output)
        result[lang] = {
            "exit": code, "seconds": seconds, "workflow": workflow, "refusals": refusals,
            "diagnostics": diagnostics, "log": log.name,
            "passed": code == 0 and workflow == [expected] and not diagnostics
            and refusals == [f"{marker}_REFUSALS {expected_refusals}"]
            and prefixed(output, f"{marker}_RESULT ") == [f"{marker}_RESULT failures=0"],
        }
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_layout_minimum_size(binary, project, env, dev):
    return compare_native_extension_widths(
        "layout-minimum-size", "LAYOUT_MINIMUM_SIZE",
        {"control_virtuals": "ControlVirtuals", "kotlin_style_box": "StyleBoxDrawRectReference"},
        "control=true style=true panel=true recovery=true", 8, binary, project, env, dev)


def compare_name_keyed_groups(binary, project, env, dev):
    driver = ROOT / "parity/name-keyed-integer-groups/probe.gd"
    reference = project / "name_keyed_integer_groups_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_name_keyed_integer_groups.kt", "NameKeyedIntegerGroupsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-name-keyed-groups-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "NAME_KEYED_GROUPS_"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = [dev.NAME_KEYED_GROUPS_SHARED_RESULT, "NAME_KEYED_GROUPS_RESULT failures=0"]
    result["passed"] = all(item["exit"] == 0 and item["trace"] == expected and not item["diagnostics"]
                           for item in result.values())
    return result


def compare_named_weight_profiles(binary, project, env, dev):
    driver = ROOT / "parity/named-weight-profiles/probe.gd"
    reference = project / "named_weight_profiles_probe.gd"
    reference.write_bytes(driver.read_bytes())
    result = {}
    for lang, engine, workspace, probe, script in (
            ("csharp", binary, project, reference, "NamedWeightProfilesReference.cs"),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, "kotlin_weight_profiles.kt")):
        log = LOGS / f"csharp-reference-named-weight-profiles-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", f"res://scripts/{script}"], log, env=env, timeout=60)
        diagnostics = dev.engine_diagnostic_lines(output)
        trace = prefixed(output, "WEIGHT_PROFILES ")
        indexed = prefixed(output, "INDEXED_WEIGHT_PROFILE_SHARED ")
        text = prefixed(output, "TEXT_WEIGHT_PROFILE_SHARED ")
        int32 = prefixed(output, "INT32_WEIGHT_PROFILE_SHARED ")
        persistence = [line for line in output.splitlines() if line.startswith((
            "INDEXED_WEIGHT_PROFILE_PERSISTENCE_SHAPE ", "TEXT_WEIGHT_PROFILE_PERSISTENCE_SHAPE ",
            "INT32_WEIGHT_PROFILE_PERSISTENCE_SHAPE "))]
        expected = " defaults=true exact=true typed=true persisted=true"
        binary_inner = "typed" if lang == "kotlin" else "untyped_inner"
        expected_persistence = [f"{kind}_WEIGHT_PROFILE_PERSISTENCE_SHAPE text_typed=true binary={binary_inner}"
                                for kind in ("INDEXED", "TEXT", "INT32")]
        valid = (code == 0 and trace == [dev.NAMED_WEIGHT_PROFILES_SHARED_RESULT]
                 and indexed == ["INDEXED_WEIGHT_PROFILE_SHARED" + expected]
                 and text == ["TEXT_WEIGHT_PROFILE_SHARED" + expected]
                 and int32 == ["INT32_WEIGHT_PROFILE_SHARED" + expected]
                 and persistence == expected_persistence)
        if lang == "kotlin":
            valid = (valid and dev.NAMED_WEIGHT_PROFILES_KOTLIN_RESULT in output
                     and dev.named_weight_profiles_refusal_diagnostics(diagnostics))
        else:
            valid = valid and not diagnostics
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "indexed": indexed, "text": text, "int32": int32,
                        "persistence": persistence, "diagnostics": diagnostics, "log": log.name, "passed": valid}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_nested_int64_map(binary, project, env, dev):
    driver = ROOT / "parity/nested-int64-map/probe.gd"
    reference = project / "nested_int64_map_probe.gd"
    reference.write_text(driver.read_text().replace("container_meta_store.kt", "NestedInt64MapReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (("csharp", binary, project, reference),
                                          ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-nested-int64-map-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe)],
                                    log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "NESTED_INT64_MAP "),
                        "variants": prefixed(output, "NESTED_INT64_VARIANTS "),
                        "unsigned": prefixed(output, "NESTED_ULONG_MAP "),
                        "indexed_unsigned": prefixed(output, "NESTED_INTEGRAL_ULONG_MAP "),
                        "mixed": prefixed(output, "NESTED_MIXED_GROUPS "),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = ("NESTED_INT64_MAP exact=true typed={typed} detached=true refused=true "
                "return_refused=true recovered=true released=true")
    variants = "NESTED_INT64_VARIANTS exact=true typed={typed} detached=true bounded=true refused=true"
    unsigned = "NESTED_ULONG_MAP exact=true unsigned_order=true detached=true binding_shape=true refused=true"
    indexed = "NESTED_INTEGRAL_ULONG_MAP exact=true unsigned_order=true detached=true binding_shape=true refused=true"
    kotlin_errors = result["kotlin"]["diagnostics"]
    result["passed"] = (result["kotlin"]["exit"] == result["csharp"]["exit"] == 0
                        and result["kotlin"]["trace"] == [expected.format(typed="true")]
                        and result["csharp"]["trace"] == [expected.format(typed="false")]
                        and result["kotlin"]["variants"] == [variants.format(typed="true")]
                        and result["csharp"]["variants"] == [variants.format(typed="false")]
                        and result["kotlin"]["unsigned"] == result["csharp"]["unsigned"] == [unsigned]
                        and result["kotlin"]["indexed_unsigned"] == result["csharp"]["indexed_unsigned"] == [indexed]
                        and result["kotlin"]["mixed"] == result["csharp"]["mixed"] == [
                            "NESTED_MIXED_GROUPS cases=14 exact=true shape=true detached=true refused=true"]
                        and not result["csharp"]["diagnostics"] and len(kotlin_errors) == 34
                        and all("Cannot convert argument 1 from Dictionary to Dictionary" in error for error in kotlin_errors))
    return result


def compare_material_properties(binary, project, env, dev):
    scene = ROOT / "parity/material-properties/probe.gd"
    reference = project / "material_properties_probe.gd"
    reference.write_text(scene.read_text().replace("kotlin_material_properties_probe.kt",
                                                   "MaterialPropertiesReference.cs"))
    expected = ("MATERIAL_PROPERTIES hidden=true pass_only=true priority_only=true "
                "saved_pass=true saved_priority=true cleared=true released=true")
    shader = "MATERIAL_SHADER_QUERY no_material=true single=true multiple=true changed=true shader=true"
    mode_domain = ("MATERIAL_SHADER_MODE_DOMAIN positive_refused=true negative_refused=true "
                   "domain_refused=true recovered=true queried=true")
    mismatch = "WARNING: ShaderMaterial passed to blit_rect() is not a texture_blit shader. Using default instead."
    result = {}
    for lang, engine, path, driver in (("csharp", binary, project, reference),
                                       ("kotlin", dev.ENGINE, dev.PROJECT, scene)):
        log = LOGS / f"csharp-reference-material-properties-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(path), "--script", str(driver)],
                                    log, env=env, timeout=90)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "MATERIAL_PROPERTIES"),
                        "shader_queries": prefixed(output, "MATERIAL_SHADER_QUERY"),
                        "mode_domain": prefixed(output, "MATERIAL_SHADER_MODE_DOMAIN"),
                        "warnings": prefixed(output, "WARNING:"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and not item["diagnostics"] and item["trace"] == [expected]
                           and item["shader_queries"] == [shader]
                           and item["mode_domain"] == ([mode_domain] if lang == "kotlin" else [])
                           and item["warnings"] == [mismatch] * (3 if lang == "kotlin" else 1)
                           for lang, item in result.items())
    return result


def compare_texture_format_widths(binary, project, env, dev):
    return compare_native_extension_widths(
        "texture-format", "TEXTURE_FORMAT_ENUM", {
            "kotlin_texture": "KotlinTexture",
            "kotlin_texture_layered_probe": "TextureLayersReference",
            "kotlin_texture_volume_probe": "TextureVolumeReference",
        },
        "stock=true exact=true recovered=true released=true", 21, binary, project, env, dev,
    )


def compare_texture_callback_dimensions(binary, project, env, dev):
    driver = ROOT / "parity/texture-callback-dimensions/probe.gd"
    reference = project / "texture_callback_dimensions_probe.gd"
    reference.write_text(driver.read_text())
    result = {}
    for language, engine, workspace, probe, extra in (
            ("csharp", binary, project, reference, ["--", "--csharp"]),
            ("kotlin", dev.ENGINE, dev.PROJECT, driver, [])):
        log = LOGS / f"csharp-reference-texture-callback-dimensions-{language}.log"
        command = [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace),
                   "--quit-after", "600", "--script", str(probe), *extra]
        code, output, seconds = run(command, log, env=env, timeout=30)
        expected_wide = "[]" if language == "csharp" else "[[0, 0, 17], [31, 19, 0]]"
        expected = [
            f"TEXTURE_DIMENSION {kind} normal=[24, -2147483648, 2147483647] "
            f"endpoint=[2147483647, 9, -2147483648] wide={expected_wide}"
            for kind in ("2d", "layered", "3d")
        ]
        trace = prefixed(output, "TEXTURE_DIMENSION ")
        diagnostics = dev.engine_diagnostic_lines(output)
        result[language] = {"exit": code, "seconds": seconds, "trace": trace, "log": log.name,
                            "diagnostics": diagnostics,
                            "passed": code == 0 and trace == expected and not diagnostics and
                            prefixed(output, "TEXTURE_DIMENSION_RESULT ") ==
                            ["TEXTURE_DIMENSION_RESULT released=true failures=0"]}
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_texture_volume(binary, project, env, dev):
    scene = ROOT / "parity/texture-volume/probe.gd"
    reference = project / "texture_volume_probe.gd"
    reference.write_text(scene.read_text().replace("kotlin_texture_volume_probe.kt", "TextureVolumeReference.cs")
                         .replace("kotlin_texture_layered_probe.kt", "TextureLayersReference.cs"))
    result = {}
    markers = ["TEXTURE_REFERENCES [true, true, true, true]",
               "TEXTURE_VOLUME volume=true layered=true refused=true detached=true released=true"]
    for lang, engine, path, driver in (("csharp", binary, project, reference),
                                       ("kotlin", dev.ENGINE, dev.PROJECT, scene)):
        log = LOGS / f"csharp-reference-texture-volume-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(path), "--script", str(driver)],
                                    log, env=env, timeout=90)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "TEXTURE_"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and not item["diagnostics"] and item["trace"] == markers
                           for item in (result["csharp"], result["kotlin"]))
    return result


def stage_managed_editor_probe(project, workspace, *scripts):
    """Use the built reference assembly without scanning unrelated scenes and addons."""
    (workspace / "scripts").mkdir(parents=True)
    for name in ("project.godot", "CSharpReference.csproj", "nuget.config"):
        shutil.copyfile(project / name, workspace / name)
    for name in scripts:
        shutil.copyfile(project / "scripts" / name, workspace / "scripts" / name)
    output = Path(".godot/mono/temp/bin/Debug")
    shutil.copytree(project / output, workspace / output)


def compare_editor_build_profile(binary, project, env, dev):
    """Compare the same native Build Profile detector, resource cache and lifetime checks."""
    result = {"passed": False}
    driver = (dev.PROJECT / "addons/kotlin-editor-probe/build_profile.gd").read_text()
    expected = ('PROFILE_PROBE imported=true classes=["Curve", "Gradient"] '
                'dependencies=["res://profile_dependency.tres"] released=true')
    for lang, engine in (("csharp", binary), ("kotlin", dev.ENGINE)):
        workspace = WORK / f"build-profile-{lang}"
        if workspace.exists():
            shutil.rmtree(workspace)
        if lang == "csharp":
            stage_managed_editor_probe(project, workspace, "BuildProfileResourceLoader.cs", "BuildProfileImporter.cs",
                                       "TextImporter.cs", "BuildProfileLifetime.cs")
            probe = driver.replace("kotlin_resource_loader.kt", "BuildProfileResourceLoader.cs").replace(
                "kotlin_import_plugin.kt", "BuildProfileImporter.cs")
        else:
            workspace.mkdir()
            (workspace / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="godot-kotlin-build-profile-reference"\n'
                '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
            for script in ("kotlin_resource_loader.kt", "kotlin_import_plugin.kt"):
                stage_kotlin_extension(workspace, script, dev)
            probe = driver
        shutil.copyfile(dev.PROJECT / "icon.svg", workspace / "icon.svg")
        addon = workspace / "addons/build_profile_probe"
        addon.mkdir(parents=True)
        (addon / "probe.gd").write_text(probe)
        (addon / "plugin.cfg").write_text('[plugin]\nname="Build Profile reference"\nscript="probe.gd"\n')
        with (workspace / "project.godot").open("a") as settings:
            settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/build_profile_probe/plugin.cfg")\n')
        log = LOGS / f"csharp-reference-build-profile-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--editor", "--path", str(workspace), "--language", "en"],
            log, env=env, timeout=100)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "PROFILE_PROBE"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and not item["diagnostics"] and item["trace"] == [expected]
                           for item in (result["csharp"], result["kotlin"]))
    return result


TRANSLATION_EDITOR_TRACE = [
    "CSHARP_TRANSLATION extensions_packed=true",
    "CSHARP_TRANSLATION case=on0 dialog=true written=true messages=true callbacks=true cleaned=true",
    "CSHARP_TRANSLATION case=off dialog=true written=true messages=true callbacks=true cleaned=true",
    "CSHARP_TRANSLATION case=on1 dialog=true written=true messages=true callbacks=true cleaned=true",
    "CSHARP_TRANSLATION case=empty dialog=true written=true messages=true callbacks=true cleaned=true",
    "CSHARP_TRANSLATION case=drop dialog=true written=false messages=true callbacks=true cleaned=true",
    "CSHARP_TRANSLATION_RESULT failures=0",
]


def run_editor_asset_workflow(
    binary, project, env, dev, name, scripts, prepare_fixture, *, extra_kotlin_scripts=(), editor_flags=(),
    probe_name=None, languages=("csharp", "kotlin"), probe_source=None,
):
    """Run one shared editor driver in isolated C# and Kotlin projects."""
    result = {"passed": False}
    probe_name = probe_name or name
    probe = probe_source if probe_source is not None else (ROOT / f"parity/csharp-{probe_name}/probe.gd").read_text()
    for lang in languages:
        engine = binary if lang == "csharp" else dev.ENGINE
        workspace = WORK / f"{name}-{lang}"
        if workspace.exists():
            shutil.rmtree(workspace)
        script = scripts[lang]
        if lang == "csharp":
            shutil.copytree(project, workspace)
        else:
            workspace.mkdir()
            (workspace / "project.godot").write_text(
                f'config_version=5\n[application]\nconfig/name="godot-kotlin-{name}-reference"\n'
                '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
            stage_kotlin_extension(workspace, script, dev)
            for extra in extra_kotlin_scripts:
                shutil.copy2(dev.PROJECT / "scripts" / extra, workspace / "scripts" / extra)
        prepare_fixture(workspace)
        warm = LOGS / f"csharp-reference-{name}-{lang}-warmup.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--path", str(workspace), "--import", "--quit-after", "120"],
            warm, env=env, timeout=120)
        item = result[lang] = {"warmup_exit": code, "warmup_seconds": seconds,
                              "warmup_diagnostics": dev.engine_diagnostic_lines(output), "warmup_log": warm.name}
        if code or item["warmup_diagnostics"]:
            return result
        addon = workspace / f"addons/{name}_probe"
        addon.mkdir(parents=True)
        (addon / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{script}"))
        (addon / "plugin.cfg").write_text(f'[plugin]\nname="{name} reference"\nscript="probe.gd"\n')
        with (workspace / "project.godot").open("a") as settings:
            settings.write(f'\n[editor_plugins]\nenabled=PackedStringArray("res://addons/{name}_probe/plugin.cfg")\n')
        events = workspace / "callbacks.log"
        log = LOGS / f"csharp-reference-{name}-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--editor", "--path", str(workspace), "--max-fps", "60", "--quit-after", "2100",
             *editor_flags],
            log, env=dict(env, GODOT_KOTLIN_PIPELINE_LOG=str(events)), timeout=55)
        item.update(exit=code, seconds=seconds, trace=prefixed(output, "CSHARP_" + probe_name.upper().replace("-", "_")),
                    diagnostics=dev.export_log_errors(output), log=log.name,
                    callbacks=events.read_text() if events.is_file() else "")
        if lang == "kotlin":
            item["cleanup"] = kotlin_instance_cleanup(output)
    return result


def compare_scene_post_import_options(engine, project, env, dev, languages=("csharp", "kotlin")):
    name = "scene-post-import-options"
    scripts = {"csharp": "ScenePostImportOptionsReference.cs", "kotlin": "kotlin_scene_post_import_options.kt"}
    expected = ["CSHARP_SCENE_POST_IMPORT_OPTIONS baseline=true defaults=true duplicate=true wide=true "
                "edited=true released=true removed=true"]

    def prepare(workspace):
        asset = json.loads((ROOT / "parity/csharp-scene-subresources/scene.gltf").read_text())
        for label in ("valid", "duplicate", "wide", "overflow"):
            asset["nodes"][0]["name"] = "Post" + label.capitalize()
            (workspace / f"post-{label}.gltf").write_text(json.dumps(asset) + "\n")

    probe = (ROOT / "parity/scene-post-import-options/probe.gd").read_text()
    result = run_editor_asset_workflow(engine, project, env, dev, name, scripts, prepare,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe)
    record_editor_artifacts(result, name, ".godot/imported/*.gltf-*.scn")
    for language in languages:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        raw = (LOGS / trial["log"]).read_text()
        trial["math"] = prefixed(raw, "SCENE_POST_IMPORT_MATH ")
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected
            and trial["math"] == ["SCENE_POST_IMPORT_MATH defaults=true edited=true overflow_atomic=true unregistered=true"]
            and not trial["diagnostics"] and len(trial["artifacts"]) == 4)
        if language == "kotlin":
            trial["passed"] = trial["passed"] and trial["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(result[language]["passed"] for language in languages)
    return result


def compare_advanced_scene_options(binary, project, env, dev, languages=("csharp", "kotlin")):
    scripts = {"kotlin": "kotlin_advanced_scene_options.kt", "csharp": "AdvancedSceneOptionsReference.cs"}

    def prepare(workspace):
        shutil.copy2(ROOT / "parity/csharp-scene-subresources/scene.gltf", workspace / "scene.gltf")

    name = "advanced-scene-options"
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
                                       editor_flags=("--disable-crash-handler",), languages=languages)
    record_editor_artifacts(result, name, ".godot/imported/scene.gltf-*.scn")
    expected = ["CSHARP_ADVANCED_SCENE_OPTIONS open=true hidden=true shown=true refresh=true "
                "saved=true sibling_untouched=true duplicate=true wide=true recovered=true removed=true"]
    expected_math = [
        "ADVANCED_SCENE_MATH defaults=true edited=true overflow_atomic=true recovered=true unregistered=true"
    ]
    for language in languages:
        trial = result.get(language)
        if not trial or "log" not in trial:
            return result
        raw = (LOGS / trial["log"]).read_text()
        trial["math"] = prefixed(raw, "ADVANCED_SCENE_MATH ")
    result["passed"] = all(result.get(lang, {}).get("exit") == 0 and result[lang]["trace"] == expected
                           and result[lang]["math"] == expected_math
                           and not result[lang]["diagnostics"] and len(result[lang]["artifacts"]) == 1
                           for lang in languages)
    if "kotlin" in languages:
        result["passed"] = result["passed"] and result["kotlin"].get("cleanup") == EXPECTED_KOTLIN_CLEANUP
    return result


def record_editor_artifacts(result, name, pattern):
    for lang in ("csharp", "kotlin"):
        if "exit" not in result.get(lang, {}):
            continue
        files = sorted((WORK / f"{name}-{lang}").glob(pattern))
        result[lang]["artifacts"] = [{"name": file.name, "size": file.stat().st_size, "sha256": sha256(file)}
                                    for file in files]


def compare_loader_packing(binary, project, env, dev):
    scripts = {"kotlin": "kotlin_resource_loader.kt", "csharp": "LoaderPackingReference.cs"}
    result = run_editor_asset_workflow(binary, project, env, dev, "loader-packing", scripts, lambda workspace: None,
                                       editor_flags=("--disable-crash-handler",))
    expected = ["CSHARP_LOADER_PACKING before=true extensions=true dependencies=true "
                "unknown=true detached=true released=true native=true"]
    result["passed"] = all(result.get(lang, {}).get("exit") == 0
                           and result[lang]["trace"] == expected
                           and not result[lang]["diagnostics"]
                           for lang in scripts) and result["kotlin"].get("cleanup") == EXPECTED_KOTLIN_CLEANUP
    return result


def compare_xr_suggestions(binary, project, env, dev):
    scripts = {"kotlin": "kotlin_xr_suggestions.kt", "csharp": "XrSuggestionsReference.cs"}
    result = run_editor_asset_workflow(binary, project, env, dev, "xr-suggestions", scripts, lambda workspace: None,
                                       editor_flags=("--disable-crash-handler",))
    expected = ["CSHARP_XR_SUGGESTIONS before=true trackers=true poses=true tracker_input=true "
                "removed=true released=true native=true"]
    result["passed"] = all(result.get(lang, {}).get("exit") == 0
                           and result[lang]["trace"] == expected
                           and not result[lang]["diagnostics"]
                           for lang in scripts) and result["kotlin"].get("cleanup") == EXPECTED_KOTLIN_CLEANUP
    return result


def compare_editor_translation(binary, project, env, dev):
    """Compare actual POT generation, including two registrations and the disabled, empty, and drop cases."""
    def prepare(workspace):
        i18n = workspace / "i18n"
        i18n.mkdir()
        (i18n / "strings.ktr").write_text("")
        (i18n / "source.gd").write_text('extends Node\n\nfunc _ready():\n\tprint(tr("from-gdscript"))\n')

    scripts = {"csharp": "TranslationTemplateParser.cs", "kotlin": "kotlin_translation_parser.kt"}
    result = run_editor_asset_workflow(binary, project, env, dev, "translation", scripts, prepare)
    if "log" in result.get("kotlin", {}):
        kotlin_log = (LOGS / result["kotlin"]["log"]).read_text()
        result["kotlin"]["extension_metadata"] = prefixed(kotlin_log, "KOTLIN_TRANSLATION_EXTENSIONS_METADATA")
    record_editor_artifacts(result, "translation", "i18n/template_*.pot")
    if not all("artifacts" in result.get(lang, {}) for lang in scripts):
        return result
    for lang in scripts:
        i18n = WORK / f"translation-{lang}" / "i18n"
        result[lang]["template_bodies"] = {
            item["name"]: (i18n / item["name"]).read_text().partition("\n\n")[2]
            for item in result[lang]["artifacts"]}
    expected = ["ERROR: Cannot parse file 'res://i18n/strings.ktr': unrecognized file extension. Skipping.",
                "WARNING: No translatable strings found."]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="4", instance_free="4")
    result["passed"] = (
        result["kotlin"]["cleanup"] == cleanup
        and result["kotlin"]["extension_metadata"] == ["KOTLIN_TRANSLATION_EXTENSIONS_METADATA packed=true"]
        and result["csharp"]["template_bodies"] == result["kotlin"]["template_bodies"]
        and all(result[lang]["exit"] == 0 and result[lang]["diagnostics"] == expected
                and result[lang]["trace"] == TRANSLATION_EDITOR_TRACE
                and set(result[lang]["template_bodies"]) == {"template_empty.pot", "template_off.pot",
                                                             "template_on0.pot", "template_on1.pot"}
                for lang in scripts))
    return result


CONVERTER_EDITOR_TRACE = [
    f"CSHARP_CONVERTER round={round} offered=true converted=true input_unchanged=true callbacks=true"
    " refused=true cleaned=true persisted=true disabled=true"
    for round in range(2)
] + ["CSHARP_CONVERTER_RESULT failures=0"]


def compare_editor_converter(binary, project, env, dev):
    """Exercise the Inspector's own conversion menu and reload both saved spheres."""
    def prepare(workspace):
        folder = workspace / "convert"
        folder.mkdir()
        (folder / "convert_scene.tscn").write_text(dev.CONVERT_SAMPLE)

    scripts = {"csharp": "ShapeConverter.cs", "kotlin": "kotlin_resource_converter.kt"}
    result = run_editor_asset_workflow(binary, project, env, dev, "converter", scripts, prepare)
    record_editor_artifacts(result, "converter", "convert/converted_*.tres")
    if not all("artifacts" in result.get(lang, {}) for lang in scripts):
        return result
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(
        result[lang]["exit"] == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == CONVERTER_EDITOR_TRACE
        and [item["name"] for item in result[lang]["artifacts"]] == ["converted_0.tres", "converted_1.tres"]
        for lang in scripts)
    return result


def compare_editor_scene_subresources(binary, project, env, dev):
    scripts = {"csharp": "SceneSubresourceOptionsReference.cs", "kotlin": "kotlin_scene_subresource_options.kt"}

    def prepare(workspace):
        source = ROOT / "parity/csharp-scene-subresources/scene.gltf"
        shutil.copy2(source, workspace / "scene.gltf")

    result = run_editor_asset_workflow(binary, project, env, dev, "scene-subresources", scripts, prepare)
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    record_editor_artifacts(result, "scene-subresources", ".godot/imported/scene.gltf-*.scn")
    expected = [
        f"CSHARP_SCENE_SUBRESOURCES_ROUND round={round_} unconfigured=true defaults=true edited=true refused=true "
        "reset=true disabled=true released=true"
        for round_ in range(2)
    ] + ["CSHARP_SCENE_SUBRESOURCES_RESULT failures=0"]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(
        result[lang]["exit"] == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == expected
        and len(result[lang]["artifacts"]) == 1 and result[lang]["artifacts"][0]["size"] > 0
        for lang in scripts)
    return result


def compare_editor_export_files(binary, project, env, dev, languages=("csharp", "kotlin")):
    name = "editor-export-files"
    scripts = {"csharp": "EditorExportFilesReference.cs", "kotlin": "kotlin_editor_export_files.kt"}

    def prepare(workspace):
        fixture = workspace / "fixture"
        fixture.mkdir()
        (fixture / "export_anchor.tscn").write_text(
            '[gd_scene format=3]\n\n[node name="Anchor" type="Node"]\n')
        (fixture / "payload.probe").write_bytes(bytes((0, 127, 128, 255)))
        (fixture / "empty.probe").write_bytes(b"")
        (workspace / "export_presets.cfg").write_text(
            '[preset.0]\nname="Stream148"\nplatform="Export Stream 148"\nrunnable=false\n'
            'export_filter="all_resources"\ninclude_filter="fixture/*.probe"\n'
            'exclude_filter="scripts/*,addons/*"\n\n[preset.0.options]\nstream/enabled=true\n')

    probe = (ROOT / "parity/editor-export-files/probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
        languages=languages, editor_flags=("--disable-crash-handler",), probe_source=probe)
    common_trace = [
        "CSHARP_EDITOR_EXPORT_FILES_STREAM success=true cancel=true unknown=true budget=true parameter=true "
        "shared=true optional=true cleanup=true",
        "CSHARP_EDITOR_EXPORT_FILES_RESULT failures=0",
    ]
    for lang in languages:
        item = result.get(lang)
        if not item or "exit" not in item:
            return result
        trace = common_trace
        if lang == "kotlin":
            trace = ["CSHARP_EDITOR_EXPORT_FILES_RAW unit_cannot_cancel=true", *trace]
            log = (LOGS / item["log"]).read_text()
            ledger = prefixed(log, "[godot-kotlin] script counters: ")
            counts = dict(re.findall(r"\b(\w+)=(\d+)\b", ledger[0])) if len(ledger) == 1 else {}
            item["callable_cleanup"] = {k: counts.get(k) for k in (
                "conn_created", "conn_engine_freed", "conn_handouts", "conn_handout_drops",
                "conn_handout_live", "conn_live")}
        item["passed"] = item["exit"] == 0 and item["trace"] == trace and not item["diagnostics"]
        if lang == "kotlin":
            item["passed"] = item["passed"] and item["cleanup"] == EXPECTED_KOTLIN_CLEANUP and (
                item["callable_cleanup"] == dict(conn_created="12", conn_engine_freed="12",
                    conn_handouts="12", conn_handout_drops="12", conn_handout_live="0", conn_live="0"))
    result["passed"] = all(result[lang]["passed"] for lang in languages)
    return result


def compare_editor_export_archives(binary, project, env, dev, languages=("csharp", "kotlin")):
    from zipfile import ZipFile

    name = "editor-export-archives"
    scripts = {"csharp": "EditorExportArchivesReference.cs", "kotlin": "kotlin_editor_export_archives.kt"}

    def prepare(workspace):
        fixture = workspace / "fixture"
        fixture.mkdir()
        (fixture / "export_anchor.tscn").write_text('[gd_scene format=3]\n\n[node name="Anchor" type="Node"]\n')
        (fixture / "changed.probe").write_text("r149-old")
        (fixture / "stable.probe").write_text("r149-stable")
        (workspace / "export_presets.cfg").write_text(
            '[preset.0]\nname="Archive149"\nplatform="Archive Result 149"\nrunnable=false\n'
            'export_filter="all_resources"\ninclude_filter="fixture/*.probe"\n'
            'exclude_filter="scripts/*,addons/*"\npatch_delta_encoding=false\n\n'
            '[preset.0.options]\narchive/enabled=true\n')

    fixture = ROOT / "parity/editor-export-archives"
    probe = (fixture / "probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
        languages=languages, editor_flags=("--disable-crash-handler",), probe_source=probe)
    shared = [
        "CSHARP_EDITOR_EXPORT_ARCHIVES_WIDE start=2147483663 header=2147483663 unaligned=true",
        "CSHARP_EDITOR_EXPORT_ARCHIVES_SAVED pack=true zip=true embedded=true changed=true pack_patch=true "
        "zip_patch=true failed=true malformed=true empty=true retained=true cleanup=true",
        "CSHARP_EDITOR_EXPORT_ARCHIVES_RESULT failures=0",
    ]
    for lang in languages:
        engine = binary if lang == "csharp" else dev.ENGINE
        item = result.get(lang)
        if not item or "exit" not in item:
            return result
        workspace = WORK / f"{name}-{lang}"
        archives = workspace / "archives"
        expected_error = f'ERROR: Save PCK: Can\'t open file for writing at path "{archives}/missing/fail.pck".'
        trace = ([shared[0], "CSHARP_EDITOR_EXPORT_ARCHIVES_RAW tags_became_list=true", *shared[1:]]
                 if lang == "kotlin" else shared)
        item["expected_write_error"] = expected_error
        item["passed"] = item["exit"] == 0 and item["trace"] == trace and item["diagnostics"] == [expected_error]
        if lang == "kotlin":
            item["passed"] = item["passed"] and item["cleanup"] == EXPECTED_KOTLIN_CLEANUP
        if not item["passed"]:
            return result

        item["artifacts"] = {}
        for filename in ("base.pck", "patch.pck", "full.zip", "patch.zip", "empty.zip", "malformed.pck", "embedded.bin"):
            path = archives / filename
            details = {"bytes": path.stat().st_size}
            if filename != "embedded.bin":
                copy = LOGS / f"{name}-{lang}-{filename}"
                shutil.copy2(path, copy)
                details.update(file=copy.name, sha256=sha256(copy))
            else:
                prefix_bytes = (1 << 31) + 15
                copy = LOGS / f"{name}-{lang}-embedded-tail.bin"
                with path.open("rb") as stream, copy.open("wb") as tail:
                    stream.seek(prefix_bytes)
                    shutil.copyfileobj(stream, tail)
                details.update(prefix_bytes=prefix_bytes, file=copy.name, packed_slice_sha256=sha256(copy))
            item["artifacts"][filename] = details
        for filename, expected in (("full.zip", b"r149-old"), ("patch.zip", b"r149-new"), ("empty.zip", b"r149-new")):
            with ZipFile(archives / filename) as archive:
                names = archive.namelist()
                item["artifacts"][filename]["entries"] = sorted(names)
                if (archive.read("fixture/changed.probe") != expected or
                    ("fixture/stable.probe" in names) != (filename != "patch.zip")):
                    item["passed"] = False

        item["reads"] = {}
        shutil.copy2(fixture / "read_packs.gd", workspace / "read_packs.gd")
        for mode, artifact in (("patch", "base.pck"), ("embedded", "embedded.bin")):
            log = LOGS / f"{name}-{lang}-read-{mode}.log"
            code, output, seconds = run(
                [str(engine), "--headless", "--path", str(workspace), "--script", "res://read_packs.gd"], log,
                env=dict(env, GODOT_KOTLIN_ARCHIVE_READ=mode), timeout=30)
            trace = prefixed(output, "CSHARP_EDITOR_EXPORT_ARCHIVES_READ ")
            diagnostics = dev.export_log_errors(output)
            converted = code == 0 and not diagnostics and trace == [
                f"CSHARP_EDITOR_EXPORT_ARCHIVES_READ archive={artifact} mounted=true old=true stable=true patch=true"]
            item["reads"][mode] = {"exit": code, "trace": trace, "diagnostics": diagnostics,
                                   "log": log.name, "seconds": seconds, "passed": converted}
            item["passed"] = item["passed"] and converted
    result["passed"] = all(result[lang]["passed"] for lang in languages)
    return result


def compare_editor_export_plugin_options(binary, project, env, dev):
    scripts = {"csharp": "ExportPluginOptionsReference.cs", "kotlin": "kotlin_export_plugin_options.kt"}

    def prepare(workspace):
        source = ROOT / "parity/csharp-export-plugin-options"
        for name in ("platform.gd", "payload.gd", "payload.tscn", "export_presets.cfg"):
            shutil.copy2(source / name, workspace / name)
        settings = workspace / "project.godot"
        settings.write_text(settings.read_text().replace('[application]', '[application]\nrun/main_scene="res://payload.tscn"', 1))

    result = run_editor_asset_workflow(binary, project, env, dev, "export-plugin-options", scripts, prepare,
                                       editor_flags=("--disable-crash-handler",))
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    workflow = ("CSHARP_EXPORT_PLUGIN_OPTIONS_WORKFLOW defaults=true visible=true warnings=true refused=true "
                "debug=true release=true isolated=true typed=true locked=true persisted=true restored=true unregistered=true released=true")
    success = "CSHARP_EXPORT_PLUGIN_OPTIONS_RESULT failures=0"
    rejection = "CSHARP_EXPORT_PLUGIN_OPTIONS_REJECTION atomic=true"
    for lang in scripts:
        item = result[lang]
        output = (LOGS / item["log"]).read_text()
        packs = re.findall(r"^PLUGIN_OPTIONS_PACK stage=(wrong|debug|wrong-profile|release|locked|clean) child_exit=0 removed=true sha256=([0-9a-f]{64})$",
                           output, re.MULTILINE)
        item["packs"] = [{"stage": stage, "sha256": digest} for stage, digest in packs]
        item["math"] = prefixed(output, "EXPORT_OPTIONS_MATH ")
        override_rejection = "CSHARP_EXPORT_PLUGIN_OPTIONS_OVERRIDE_REJECTION atomic=true"
        expected = [override_rejection, rejection, workflow, success] if lang == "kotlin" else [workflow, success]
        item["passed"] = (item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
                          and item["math"] == ["EXPORT_OPTIONS_MATH shapes=16 authored=true effective=true independent=true"]
                          and [stage for stage, _digest in packs] == ["wrong", "debug", "wrong-profile", "release", "locked", "clean"])
    result["passed"] = result["kotlin"]["cleanup"] == EXPECTED_KOTLIN_CLEANUP and all(result[lang]["passed"] for lang in scripts)
    return result


def compare_inspector_property_batch(binary, project, env, dev, languages=("csharp", "kotlin")):
    name = "inspector-property-batch"
    fixture = ROOT / "parity/inspector-property-batch"
    scripts = {"csharp": "InspectorPropertyBatchReference.cs", "kotlin": "kotlin_inspector_property_batch.kt"}

    def prepare(workspace):
        for suffix in ("gd", "tscn"):
            shutil.copy2(fixture / f"target.{suffix}", workspace / f"batch_target.{suffix}")

    probe = (fixture / "probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
        languages=languages, editor_flags=("--disable-crash-handler",), probe_source=probe)
    expected = [
        "CSHARP_INSPECTOR_PROPERTY_BATCH_PENDING scene_preserved=true global_preserved=true "
        "global_redo_preserved=true unassigned_unobservable=true",
        "CSHARP_INSPECTOR_PROPERTY_BATCH_HISTORY grouped=1 raw=2 raw_partial_undo=true",
        "CSHARP_INSPECTOR_PROPERTY_BATCH_SCENE bound=true refused=true readonly=true applied=true undone=true "
        "redone=true persisted=true legacy=true detached=true cleanup=true",
        "CSHARP_INSPECTOR_PROPERTY_BATCH_RESULT failures=0",
    ]
    for lang in languages:
        item = result.get(lang)
        if not item or "exit" not in item:
            return result
        scene = WORK / f"{name}-{lang}" / "batch_target.tscn"
        copied = LOGS / f"{name}-{lang}-saved.tscn"
        shutil.copy2(scene, copied)
        item["saved_artifact"] = {"file": copied.name, "sha256": sha256(copied)}
        history = next((re.fullmatch(r"CSHARP_INSPECTOR_PROPERTY_BATCH_HISTORY grouped=(\d+) raw=(\d+) "
                                    r"raw_partial_undo=(true|false)", line)
                        for line in item["trace"] if line.startswith("CSHARP_INSPECTOR_PROPERTY_BATCH_HISTORY ")), None)
        if history:
            item["history"] = {"grouped_actions": int(history[1]), "raw_actions": int(history[2]),
                               "raw_first_undo_partial": history[3] == "true"}
        pending = next((line for line in item["trace"] if line.startswith("CSHARP_INSPECTOR_PROPERTY_BATCH_PENDING ")), "")
        item["pending"] = {key: value == "true" for key, value in re.findall(r"(\w+)=(true|false)", pending)}
        item["passed"] = item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
        if lang == "kotlin":
            item["passed"] = item["passed"] and item["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(result[lang]["passed"] for lang in languages)
    return result


def compare_inspector_undo_redo_hook(binary, project, env, dev, languages=("csharp", "kotlin")):
    name = "inspector-undo-redo-hook"
    fixture = ROOT / "parity/inspector-undo-redo-hook"
    scripts = {"csharp": "InspectorUndoRedoHookReference.cs", "kotlin": "kotlin_inspector_undo_redo_hook.kt"}

    def prepare(workspace):
        shutil.copy2(fixture / "target.tscn", workspace / "undo_hook_target.tscn")
        script = next(script for script in scripts.values() if (workspace / "scripts" / script).is_file())
        addon = workspace / "addons/inspector_undo_hook_subject"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Inspector undo hook subject"\nscript="../../scripts/{script}"\n')

    probe = (fixture / "probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
        languages=languages, editor_flags=("--disable-crash-handler",), probe_source=probe)
    expected = [
        "CSHARP_INSPECTOR_UNDO_REDO_HOOK_SCENE staged=true single=true guarded=true undo=true redo=true "
        "refused=true refused_undo=true refused_redo=true removed=true inactive=true persisted=true",
        "CSHARP_INSPECTOR_UNDO_REDO_HOOK_RESULT failures=0",
    ]
    for lang in languages:
        item = result.get(lang)
        if not item or "exit" not in item:
            return result
        scene = WORK / f"{name}-{lang}" / "undo_hook_target.tscn"
        copied = LOGS / f"{name}-{lang}-saved.tscn"
        shutil.copy2(scene, copied)
        item["saved_artifact"] = {"file": copied.name, "sha256": sha256(copied)}
        outcome = next((line for line in item["trace"] if line.startswith("CSHARP_INSPECTOR_UNDO_REDO_HOOK_SCENE ")), "")
        item["checks"] = {key: value == "true" for key, value in re.findall(r"(\w+)=(true|false)", outcome)}
        item["passed"] = item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
        if lang == "kotlin":
            ledger = prefixed((LOGS / item["log"]).read_text(), "[godot-kotlin] script counters: ")
            counters = dict(re.findall(r"\b(\w+)=(\d+)\b", ledger[0])) if len(ledger) == 1 else {}
            target = dict(conn_created="1", conn_engine_freed="1", conn_handouts="1",
                          conn_handout_drops="1", conn_handout_live="0", conn_live="0")
            item["callable_cleanup"] = {k: counters.get(k) for k in target}
            item["passed"] = item["passed"] and item["cleanup"] == EXPECTED_KOTLIN_CLEANUP and (
                item["callable_cleanup"] == target)
    result["passed"] = all(result[lang]["passed"] for lang in languages)
    return result


def compare_editor_inspector_authoring(binary, project, env, dev):
    scripts = {"csharp": "AuthoredInspectorReference.cs", "kotlin": "kotlin_authored_inspector.kt"}

    def prepare(workspace):
        target = ROOT / "parity/csharp-inspector-authoring/target.gd"
        shutil.copy2(target, workspace / "authored_inspector_target.gd")

    result = run_editor_asset_workflow(
        binary, project, env, dev, "inspector-authoring", scripts, prepare,
        extra_kotlin_scripts=("kotlin_authored_inspector_row.kt",),
    )
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    expected = [
        f"CSHARP_INSPECTOR_AUTHORING_ROUND round={round_} layout=true initial=true changed=true readonly=true "
        "undone=true redone=true refreshed=true fallback=true released=true"
        for round_ in range(2)
    ] + ["CSHARP_INSPECTOR_AUTHORING_RESULT failures=0"]
    cleanup = result["kotlin"]["cleanup"]
    created = cleanup["instance_create"]
    balanced = (created is not None and created.isdigit() and int(created) >= 6
                and cleanup == dict(EXPECTED_KOTLIN_CLEANUP, instance_create=created, instance_free=created))
    result["passed"] = balanced and all(
        result[lang]["exit"] == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == expected
        for lang in scripts)
    return result


def compare_grouped_resource(binary, project, env, dev, name, csharp_script, expected):
    stem = name.replace("-", "_")
    prefix = stem.upper() + "_"
    driver = ROOT / f"parity/{name}/probe.gd"
    source = project / f"{stem}_probe.gd"
    source.write_text(driver.read_text().replace(f"kotlin_{stem}.kt", csharp_script))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, source), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-{name}-{lang}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--path", str(workspace), "--script", str(probe), "--", "--shared"],
            log, env=env, timeout=60)
        trace = prefixed(output, prefix)
        diagnostics = dev.export_log_errors(output)
        result[lang] = {"exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics,
                        "log": log.name, "passed": code == 0 and trace == expected and not diagnostics}
    result["passed"] = all(trial["passed"] for trial in result.values())
    return result


def compare_grouped_palettes(binary, project, env, dev):
    expected = [
        "GROUPED_PALETTES_SHARED defaults=true methods=true detached=true sampled=true refusal=true text=true binary=true cleanup=true",
        "GROUPED_PALETTES_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-palettes", "GroupedPalettesReference.cs", expected)


def compare_grouped_geometry(binary, project, env, dev):
    expected = [
        "GROUPED_GEOMETRY_SHARED defaults=true methods=true detached=true baked=true text=true binary=true released=true",
        "GROUPED_GEOMETRY_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-geometry", "GroupedGeometryReference.cs", expected)


def compare_grouped_animation_samples(binary, project, env, dev):
    expected = [
        "GROUPED_ANIMATION_SAMPLES_SHARED defaults=true methods=true detached=true sampled=true refused=true "
        "text=true precise_binary=true released=true",
        "GROUPED_ANIMATION_SAMPLES_RESULT failures=0",
    ]
    return compare_grouped_resource(
        binary, project, env, dev, "grouped-animation-samples", "GroupedAnimationSamplesReference.cs", expected,
    )


def compare_grouped_integer_rows(binary, project, env, dev):
    expected = [
        "GROUPED_INTEGER_ROWS_SHARED defaults=true methods=true detached=true routed=true meshed=true "
        "refused=true text=true binary=true released=true",
        "GROUPED_INTEGER_ROWS_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-integer-rows", "GroupedIntegerRowsReference.cs", expected)


def compare_grouped_translation_rows(binary, project, env, dev):
    expected = [
        "GROUPED_TRANSLATION_ROWS_SHARED defaults=true metadata=true exact=true detached=true localized=true contextual=true "
        "refused_selection=true removed=true binary=true text=true released=true",
        "GROUPED_TRANSLATION_ROWS_RESULT failures=0",
    ]
    return compare_grouped_resource(
        binary, project, env, dev, "grouped-translation-rows", "GroupedTranslationRowsReference.cs", expected,
    )


def compare_grouped_binary_chunks(binary, project, env, dev):
    expected = [
        "GROUPED_BINARY_CHUNKS_SHARED defaults=true methods=true detached=true applied=true refused=true "
        "cleared=true text=true binary=true cleanup=true",
        "GROUPED_BINARY_CHUNKS_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-binary-chunks", "GroupedBinaryChunksReference.cs", expected)


def compare_grouped_palettes(binary, project, env, dev):
    expected = [
        "GROUPED_PALETTES_SHARED defaults=true methods=true detached=true sampled=true refusal=true text=true binary=true cleanup=true",
        "GROUPED_PALETTES_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-palettes", "GroupedPalettesReference.cs", expected)


def compare_grouped_geometry(binary, project, env, dev):
    expected = [
        "GROUPED_GEOMETRY_SHARED defaults=true methods=true detached=true baked=true text=true binary=true released=true",
        "GROUPED_GEOMETRY_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-geometry", "GroupedGeometryReference.cs", expected)


def compare_grouped_animation_samples(binary, project, env, dev):
    expected = [
        "GROUPED_ANIMATION_SAMPLES_SHARED defaults=true methods=true detached=true sampled=true refused=true "
        "text=true precise_binary=true released=true",
        "GROUPED_ANIMATION_SAMPLES_RESULT failures=0",
    ]
    return compare_grouped_resource(
        binary, project, env, dev, "grouped-animation-samples", "GroupedAnimationSamplesReference.cs", expected,
    )


def compare_grouped_integer_rows(binary, project, env, dev):
    expected = [
        "GROUPED_INTEGER_ROWS_SHARED defaults=true methods=true detached=true routed=true meshed=true "
        "refused=true text=true binary=true released=true",
        "GROUPED_INTEGER_ROWS_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-integer-rows", "GroupedIntegerRowsReference.cs", expected)


def compare_grouped_translation_rows(binary, project, env, dev):
    expected = [
        "GROUPED_TRANSLATION_ROWS_SHARED defaults=true metadata=true exact=true detached=true localized=true contextual=true "
        "refused_selection=true removed=true binary=true text=true released=true",
        "GROUPED_TRANSLATION_ROWS_RESULT failures=0",
    ]
    return compare_grouped_resource(
        binary, project, env, dev, "grouped-translation-rows", "GroupedTranslationRowsReference.cs", expected,
    )


def compare_grouped_binary_chunks(binary, project, env, dev):
    expected = [
        "GROUPED_BINARY_CHUNKS_SHARED defaults=true methods=true detached=true applied=true refused=true "
        "cleared=true text=true binary=true cleanup=true",
        "GROUPED_BINARY_CHUNKS_RESULT failures=0",
    ]
    return compare_grouped_resource(binary, project, env, dev, "grouped-binary-chunks", "GroupedBinaryChunksReference.cs", expected)


def compare_named_flat_packed_math(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "named-flat-packed-math", "NamedFlatPackedMathReference.cs", "3",
        "defaults=true methods=true detached=true applied=true refused=true text=true binary=true cleared=true cleanup=true",
    )


def compare_named_flat_packed_integrals(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "named-flat-packed-integrals", "NamedFlatPackedIntegralsReference.cs", "4",
        "defaults=true methods=true detached=true replaced=true applied=true missing=true "
        "text=true binary=true cleared=true cleanup=true",
    )


def compare_named_flat_packed_floats(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "named-flat-packed-floats", "NamedFlatPackedFloatsReference.cs", "4",
        "defaults=true methods=true detached=true replaced=true applied=true refused=true "
        "text=true precise_binary=true cleared=true cleanup=true",
    )


def compare_named_flat_packed_strings(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "named-flat-packed-strings", "NamedFlatPackedStringsReference.cs", "4",
        "defaults=true methods=true detached=true replaced=true contextual=true registered=true "
        "unregistered=true text=true binary=true cleared=true cleanup=true",
    )


def compare_path_keyed_packed_polygons(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "path-keyed-packed-polygons", "PathKeyedPackedPolygonsReference.cs", "4",
        "defaults=true methods=true detached=true replaced=true applied=true refused=true "
        "path_types=true text=true binary=true cleared=true cleanup=true",
    )


def compare_path_keyed_navigation_tiles(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "path-keyed-navigation-tiles", "PathKeyedNavigationTilesReference.cs", "4",
        "defaults=true methods=true detached=true applied=true queried=true replaced=true refused=true "
        "text=true binary=true cleared=true cleanup=true",
    )


def compare_path_keyed_material_overrides(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "path-keyed-material-overrides", "PathKeyedMaterialOverridesReference.cs", "4",
        "defaults=true methods=true detached=true retained=true applied=true refused=true released=true "
        "text=true binary=true cleared=true cleanup=true",
    )


def compare_path_keyed_sprite_textures(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "path-keyed-sprite-textures", "PathKeyedSpriteTexturesReference.cs", "4",
        "defaults=true methods=true detached=true retained=true applied=true refused=true released=true "
        "text=true binary=true cleared=true cleanup=true",
    )


def compare_ogg_packet_pages(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "ogg-packet-pages", "OggPacketPagesReference.cs", "4",
        "defaults=true imported=true source_freed=true methods=true detached=true ordered=true played=true seeked=true "
        "text=true binary=true cleared=true cleanup=true",
        inspector_probe=ROOT / "parity/ogg-packet-pages-inspector/probe.gd",
        runtime_files=(ROOT / "parity/ogg-packet-pages/two-tone.ogg",),
    )


def isolated_kotlin_project(compare):
    """Keep the pinned editor cache, but never import a previous probe's .godot state."""
    @wraps(compare)
    def run_isolated(*args, **kwargs):
        with tempfile.TemporaryDirectory(prefix=compare.__name__ + "-", dir=WORK) as directory:
            return compare(*args, **kwargs, kotlin_project_dir=Path(directory))
    return run_isolated


@isolated_kotlin_project
def compare_astar_grid_snapshots(binary, project, env, dev, *, kotlin_project_dir):
    name = "astar-grid-snapshots"
    scripts = {"kotlin": "kotlin_astar_grid_snapshots.kt", "csharp": "AStarGridSnapshotsReference.cs"}
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    expected = [
        "ASTAR_GRID_SNAPSHOTS_SHARED cells=true clipped=true budget=true captured=true legacy=true rejected=true detached=true "
        "source_freed=true applied=true routed=true refused_geometry=true cleanup=true",
        "ASTAR_GRID_SNAPSHOTS_RESULT failures=0",
    ]
    workspace = kotlin_project_dir
    (workspace / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="AStarGrid2D snapshots"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(workspace, scripts["kotlin"], dev)
    warmup = LOGS / f"csharp-reference-{name}-kotlin-warmup.log"
    code, output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(workspace),
         "--log-file", str(workspace / "warmup-engine.log"), "--import", "--quit-after", "120"],
        warmup, env=env, timeout=45)
    diagnostics = dev.engine_diagnostic_lines(output)
    manifest = workspace / ".godot/extension_list.cfg"
    discovered = manifest.is_file() and "res://addons/godot-kotlin/godot_kotlin.gdextension" in manifest.read_text()
    preflight = {"exit": code, "diagnostics": diagnostics, "extension_discovered": discovered, "log": warmup.name}
    result = {"passed": False, "kotlin_preflight": preflight}
    if code or diagnostics or not discovered:
        return result
    for language, engine, root in (("csharp", binary, project), ("kotlin", dev.ENGINE, workspace)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace(scripts["kotlin"], scripts[language]))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(root),
             "--log-file", str(root / f"{name}-engine.log"), "--script", str(driver)],
            log, env=env, timeout=45)
        trace = prefixed(output, "ASTAR_GRID_SNAPSHOTS_")
        diagnostics = dev.engine_diagnostic_lines(output)
        trial = result[language] = {"exit": code, "seconds": seconds, "trace": trace,
                                    "diagnostics": diagnostics, "log": log.name}
        trial["passed"] = code == 0 and trace == expected and not diagnostics
        if language == "kotlin":
            trial["cleanup"] = kotlin_instance_cleanup(output)
            trial["passed"] &= trial["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="1", instance_free="1")
    result["passed"] = result["csharp"]["passed"] and result["kotlin"]["passed"]
    return result


@isolated_kotlin_project
def compare_graph_connection_snapshots(binary, project, env, dev, *, kotlin_project_dir):
    name = "graph-connection-snapshots"
    scripts = {"kotlin": "kotlin_graph_connection_snapshots.kt", "csharp": "GraphConnectionSnapshotsReference.cs"}
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    expected = [
        "GRAPH_CONNECTION_SNAPSHOTS_SHARED metadata=true all=true incident=true point=true rect=true invalid=true "
        "threaded=true compatible=true detached=true applied=true undo_redo=true text=true binary=true cleared=true cleanup=true",
        "GRAPH_CONNECTION_SNAPSHOTS_RESULT failures=0",
    ]
    workspace = kotlin_project_dir
    (workspace / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="GraphEdit snapshots"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(workspace, scripts["kotlin"], dev)
    warmup = LOGS / f"csharp-reference-{name}-kotlin-warmup.log"
    code, output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(workspace),
         "--log-file", str(workspace / "warmup-engine.log"), "--import", "--quit-after", "120"],
        warmup, env=env, timeout=45)
    diagnostics = dev.engine_diagnostic_lines(output)
    manifest = workspace / ".godot/extension_list.cfg"
    discovered = manifest.is_file() and "res://addons/godot-kotlin/godot_kotlin.gdextension" in manifest.read_text()
    preflight = {"exit": code, "diagnostics": diagnostics, "extension_discovered": discovered, "log": warmup.name}
    result = {"passed": False, "kotlin_preflight": preflight}
    if code or diagnostics or not discovered:
        return result
    for language, engine, root in (("csharp", binary, project), ("kotlin", dev.ENGINE, workspace)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace(scripts["kotlin"], scripts[language]))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(root),
             "--log-file", str(root / f"{name}-engine.log"), "--script", str(driver)],
            log, env=env, timeout=45)
        trace = prefixed(output, "GRAPH_CONNECTION_SNAPSHOTS_")
        diagnostics = dev.engine_diagnostic_lines(output)
        trial = result[language] = {"exit": code, "seconds": seconds, "trace": trace,
                                    "diagnostics": diagnostics, "log": log.name}
        trial["passed"] = code == 0 and trace == expected and not diagnostics
        if language == "kotlin":
            trial["cleanup"] = kotlin_instance_cleanup(output)
            trial["passed"] &= trial["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="1", instance_free="1")
    result["passed"] = result["csharp"]["passed"] and result["kotlin"]["passed"]
    return result


@isolated_kotlin_project
def compare_input_action_bindings(binary, project, env, dev, *, kotlin_project_dir):
    name = "input-action-bindings"
    scripts = {"kotlin": "kotlin_input_action_bindings.kt", "csharp": "InputActionBindingsReference.cs"}
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    expected = [
        "INPUT_ACTION_BINDINGS_SHARED names=true captured=true invalid=true active=true worker=true installed=true "
        "dispatched=true released=true cleared=true isolated=true cleanup=true",
        "INPUT_ACTION_BINDINGS_RESULT failures=0",
    ]
    workspace = kotlin_project_dir
    (workspace / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="InputMap snapshots"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(workspace, scripts["kotlin"], dev)
    warmup = LOGS / f"csharp-reference-{name}-kotlin-warmup.log"
    code, output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(workspace),
         "--log-file", str(workspace / "warmup-engine.log"), "--import", "--quit-after", "120"],
        warmup, env=env, timeout=45)
    diagnostics = dev.engine_diagnostic_lines(output)
    manifest = workspace / ".godot/extension_list.cfg"
    discovered = manifest.is_file() and "res://addons/godot-kotlin/godot_kotlin.gdextension" in manifest.read_text()
    preflight = {"exit": code, "diagnostics": diagnostics, "extension_discovered": discovered, "log": warmup.name}
    result = {"passed": False, "kotlin_preflight": preflight}
    if code or diagnostics or not discovered:
        return result
    for language, engine, root in (("csharp", binary, project), ("kotlin", dev.ENGINE, workspace)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace(scripts["kotlin"], scripts[language]))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(root),
             "--log-file", str(root / f"{name}-engine.log"), "--script", str(driver)],
            log, env=env, timeout=45)
        trace = prefixed(output, "INPUT_ACTION_BINDINGS_")
        diagnostics = dev.engine_diagnostic_lines(output)
        trial = result[language] = {"exit": code, "seconds": seconds, "trace": trace,
                                    "diagnostics": diagnostics, "log": log.name}
        trial["passed"] = code == 0 and trace == expected and not diagnostics
        if language == "kotlin":
            trial["cleanup"] = kotlin_instance_cleanup(output)
            trial["passed"] &= trial["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="1", instance_free="1")
    result["passed"] = result["csharp"]["passed"] and result["kotlin"]["passed"]
    return result


@isolated_kotlin_project
def compare_tile_map_region_snapshots(binary, project, env, dev, *, kotlin_project_dir):
    name = "tile-map-region-snapshots"
    scripts = {"kotlin": "kotlin_tile_map_region_snapshots.kt", "csharp": "TileMapRegionSnapshotsReference.cs"}
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    expected = [
        "TILE_MAP_REGION_SNAPSHOTS_SHARED atlas=true scene=true budget=true captured=true refused_read=true "
        "detached=true legacy=true invalid=true threaded=true wrong_class=true applied=true text=true binary=true "
        "cleared=true cleanup=true",
        "TILE_MAP_REGION_SNAPSHOTS_RESULT failures=0",
    ]
    workspace = kotlin_project_dir
    (workspace / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="TileMapLayer snapshots"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(workspace, scripts["kotlin"], dev)
    warmup = LOGS / f"csharp-reference-{name}-kotlin-warmup.log"
    code, output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(workspace),
         "--log-file", str(workspace / "warmup-engine.log"), "--import", "--quit-after", "120"],
        warmup, env=env, timeout=45)
    diagnostics = dev.engine_diagnostic_lines(output)
    manifest = workspace / ".godot/extension_list.cfg"
    discovered = manifest.is_file() and "res://addons/godot-kotlin/godot_kotlin.gdextension" in manifest.read_text()
    preflight = {"exit": code, "diagnostics": diagnostics, "extension_discovered": discovered, "log": warmup.name}
    result = {"passed": False, "kotlin_preflight": preflight}
    if code or diagnostics or not discovered:
        return result
    for language, engine, root in (("csharp", binary, project), ("kotlin", dev.ENGINE, workspace)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace(scripts["kotlin"], scripts[language]))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(root),
             "--log-file", str(root / f"{name}-engine.log"), "--script", str(driver)],
            log, env=env, timeout=45)
        trace = prefixed(output, "TILE_MAP_REGION_SNAPSHOTS_")
        diagnostics = dev.engine_diagnostic_lines(output)
        trial = result[language] = {"exit": code, "seconds": seconds, "trace": trace,
                                    "diagnostics": diagnostics, "log": log.name}
        trial["passed"] = code == 0 and trace == expected and not diagnostics
        if language == "kotlin":
            trial["cleanup"] = kotlin_instance_cleanup(output)
            trial["passed"] &= trial["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="1", instance_free="1")
    result["passed"] = result["csharp"]["passed"] and result["kotlin"]["passed"]
    return result


@isolated_kotlin_project
def compare_shape_cast_snapshots(binary, project, env, dev, *, kotlin_project_dir):
    name = "shape-cast-snapshots"
    scripts = {"kotlin": "kotlin_shape_cast_snapshots.kt", "csharp": "ShapeCastSnapshotsReference.cs"}
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    expected = [
        "SHAPE_CAST_SNAPSHOTS_SHARED hit=true travel=true cap=true atomic=true overlap=true expired=true clear=true cleanup=true",
        "SHAPE_CAST_SNAPSHOTS_RESULT failures=0",
    ]
    workspace = kotlin_project_dir
    (workspace / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="ShapeCast snapshots"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(workspace, scripts["kotlin"], dev)
    warmup = LOGS / f"csharp-reference-{name}-kotlin-warmup.log"
    code, output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(workspace),
         "--log-file", str(workspace / "warmup-engine.log"), "--import", "--quit-after", "120"],
        warmup, env=env, timeout=45)
    diagnostics = dev.engine_diagnostic_lines(output)
    manifest = workspace / ".godot/extension_list.cfg"
    discovered = manifest.is_file() and "res://addons/godot-kotlin/godot_kotlin.gdextension" in manifest.read_text()
    preflight = {"exit": code, "diagnostics": diagnostics, "extension_discovered": discovered, "log": warmup.name}
    result = {"passed": False, "kotlin_preflight": preflight}
    if code or diagnostics or not discovered:
        return result
    for language, engine, root in (("csharp", binary, project), ("kotlin", dev.ENGINE, workspace)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace(scripts["kotlin"], scripts[language]))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(root),
             "--log-file", str(root / f"{name}-engine.log"), "--script", str(driver)],
            log, env=env, timeout=45)
        trace = prefixed(output, "SHAPE_CAST_SNAPSHOTS_")
        diagnostics = dev.engine_diagnostic_lines(output)
        trial = result[language] = {"exit": code, "seconds": seconds, "trace": trace,
                                    "diagnostics": diagnostics, "log": log.name}
        trial["passed"] = code == 0 and trace == expected and not diagnostics
        if language == "kotlin":
            trial["cleanup"] = kotlin_instance_cleanup(output)
            trial["passed"] &= trial["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="1", instance_free="1")
    result["passed"] = result["csharp"]["passed"] and result["kotlin"]["passed"]
    return result


def compare_indexed_resource_rows(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "indexed-resource-rows", "IndexedResourceRowsReference.cs", "3",
        "methods=true detached=true applied=true text=true binary=true cleared=true retained=true released=true",
        inspector_probe=ROOT / "parity/native-resource-groups-inspector/probe.gd",
    )


def compare_native_resource_rows(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "native-resource-rows", "NativeResourceRowsReference.cs", "4",
        "defaults=true methods=true detached=true retained=true applied=true released=true "
        "text=true binary=true cleared=true cleanup=true",
        inspector_probe=ROOT / "parity/native-resource-groups-inspector/probe.gd",
    )


def compare_native_resource_groups(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "native-resource-groups", "NativeResourceGroupsReference.cs", "4",
        "defaults=true methods=true detached=true retained=true applied=true released=true "
        "text=true binary=true cleared=true cleanup=true",
        inspector_probe=ROOT / "parity/native-resource-groups-inspector/probe.gd",
    )


def compare_native_resource_maps(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "native-resource-maps", "NativeResourceMapsReference.cs", "4",
        "defaults=true methods=true detached=true retained=true applied=true released=true "
        "text=true binary=true cleared=true cleanup=true",
    )


def compare_named_animation_libraries(binary, project, env, dev):
    return compare_flat_packed_maps(
        binary, project, env, dev, "named-animation-libraries", "NamedAnimationLibrariesReference.cs", "4",
        "defaults=true methods=true detached=true retained=true applied=true menu=true queued=true "
        "played=true refused=true text=true binary=true cleared=true cleanup=true",
    )


@isolated_kotlin_project
def compare_flat_packed_maps(
    binary, project, env, dev, name, csharp_script, instances, trace, *, kotlin_project_dir, inspector_probe=None, runtime_files=(),
):
    scripts = {"kotlin": f"kotlin_{name.replace('-', '_')}.kt", "csharp": csharp_script}
    source = (ROOT / f"parity/{name}/probe.gd").read_text()
    marker = name.upper().replace("-", "_")
    expected = [f"{marker}_SHARED {trace}"]
    result = {}
    kotlin_workspace = kotlin_project_dir
    (kotlin_workspace / "project.godot").write_text(
        'config_version=5\n[application]\n'
        f'config/name="godot-kotlin-{name}-runtime"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(kotlin_workspace, scripts["kotlin"], dev)
    for asset in runtime_files:
        for workspace in (kotlin_workspace, project):
            shutil.copy2(asset, workspace / asset.name)
    warm = LOGS / f"csharp-reference-{name}-kotlin-runtime-warmup.log"
    warm_rc, warm_output, _ = run(
        [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--path", str(kotlin_workspace),
         "--import", "--quit-after", "120"], warm, env=env, timeout=45)
    warm_errors = dev.engine_diagnostic_lines(warm_output)
    if warm_rc or warm_errors:
        return {"passed": False, "kotlin_warmup": {"exit": warm_rc, "diagnostics": warm_errors, "log": warm.name}}
    for language, engine, workspace in (("csharp", binary, project), ("kotlin", dev.ENGINE, kotlin_workspace)):
        driver = WORK / f"{name}-{language}.gd"
        driver.write_text(source.replace(f"res://scripts/{scripts['kotlin']}", f"res://scripts/{scripts[language]}"))
        log = LOGS / f"csharp-reference-{name}-{language}.log"
        flags = ["--", "--shared"] if language == "csharp" else []
        code, output, seconds = run(
            [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(driver), *flags],
            log, env=env, timeout=35,
        )
        item = result[language] = {
            "exit": code, "seconds": seconds, "trace": prefixed(output, f"{marker}_SHARED "),
            "refusals": prefixed(output, f"{marker}_KOTLIN "),
            "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name,
        }
        item["passed"] = (code == 0 and item["trace"] == expected and not item["diagnostics"]
                          and prefixed(output, f"{marker}_RESULT ") ==
                          [f"{marker}_RESULT failures=0"])
        if language == "kotlin":
            item["cleanup"] = kotlin_instance_cleanup(output)
            item["passed"] &= (item["refusals"] == [f"{marker}_KOTLIN malformed_atomic=true"]
                               and item["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create=instances, instance_free=instances))
    inspector = name + "-inspector"
    probe = (inspector_probe or ROOT / "parity/csharp-named-flat-packed-inspector/probe.gd").read_text()
    probe = probe.replace("@PROFILE@", name).replace("@TRACE@", f"CSHARP_{marker}_INSPECTOR")
    session = run_editor_asset_workflow(binary, project, env, dev, inspector, scripts, lambda workspace: None,
                                        editor_flags=("--disable-crash-handler",), probe_source=probe)
    expected_inspector = [
        f"CSHARP_{marker}_INSPECTOR_SHARED seeded=true metadata=true edited=true "
        "undo_redo=true widgets_released=true",
        f"CSHARP_{marker}_INSPECTOR_RESULT failures=0",
    ]
    session["passed"] = (
        all(session.get(lang, {}).get("exit") == 0 and session[lang]["trace"] == expected_inspector
            and not session[lang]["diagnostics"] for lang in scripts)
        and session["kotlin"].get("cleanup") == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="0", instance_free="0")
    )
    result["inspector"] = session
    result["passed"] = all(item["passed"] for item in result.values())
    return result


def compare_grouped_geometry_inspector(binary, project, env, dev):
    return compare_grouped_rows_inspector(binary, project, env, dev, "grouped-geometry-inspector",
        {"csharp": "GroupedGeometryReference.cs", "kotlin": "kotlin_grouped_geometry.kt"},
        ("groupedOutlines", "groupedTangents"))


def compare_grouped_animation_inspector(binary, project, env, dev):
    return compare_grouped_rows_inspector(binary, project, env, dev, "grouped-animation-inspector",
        {"csharp": "GroupedAnimationSamplesReference.cs", "kotlin": "kotlin_grouped_animation_samples.kt"},
        ("sampleValues", "sampleTimes"))


def compare_grouped_rows_inspector(binary, project, env, dev, name, scripts, properties):
    result = run_editor_asset_workflow(
        binary, project, env, dev, name, scripts, lambda workspace: None,
        probe_name="grouped-geometry-inspector",
    )
    expected = [
        f"CSHARP_GROUPED_GEOMETRY_INSPECTOR_EDIT property={name} seeded=true emitted=true edited=true undo=true redo=true"
        for name in properties
    ] + [
        "CSHARP_GROUPED_GEOMETRY_INSPECTOR_CLEANUP independent=true cleaned=true",
        "CSHARP_GROUPED_GEOMETRY_INSPECTOR_RESULT failures=0",
    ]
    result["passed"] = all(
        result.get(lang, {}).get("warmup_exit") == 0 and not result[lang]["warmup_diagnostics"]
        and result[lang].get("exit") == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == expected
        for lang in ("csharp", "kotlin")
    )
    return result


def compare_named_packed_resources(binary, project, env, dev):
    driver = ROOT / "parity/named-packed-resources/probe.gd"
    reference = project / "named_packed_resources_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_named_packed_resources.kt", "NamedPackedResourcesReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-packed-resources-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "NAMED_PACKED_RESOURCES_"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = [dev.NAMED_PACKED_RESOURCES_SHARED_RESULT, "NAMED_PACKED_RESOURCES_RESULT failures=0"]
    result["passed"] = all(item["exit"] == 0 and item["trace"] == expected and not item["diagnostics"]
                           for item in result.values())
    return result


def compare_named_integral_groups(binary, project, env, dev):
    driver = ROOT / "parity/grouped-integer-rows/named-probe.gd"
    reference = project / "named_integral_groups_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_grouped_binary_chunks.kt", "GroupedBinaryChunksReference.cs")
                         .replace("kotlin_grouped_integer_rows.kt", "GroupedIntegerRowsReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-integral-groups-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "NAMED_INTEGRAL_GROUPS_"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = [dev.NAMED_INTEGRAL_GROUPS_SHARED_RESULT, "NAMED_INTEGRAL_GROUPS_RESULT failures=0"]
    result["passed"] = all(item["exit"] == 0 and item["trace"] == expected and not item["diagnostics"]
                           for item in result.values())
    return result


def compare_named_grouped_paths(binary, project, env, dev):
    driver = ROOT / "parity/grouped-paths-3d/named-probe.gd"
    reference = project / "named_grouped_paths_probe.gd"
    reference.write_text(driver.read_text().replace("kotlin_grouped_paths_3d.kt", "GroupedPaths3DReference.cs"))
    result = {}
    for lang, engine, workspace, probe in (
            ("csharp", binary, project, reference), ("kotlin", dev.ENGINE, dev.PROJECT, driver)):
        log = LOGS / f"csharp-reference-named-grouped-paths-{lang}.log"
        code, output, seconds = run([str(engine), "--headless", "--path", str(workspace), "--script", str(probe),
                                     "--", "--shared"], log, env=env, timeout=60)
        result[lang] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "NAMED_GROUPED_3D_"),
                        "diagnostics": dev.engine_diagnostic_lines(output), "log": log.name}
    expected = [dev.NAMED_GROUPED_3D_SHARED_RESULT, "NAMED_GROUPED_3D_RESULT failures=0"]
    result["passed"] = all(item["exit"] == 0 and item["trace"] == expected and not item["diagnostics"]
                           for item in result.values())
    return result


def compare_grouped_paths_inspector(binary, project, env, dev):
    result = run_editor_asset_workflow(
        binary, project, env, dev, "grouped-paths-inspector",
        {"csharp": "GroupedPaths3DReference.cs", "kotlin": "kotlin_grouped_paths_3d.kt"},
        lambda workspace: None,
    )
    expected = [
        "CSHARP_GROUPED_PATHS_INSPECTOR_SHARED seeded=true edited=true undo_redo=true cleaned=true",
        "CSHARP_GROUPED_PATHS_INSPECTOR_RESULT failures=0",
    ]
    result["passed"] = all(
        result.get(lang, {}).get("exit") == 0 and result[lang]["trace"] == expected
        and not result[lang]["diagnostics"] for lang in ("csharp", "kotlin")
    )
    return result


def compare_editor_script(binary, project, env, dev):
    """Choose or cancel the editor's own global EditorScript command on two different scenes."""
    scripts = {"csharp": "KotlinEditorScriptProbe.cs", "kotlin": "kotlin_editor_script.kt"}

    def prepare(workspace):
        for name in ("First", "Second"):
            (workspace / f"{name}.tscn").write_text(f'[gd_scene format=3]\n\n[node name="{name}" type="Node3D"]\n')

    result = run_editor_asset_workflow(binary, project, env, dev, "editor-script", scripts, prepare)
    expected = [f"CSHARP_EDITOR_SCRIPT_ROUND scene={scene} cancelled=true executed=true authored=true released=true"
                for scene in ("First", "Second")] + ["CSHARP_EDITOR_SCRIPT_RESULT failures=0"]
    for lang in scripts:
        item = result.get(lang, {})
        if "exit" not in item:
            return result
        # The headless display backend can emit this exact placement notice on each real popup.
        placement = "ERROR: Window 0 spawned at invalid position: (0, 24)."
        item["headless_placement_notices"] = item["diagnostics"].count(placement)
        # Both fixture scripts exercise these two legacy getters alongside the current singleton API.
        expected_warnings = [
            "WARNING: EditorInterface is a global singleton and can be accessed directly by its name.",
            "WARNING: EditorScript::get_scene is deprecated. Use EditorInterface::get_edited_scene_root instead.",
        ]
        item["passed"] = (item["exit"] == 0 and item["trace"] == expected
                          and item["callbacks"].splitlines() == ["es:run scene=First", "es:run scene=Second"]
                          and item["headless_placement_notices"] <= 4
                          and [line for line in item["diagnostics"] if line != placement] == expected_warnings)
    result["passed"] = (all(result[lang]["passed"] for lang in scripts)
                        and result["kotlin"]["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2"))
    return result


def compare_editor_main_screen(binary, project, env, dev):
    scripts = {"csharp": "EditorMainScreenReference.cs", "kotlin": "kotlin_main_screen_probe.kt"}

    def prepare(workspace):
        script = scripts["csharp"] if (workspace / "scripts" / scripts["csharp"]).is_file() else scripts["kotlin"]
        addon = workspace / "addons/editor_main_screen_parity"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Editor Main Screen Reference"\nscript="../../scripts/{script}"\n')

    result = run_editor_asset_workflow(binary, project, env, dev, "editor-main-screen", scripts, prepare)
    expected = [
        f"CSHARP_EDITOR_MAIN_SCREEN_ROUND round={round_} mounted=true dock=true starts_hidden=true "
        "selected=true hidden=true selected_again=true removed=true callbacks=true inactive=true dock_released=true"
        for round_ in range(2)
    ] + ["CSHARP_EDITOR_MAIN_SCREEN_RESULT failures=0"]
    events = [
        f"EDITOR_MAIN_SCREEN_EVENTS round={round_} enter;icon;enable;screen:KotlinMain;screen:2D;"
        "screen:KotlinMain;screen:2D;visible:false;disable;exit"
        for round_ in range(2)
    ]
    for lang in scripts:
        item = result.get(lang, {})
        if "exit" not in item:
            return result
        output = (LOGS / item["log"]).read_text()
        item["events"] = prefixed(output, "EDITOR_MAIN_SCREEN_EVENTS ")
        item["passed"] = (item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
                          and item["events"] == events
                          and not re.search(r"ObjectDB instances were leaked|RIDs? .*were leaked|RID allocations.*leaked", output))
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(result[lang]["passed"] for lang in scripts)
    return result


def compare_editor_inspection(binary, project, env, dev):
    scripts = {"csharp": "EditorInspectionReference.cs", "kotlin": "kotlin_editor_inspection.kt"}

    def prepare(workspace):
        script = scripts["csharp"] if (workspace / "scripts" / scripts["csharp"]).is_file() else scripts["kotlin"]
        addon = workspace / "addons/editor_inspection_parity"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Editor Inspection Reference"\nscript="../../scripts/{script}"\n')

    result = run_editor_asset_workflow(binary, project, env, dev, "editor-inspection", scripts, prepare)
    expected = [
        f"CSHARP_EDITOR_INSPECTION_ROUND round={round_} bypassed=true edited=true replaced=true "
        "refused=true cleared=true inactive=true"
        for round_ in range(2)
    ] + ["CSHARP_EDITOR_INSPECTION_RESULT failures=0"]
    events = [
        f"EDITOR_INSPECTION_EVENTS round={round_} edit:A;show:true;edit:none;show:false;edit:B;show:true;edit:none;show:false"
        for round_ in range(2)
    ]
    for lang in scripts:
        item = result.get(lang, {})
        if "exit" not in item:
            return result
        output = (LOGS / item["log"]).read_text()
        item["events"] = prefixed(output, "EDITOR_INSPECTION_EVENTS ")
        item["passed"] = (item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
                          and item["events"] == events
                          and not re.search(r"ObjectDB instances were leaked|RIDs? .*were leaked|RID allocations.*leaked", output))
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(result[lang]["passed"] for lang in scripts)
    return result


def compare_editor_dock_relocation(binary, project, env, dev, languages=("csharp", "kotlin")):
    name = "editor-dock-relocation"
    fixture = ROOT / "parity/editor-dock-relocation"
    scripts = {"csharp": "RelocatableDockReference.cs", "kotlin": "kotlin_relocatable_dock.kt"}
    hosts = {"csharp": "RelocatableDockHostReference.cs", "kotlin": "kotlin_relocatable_dock_host.kt"}

    def prepare(workspace):
        pass

    result = {"passed": False}
    for lang in languages:
        probe = (fixture / "probe.gd").read_text().replace("@HOST@", hosts[lang])
        trial = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
            extra_kotlin_scripts=(hosts["kotlin"],), languages=(lang,),
            editor_flags=("--disable-crash-handler",), probe_source=probe)
        item = result[lang] = trial[lang]
        if "exit" not in item:
            return result
        item["snapshots"] = {}
        for label, slot in (("right", 4), ("bottom", 8), ("main", 11)):
            config = WORK / f"{name}-{lang}" / f"relocation_{slot}.cfg"
            if config.is_file():
                copied = LOGS / f"{name}-{lang}-{label}.cfg"
                shutil.copy2(config, copied)
                item["snapshots"][label] = {"file": copied.name, "sha256": sha256(copied), "slot": slot}
        trace = [
            "CSHARP_EDITOR_DOCK_RELOCATION_EVENTS raw_before=0:1 raw_after=0:1 native=0:1,8:2,11:8 managed=4:1,8:2,11:8",
            "CSHARP_EDITOR_DOCK_RELOCATION_LAYOUT legacy=true mounted=true duplicate=true invalid=true "
            "lateral=true no_op=true bottom=true main=true retained=true saved=true closed_slot=true guarded=true closed=true cleanup=true",
            "CSHARP_EDITOR_DOCK_RELOCATION_RESULT failures=0",
        ]
        events = next((line for line in item["trace"] if line.startswith("CSHARP_EDITOR_DOCK_RELOCATION_EVENTS ")), "")
        item["events"] = dict(re.findall(r"(\w+)=([0-9:,]+)", events))
        item["passed"] = (item["exit"] == 0 and not item["diagnostics"] and item["trace"] == trace and
                          set(item["snapshots"]) == {"right", "bottom", "main"})
        if lang == "kotlin":
            cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="4", instance_free="4")
            item["passed"] = item["passed"] and item["cleanup"] == cleanup
    result["passed"] = all(result[lang]["passed"] for lang in languages)
    return result


def compare_editor_owned_dock(binary, project, env, dev):
    scripts = {"csharp": "EditorOwnedDockReference.cs", "kotlin": "kotlin_editor_owned_dock.kt"}

    def prepare(workspace):
        script = scripts["csharp"] if (workspace / "scripts" / scripts["csharp"]).is_file() else scripts["kotlin"]
        addon = workspace / "addons/editor_owned_dock_parity"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Editor Owned Dock Reference"\nscript="../../scripts/{script}"\n')

    result = run_editor_asset_workflow(binary, project, env, dev, "editor-owned-dock", scripts, prepare)
    expected = [
        f"CSHARP_EDITOR_OWNED_DOCK_ROUND round={round_} empty=true registered=true typed=true content=true "
        "shown=true hidden=true reopened=true detached=true released=true inactive=true"
        for round_ in range(2)
    ] + ["CSHARP_EDITOR_OWNED_DOCK_RESULT failures=0"]
    for lang in scripts:
        item = result.get(lang, {})
        if "exit" not in item:
            return result
        output = (LOGS / item["log"]).read_text()
        item["passed"] = (item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
                          and not re.search(r"ObjectDB instances were leaked|RIDs? .*were leaked|RID allocations.*leaked", output))
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(result[lang]["passed"] for lang in scripts)
    return result


def compare_editor_layout(binary, project, env, dev):
    scripts = {"csharp": "EditorLayoutReference.cs", "kotlin": "kotlin_editor_layout.kt"}
    fixture = ROOT / "parity/csharp-editor-layout/probe.gd"
    expected = {
        "save": "empty=true seeded=true first=true second=true",
        "restore": "restored=true released=true inactive=true malformed=true",
        "reject": "rejected=true unchanged=true prepared_missing=true",
        "missing": "rejected=true scoped=true",
    }
    plugin_cfg = "res://addons/editor_layout_parity/plugin.cfg"
    driver_cfg = "res://addons/layout_driver/plugin.cfg"
    cleanup = EXPECTED_KOTLIN_CLEANUP
    result = {"passed": False}
    for lang, engine in (("csharp", binary), ("kotlin", dev.ENGINE)):
        workspace = WORK / f"editor-layout-{lang}"
        if workspace.exists():
            shutil.rmtree(workspace)
        if lang == "csharp":
            shutil.copytree(project, workspace)
        else:
            workspace.mkdir()
            (workspace / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="godot-kotlin-editor-layout-reference"\n'
                '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
            stage_kotlin_extension(workspace, scripts[lang], dev)
        command = [str(engine), "--headless", "--path", str(workspace)]
        prefix = f"csharp-reference-editor-layout-{lang}"
        warmup = LOGS / f"{prefix}-warmup.log"
        code, output, seconds = run([*command, "--import", "--quit-after", "120"], warmup, env=env, timeout=120)
        item = result[lang] = {"warmup_exit": code, "warmup_seconds": seconds,
                              "warmup_diagnostics": dev.engine_diagnostic_lines(output), "warmup_log": warmup.name,
                              "phases": {}}
        if code or item["warmup_diagnostics"]:
            return result
        addon = workspace / "addons/editor_layout_parity"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Editor Layout Parity"\nscript="../../scripts/{scripts[lang]}"\n')
        driver = workspace / "addons/layout_driver"
        driver.mkdir()
        shutil.copy2(fixture, driver / "probe.gd")
        (driver / "plugin.cfg").write_text('[plugin]\nname="Editor Layout Driver"\nscript="probe.gd"\n')
        settings = workspace / "project.godot"
        enabled = (settings.read_text()
                   + f'\n[editor_plugins]\nenabled=PackedStringArray("{plugin_cfg}", "{driver_cfg}")\n')

        for phase, payload in expected.items():
            settings.write_text(enabled)
            log = LOGS / f"{prefix}-{phase}.log"
            code, output, seconds = run(
                [*command, "--editor", "--max-fps", "60", "--quit-after", "2100"],
                log, env=dict(env, GODOT_KOTLIN_LAYOUT_PHASE=phase), timeout=55)
            trace = prefixed(output, "CSHARP_EDITOR_LAYOUT_")
            diagnostics = dev.export_log_errors(output)
            observed = item["phases"][phase] = {
                "exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
            }
            layout = workspace / ".godot/editor/editor_layout.cfg"
            if layout.is_file():
                artifact = LOGS / f"{prefix}-{phase}.cfg"
                shutil.copy2(layout, artifact)
                observed["artifact"] = {"file": artifact.name, "sha256": sha256(artifact)}
            if lang == "kotlin":
                observed["cleanup"] = kotlin_instance_cleanup(output)
            observed["passed"] = (code == 0 and not diagnostics and "artifact" in observed and trace == [
                f"CSHARP_EDITOR_LAYOUT_{phase.upper()} {payload}",
                f"CSHARP_EDITOR_LAYOUT_RESULT phase={phase} failures=0",
            ] and (lang == "csharp" or observed["cleanup"] == cleanup))
            if not observed["passed"]:
                return result
    result["passed"] = True
    return result


def compare_editor_dock_layout(binary, project, env, dev, languages=("csharp", "kotlin")):
    scripts = {"csharp": "EditorDockLayoutReference.cs", "kotlin": "kotlin_editor_dock_layout.kt"}
    fixture = (ROOT / "parity/editor-dock-layout/probe.gd").read_text()
    expected = {
        "save": "seed=true initial=true atomic=true scope=true closed=true foreign=true",
        "restore": "restored=true scope=true foreign=true poison=true",
        "reject": "refused=true unaffected=true untouched=true",
        "recover": "restored=true scope=true foreign=true",
    }
    result = {"passed": False}
    for lang in languages:
        workspace = WORK / f"editor-dock-layout-{lang}"
        if workspace.exists():
            shutil.rmtree(workspace)
        if lang == "csharp":
            shutil.copytree(project, workspace)
            engine = binary
        else:
            workspace.mkdir()
            (workspace / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="Editor Dock Layout"\n'
                '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
            stage_kotlin_extension(workspace, scripts[lang], dev)
            engine = dev.ENGINE
        prefix = f"editor-dock-layout-{lang}"
        command = [str(engine), "--headless", "--path", str(workspace), "--disable-crash-handler"]
        warmup = LOGS / f"{prefix}-warmup.log"
        code, output, seconds = run([*command, "--import", "--quit-after", "120"], warmup, env=env, timeout=120)
        item = result[lang] = {"warmup_exit": code, "warmup_seconds": seconds,
                              "warmup_diagnostics": dev.engine_diagnostic_lines(output), "warmup_log": warmup.name,
                              "phases": {}}
        if code or item["warmup_diagnostics"]:
            return result
        addon = workspace / "addons/parity_editor_dock_layout"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text('[plugin]\nname="Editor Dock Layout"\nscript="probe.gd"\n')
        (addon / "probe.gd").write_text(fixture.replace("@SCRIPT@", scripts[lang]))
        settings = workspace / "project.godot"
        enabled = settings.read_text() + (
            '\n[editor_plugins]\nenabled=PackedStringArray("res://addons/parity_editor_dock_layout/plugin.cfg")\n')
        layout = workspace / ".godot/editor/editor_layout.cfg"
        golden = LOGS / f"{prefix}-save.cfg"
        for phase, payload in expected.items():
            settings.write_text(enabled)
            if phase == "recover":
                shutil.copy2(golden, layout)
            log = LOGS / f"{prefix}-{phase}.log"
            code, output, seconds = run(
                [*command, "--editor", "--max-fps", "60", "--quit-after", "600"], log,
                env=dict(env, GODOT_KOTLIN_DOCK_LAYOUT_PHASE=phase), timeout=30)
            trace = prefixed(output, "CSHARP_EDITOR_DOCK_LAYOUT_")
            diagnostics = dev.export_log_errors(output)
            observed = item["phases"][phase] = {
                "exit": code, "seconds": seconds, "trace": trace, "diagnostics": diagnostics, "log": log.name,
            }
            if layout.is_file():
                artifact = LOGS / f"{prefix}-{phase}.cfg"
                shutil.copy2(layout, artifact)
                observed["artifact"] = {"file": artifact.name, "sha256": sha256(artifact)}
            expected_cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
            if lang == "kotlin":
                observed["cleanup"] = kotlin_instance_cleanup(output)
            observed["passed"] = (code == 0 and not diagnostics and "artifact" in observed and trace == [
                f"CSHARP_EDITOR_DOCK_LAYOUT_{phase.upper()} {payload} cleanup=true",
                f"CSHARP_EDITOR_DOCK_LAYOUT_RESULT phase={phase} failures=0",
            ] and (lang == "csharp" or observed["cleanup"] == expected_cleanup))
            if not observed["passed"]:
                return result
    result["passed"] = True
    return result


def compare_editor_play(binary, project, env, dev):
    scripts = {"csharp": "EditorPlayReference.cs", "kotlin": "kotlin_editor_play.kt"}
    fixture = ROOT / "parity/csharp-editor-play"

    def prepare(workspace):
        script = scripts["csharp"] if (workspace / "scripts" / scripts["csharp"]).is_file() else scripts["kotlin"]
        addon = workspace / "addons/editor_play_parity"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Editor Play Reference"\nscript="../../scripts/{script}"\n')
        for suffix in ("gd", "tscn"):
            shutil.copy2(fixture / f"game.{suffix}", workspace / f"editor_play_game.{suffix}")

    result = run_editor_asset_workflow(binary, project, env, dev, "editor-play", scripts, prepare)
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    expected = [
        f"CSHARP_EDITOR_PLAY_ROUND round={round_} registered=true blocked=true launched=true called=true "
        "paused=true released=true inactive=true"
        for round_ in range(2)
    ] + ["CSHARP_EDITOR_PLAY_RESULT failures=0"]
    refused = "ERROR: An EditorPlugin build callback failed."
    artifact = hashlib.sha256(b"headless|res://editor_play_game.tscn|from-editor-plugin").hexdigest()
    for lang in scripts:
        item = result[lang]
        output = (LOGS / item["log"]).read_text()
        records = re.findall(r"^EDITOR_PLAY_ARTIFACT round=(\d+) sha256=([0-9a-f]{64})$", output, re.MULTILINE)
        item["artifacts"] = [{"round": int(round_), "sha256": digest} for round_, digest in records]
        item["expected_build_refusals"] = item["diagnostics"].count(refused)
        item["passed"] = (item["exit"] == 0 and item["diagnostics"] == [refused, refused] and item["trace"] == expected
                          and records == [("0", artifact), ("1", artifact)])
    # The launched headless games load the same extension. Only the parent editor mounts Kotlin scripts.
    output = (LOGS / result["kotlin"]["log"]).read_text()
    counters = [dict(re.findall(r"\b(\w+)=(\d+)\b", line))
                for line in prefixed(output, "[godot-kotlin] script counters: ")]
    ledgers = [{key: counter.get(key) for key in EXPECTED_KOTLIN_CLEANUP} for counter in counters]
    idle = dict.fromkeys(EXPECTED_KOTLIN_CLEANUP, "0")
    active = [ledger for ledger in ledgers if ledger != idle]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["kotlin"]["cleanup"] = active[0] if len(active) == 1 else None
    result["kotlin"]["idle_subprocess_ledgers"] = ledgers.count(idle)
    result["passed"] = active == [cleanup] and all(result[lang]["passed"] for lang in scripts)
    return result


def compare_editor_workspace_state(binary, project, env, dev):
    name = "editor-workspace-state"
    scripts = {"kotlin": "kotlin_editor_workspace_state.kt", "csharp": "EditorWorkspaceStateReference.cs"}
    expected = [
        "CSHARP_EDITOR_WORKSPACE_STATE_SHARED staged=true saved=true distinct=true closed=true restored=true "
        "refused=true recovered=true cleanup=true",
        "CSHARP_EDITOR_WORKSPACE_STATE_RESULT failures=0",
    ]

    def prepare(workspace):
        script = next(script for script in scripts.values() if (workspace / "scripts" / script).is_file())
        addon = workspace / "addons/typed_workspace_145"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(f'[plugin]\nname="Typed Workspace"\nscript="../../scripts/{script}"\n')
        for scene in ("first", "second"):
            (workspace / f"workspace-{scene}.tscn").write_text(
                '[gd_scene format=3]\n\n[node name="Workspace" type="Node"]\n'
                '\n[node name="Anchor" type="Node" parent="."]\n')

    probe = (ROOT / "parity/editor-workspace-state/probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
                                       editor_flags=("--disable-crash-handler",), probe_source=probe)
    for language in scripts:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        raw = (LOGS / trial["log"]).read_text()
        trial["math"] = prefixed(raw, "EDITOR_WORKSPACE_MATH ")
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected and not trial["diagnostics"]
                           and trial["math"] == ["EDITOR_WORKSPACE_MATH shapes=16 saved=true restored=true refused=true"])
        if language == "kotlin":
            trial["passed"] = trial["passed"] and trial["cleanup"] == EXPECTED_KOTLIN_CLEANUP
    result["passed"] = all(result[language]["passed"] for language in scripts)
    return result


def compare_editor_highlighter_factory(binary, project, env, dev):
    name = "editor-highlighter-factory"
    scripts = {"kotlin": "kotlin_editor_highlighter_factory.kt", "csharp": "EditorHighlighterFactoryReference.cs"}
    expected = [
        "CSHARP_EDITOR_HIGHLIGHTER_FACTORY_SHARED distinct=true colors=true isolated=true refused_type=true "
        "refused_configuration=true stopped=true cleanup=true",
        "CSHARP_EDITOR_HIGHLIGHTER_FACTORY_LANGUAGES packed=true automatic=true cleanup=true",
        "CSHARP_EDITOR_HIGHLIGHTER_FACTORY_RESULT failures=0",
    ]

    def prepare(workspace):
        for label in ("first", "second", "wrong", "decline", "unregistered"):
            (workspace / f"highlight-{label}.gd").write_text(f"# factory {label}\nextends Node\n")
        (workspace / "wrong-factory-type.gd").write_text("@tool\nextends Node\n")

    probe = (ROOT / "parity/editor-highlighter-factory/probe.gd").read_text()
    result = run_editor_asset_workflow(binary, project, env, dev, name, scripts, prepare,
                                       editor_flags=("--disable-crash-handler",), probe_source=probe)
    for language in scripts:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        markers = list(expected)
        if language == "kotlin":
            markers.insert(-1, "CSHARP_EDITOR_HIGHLIGHTER_FACTORY_KOTLIN_METADATA typed=true")
        trial["passed"] = trial["exit"] == 0 and trial["trace"] == markers and not trial["diagnostics"]
        if language == "kotlin":
            trial["passed"] = trial["passed"] and trial["cleanup"] == dict(EXPECTED_KOTLIN_CLEANUP, instance_create="6", instance_free="6")
    result["passed"] = all(result[language]["passed"] for language in scripts)
    return result


def compare_editor_scene_state(binary, project, env, dev):
    scripts = {"csharp": "EditorSceneStateReference.cs", "kotlin": "kotlin_editor_scene_state.kt"}

    def prepare(workspace):
        script = scripts["csharp"] if (workspace / "scripts" / scripts["csharp"]).is_file() else scripts["kotlin"]
        addon = workspace / "addons/editor_scene_state"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(
            f'[plugin]\nname="Scene State Reference"\nscript="../../scripts/{script}"\n')

    result = run_editor_asset_workflow(binary, project, env, dev, "editor-scene-state", scripts, prepare)
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    expected = [
        f"CSHARP_EDITOR_SCENE_STATE_ROUND round={round_} registered=true applied=true recorded=true refused=true "
        "restored=true released=true inactive=true"
        for round_ in range(2)
    ] + ["CSHARP_EDITOR_SCENE_STATE_RESULT failures=0"]
    external_expected = [
        f"CSHARP_EDITOR_EXTERNAL_DATA_ROUND round={round_} failed_write=true reported=true recovered=true "
        "repeated=true scoped=true inactive=true"
        for round_ in range(2)
    ]
    external_artifacts = [
        {"round": round_, "sha256": hashlib.sha256(f"revision-{round_ + 1}".encode()).hexdigest()}
        for round_ in range(2)
    ]
    for lang in scripts:
        item = result[lang]
        output = (LOGS / item["log"]).read_text()
        artifacts = re.findall(
            r"^EDITOR_SCENE_STATE_ARTIFACT round=(\d+) scene_sha256=([0-9a-f]{64}) state_sha256=([0-9a-f]{64})$",
            output, re.MULTILINE)
        item["artifacts"] = [{"round": int(round_), "scene_sha256": scene, "state_sha256": state}
                             for round_, scene, state in artifacts]
        external = re.findall(r"^EDITOR_EXTERNAL_DATA_ARTIFACT round=(\d+) sha256=([0-9a-f]{64})$", output, re.MULTILINE)
        item["external_trace"] = prefixed(output, "CSHARP_EDITOR_EXTERNAL_DATA_ROUND ")
        item["external_artifacts"] = [{"round": int(round_), "sha256": digest} for round_, digest in external]
        item["passed"] = (item["exit"] == 0 and not item["diagnostics"] and item["trace"] == expected
                          and [row["round"] for row in item["artifacts"]] == [0, 1]
                          and item["external_trace"] == external_expected and item["external_artifacts"] == external_artifacts)
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(result[lang]["passed"] for lang in scripts)
    return result


def compare_editor_breakpoint_panel(binary, project, env, dev):
    scripts = {"csharp": "BreakpointPanelReference.cs", "kotlin": "kotlin_breakpoint_panel.kt"}

    def prepare(workspace):
        target = ROOT / "parity/csharp-breakpoint-panel/target.gd"
        shutil.copy2(target, workspace / "breakpoint_panel_target.gd")

    result = run_editor_asset_workflow(
        binary, project, env, dev, "breakpoint-panel", scripts, prepare, editor_flags=("--language", "en"),
    )
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    expected = [
        f"CSHARP_BREAKPOINT_PANEL_ROUND round={round_} seeded=true ignored=true jumped=true removed=true "
        "cleared=true retained=true released=true inactive=true"
        for round_ in range(2)
    ] + ["CSHARP_BREAKPOINT_PANEL_RESULT failures=0"]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(
        result[lang]["exit"] == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == expected
        for lang in scripts)
    return result


def compare_editor_size_flags(binary, project, env, dev):
    scripts = {"csharp": "ContainerFlags.cs", "kotlin": "kotlin_container_flags.kt"}
    result = run_editor_asset_workflow(binary, project, env, dev, "sizeflags", scripts, lambda _workspace: None)
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    expected = [
        f"CSHARP_SIZEFLAGS_ROUND round={round_} initial=true updated=true callbacks=true inspector=true fallback=true cleaned=true"
        for round_ in range(2)
    ] + ["CSHARP_SIZEFLAGS_RESULT failures=0"]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(
        result[lang]["exit"] == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == expected
        for lang in scripts)
    return result


def compare_editor_animation_caption(binary, project, env, dev):
    def prepare(workspace):
        (workspace / "caption.tscn").write_text(
            '[gd_scene format=3]\n\n[node name="Caption" type="Node"]\n\n'
            '[node name="Rig" type="AnimationTree" parent="."]\nactive = false\n\n'
            '[node name="Alternate" type="AnimationTree" parent="."]\nactive = false\n')
    scripts = {"csharp": "AnimationCaption.cs", "kotlin": "kotlin_animation_caption.kt"}
    result = run_editor_asset_workflow(binary, project, env, dev, "animationcaption", scripts, prepare)
    if not all("exit" in result.get(lang, {}) for lang in scripts):
        return result
    expected = [
        f"CSHARP_ANIMATIONCAPTION_ROUND round={round_} initial=true updated=true callbacks=true fallback=true"
        for round_ in range(2)
    ] + ["CSHARP_ANIMATIONCAPTION_RELEASE resource=true graph_replaced=true", "CSHARP_ANIMATIONCAPTION_RESULT failures=0"]
    cleanup = dict(EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
    result["passed"] = result["kotlin"]["cleanup"] == cleanup and all(
        result[lang]["exit"] == 0 and not result[lang]["diagnostics"] and result[lang]["trace"] == expected
        for lang in scripts)
    return result


def compare_editor_preview_registration(binary, project, env, dev):
    """Compare original editor add/remove and ownership without assuming a headless preview worker."""
    from editor_preview_boundary import PLUGIN, PREVIEW_TRACE, PROJECT, probe_source

    result = {}
    for language in ("csharp", "gdscript"):
        workspace = WORK / f"preview-registration-{language}"
        if workspace.exists():
            shutil.rmtree(workspace)
        stage_managed_editor_probe(project, workspace, "PreviewRegistrationReference.cs")
        addon = workspace / "addons/preview_boundary"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text(PLUGIN)
        (addon / "probe.gd").write_text(probe_source(managed=language == "csharp"))
        settings = PROJECT.format(name=f"preview-registration-{language}").replace(
            "[editor_plugins]", 'config/features=PackedStringArray("4.8", "C#")\n[editor_plugins]')
        (workspace / "project.godot").write_text(settings + '\n[dotnet]\nproject/assembly_name="CSharpReference"\n')
        log = LOGS / f"csharp-reference-preview-registration-{language}.log"
        code, output, seconds = run(
            [str(binary), "--headless", "--editor", "--path", str(workspace), "--max-fps", "60", "--quit-after", "600"],
            log, env=env, timeout=40)
        result[language] = {"exit": code, "seconds": seconds, "trace": prefixed(output, "PREVIEW_"),
                            "diagnostics": dev.export_log_errors(output), "log": log.name}
    result["passed"] = all(item["exit"] == 0 and item["trace"] == PREVIEW_TRACE and not item["diagnostics"]
                           for item in result.values())
    return result


def verify_csharp_source_refresh(binary, extension, env):
    cases = ("tab-cs-local-redo-reader", "tab-cs-local-mixed", "tab-cs-local-mixed-active-reader",
             "tab-cs-local-mixed-unsaved-active-reader", "tab-cs-local-target-history", "tab-cs-local-late-edit",
             "tab-cs-local-native-csharp-active-reader", "tab-cs-local-native-csharp-active-reader-late-setting",
             "tab-cs-local-native-csharp-active-reader-late-disk", "tab-cs-local-mixed-native-kotlin-active-reader",
             "tab-cs-local-mixed-native-kotlin-active-reader-late-setting", "tab-cs-local-native-csharp-unsaved-active-reader",
             "tab-cs-local-native-csharp-unsaved-active-reader-late")
    log = LOGS / "csharp-reference-git-source-refresh.log"
    command = [sys.executable, "-B", "parity/editor_vcs_linked_file.py", "--engine", str(binary),
               "--extension-dir", str(extension)]
    command.extend(argument for case in cases for argument in ("--case", case))
    code, output, seconds = run(command, log, cwd=ROOT, env=env, timeout=240)
    results = prefixed(output, "VCS_LINKED_FILE_CASE ")
    assemblies = prefixed(output, "VCS_LINKED_CSHARP_ASSEMBLY ")
    return {
        "exit": code, "seconds": seconds, "cases": results, "assemblies": assemblies, "log": log.name,
        "passed": code == 0 and results == [f"VCS_LINKED_FILE_CASE case={case} passed" for case in cases]
        and len(assemblies) == len(cases)
        and all(row.startswith(f"VCS_LINKED_CSHARP_ASSEMBLY case={case} unchanged=true sha256=")
                for case, row in zip(cases, assemblies)),
    }


def verify_csharp_pull_rebuild(binary, extension, env):
    from editor_vcs_linked_file import ASSEMBLY_BUILD_CASES

    log = LOGS / "csharp-reference-git-managed-rebuild.log"
    command = [sys.executable, "-B", "parity/editor_vcs_linked_file.py", "--engine", str(binary),
               "--extension-dir", str(extension)]
    command.extend(argument for case in ASSEMBLY_BUILD_CASES for argument in ("--case", case))
    code, output, seconds = run(command, log, cwd=ROOT, env=env, timeout=180)
    watchers = prefixed(output, "VCS_LINKED_NATIVE_MANAGED_WATCHER ")
    cases = prefixed(output, "VCS_LINKED_FILE_CASE ")
    expected = (
        "dll_exists=true dll_changed=true affected_reloaded=true unrelated_reloaded=true",
        "dll_exists=true dll_changed=false affected_reloaded=false unrelated_reloaded=false",
        "dll_exists=false dll_changed=true affected_reloaded=false unrelated_reloaded=false",
    )
    return {
        "exit": code, "seconds": seconds, "cases": cases, "watchers": watchers, "log": log.name,
        "passed": code == 0 and cases == [f"VCS_LINKED_FILE_CASE case={case} passed" for case in ASSEMBLY_BUILD_CASES]
        and watchers == [f"VCS_LINKED_NATIVE_MANAGED_WATCHER case={case} {state} existing_nodes_retained=true result=true"
                         for case, state in zip(ASSEMBLY_BUILD_CASES, expected, strict=True)],
    }


def compare_editor_warnings(binary, project, env, dev):
    kotlin = WORK / "editor-kotlin-project"
    if kotlin.exists():
        shutil.rmtree(kotlin)
    kotlin.mkdir()
    (kotlin / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="godot-kotlin-csharp-editor-reference"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    stage_kotlin_extension(kotlin, "tool_store.kt", dev)
    warm_log = LOGS / "csharp-reference-editor-kotlin-import.log"
    warm_code, warm_out, warm_secs = run(
        [str(dev.ENGINE), "--headless", "--path", str(kotlin), "--import", "--quit-after", "120"],
        warm_log, env=env, timeout=120)
    report = {"kotlin_import_exit": warm_code, "kotlin_import_seconds": warm_secs,
              "kotlin_import_diagnostics": dev.engine_diagnostic_lines(warm_out), "passed": False}
    if warm_code or report["kotlin_import_diagnostics"]:
        return report
    for language, engine, workspace, script in (
        ("csharp", binary, project, "res://scripts/ConfigurationWarning.cs"),
        ("kotlin", dev.ENGINE, kotlin, "res://scripts/tool_store.kt"),
    ):
        scene = editor_warning_project(workspace, script)
        log = LOGS / f"csharp-reference-editor-{language}-configuration-warning.log"
        code, out, secs = run([str(engine), "--headless", "--editor", "--path", str(workspace),
                               "--max-fps", "60", "--quit-after", "2100", scene],
                              log, env=env, timeout=45)
        report[language] = {"exit": code, "seconds": secs, "trace": prefixed(out, "CSHARP_EDITOR_WARN"),
                            "diagnostics": dev.engine_diagnostic_lines(out), "log": str(log.relative_to(ROOT))}
    report["kotlin_cleanup"] = kotlin_instance_cleanup(out)
    report["kotlin_packed_metadata"] = prefixed(out, "KOTLIN_EDITOR_WARNING_METADATA")
    report["passed"] = (report["kotlin_cleanup"] == EXPECTED_KOTLIN_CLEANUP
                        and report["kotlin_packed_metadata"] == ["KOTLIN_EDITOR_WARNING_METADATA packed=true"]
                        and all(report[lang]["exit"] == 0 and not report[lang]["diagnostics"]
                                and report[lang]["trace"] == EDITOR_WARNING_TRACE for lang in ("csharp", "kotlin")))
    return report


def compare_inspector_clipboard(engine, project, env, dev, languages=("csharp", "kotlin")):
    name = "inspector-clipboard-resource"
    scripts = {
        "csharp": "InspectorClipboardResourceReference.cs",
        "kotlin": "kotlin_inspector_clipboard_resource.kt",
    }
    expected = ["CSHARP_INSPECTOR_CLIPBOARD_RESOURCE clipboard=true exact=true retained=true scalar=true "
                "nil=true node=true ref=true explicit=true pasted=true "
                "held_on_exit=true owner_release=true"]
    probe = (ROOT / "parity/inspector-clipboard-resource/probe.gd").read_text()
    result = run_editor_asset_workflow(
        engine, project, env, dev, name, scripts, lambda workspace: None,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe,
    )
    result["passed"] = all(
        result.get(lang, {}).get("exit") == 0 and result[lang]["trace"] == expected
        and not result[lang]["diagnostics"] for lang in languages
    )
    composite = "INSPECTOR_CLIPBOARD_COMPOSITE typed=true detached=true explicit=true owner_exit=true legacy=true"
    for lang in languages:
        item = result.get(lang, {})
        if "log" in item:
            item["composite"] = prefixed(
                (LOGS / item["log"]).read_text(), "INSPECTOR_CLIPBOARD_COMPOSITE ")
            item["replay"] = prefixed(
                (LOGS / item["log"]).read_text(), "INSPECTOR_CLIPBOARD_REPLAY ")
        replay = "INSPECTOR_CLIPBOARD_REPLAY exact=true retained=true preserved=true cleared=true"
        result["passed"] = result["passed"] and item.get("composite") == [composite] and item.get("replay") == [replay]
    if "kotlin" in languages and "exit" in result.get("kotlin", {}):
        item = result["kotlin"]
        lines = (LOGS / item["log"]).read_text().splitlines()
        item["legacy_refused"] = "INSPECTOR_CLIPBOARD_LEGACY resource_refused=true" in lines
        item["replay_guard"] = "INSPECTOR_CLIPBOARD_REPLAY_GUARD legacy=true released=true" in lines
        result["passed"] = (result["passed"] and item["legacy_refused"] and item["replay_guard"]
                            and item["cleanup"] == EXPECTED_KOTLIN_CLEANUP)
    return result


def shared_deltas(probes):
    """Group measured differences by workflow, independent of pass/fail contracts."""
    groups = {
        "call_result": "NULL_SLOT_NONNULL EXPORT_SCALAR_ENUM_EDGE EXPORT_SCALAR_INT_EDGE METHOD_META_OMITTED "
                       "METHOD_META_VARARG_CALL NULL_STRING NULL_NONNULL CROSS_SCRIPT_HARD "
                       "CROSS_SCRIPT_HEIR CROSS_SCRIPT_SWAP OWN_LANG_DUP OWN_LANG_CALLS",
        "property_revert": "EXPORT_SCALAR_REVERT ACCESSOR_META_REVERT",
        "reflection": "NULL_SLOT_NULLABLE EXPORT_SCALAR_ENUM METHOD_META_DEFAULT METHOD_META_VARARG "
                      "ENUM_META_USAGE ENUM_META_CLASS ACCESSOR_META_LIST ACCESSOR_META_USAGE NULL_DEFAULT_META",
        "connections": "BIND_META_RELAY OWN_EVENT_BASELINE",
        "lifetime": "NULL_SLOT_OWN NULL_SLOT_CLEAR EXPORT_OBJECT_OWNERSHIP REF2_BORROW REF2_BORROW_DROP "
                    "REF2_TAIL LOGGER_VIRTUALS_RELEASE AUDIO_STREAM_VIRTUALS_RELEASE VIDEO_STREAM_VIRTUALS_RELEASE",
    }
    categories = {marker: group for group, markers in groups.items() for marker in markers.split()}
    rows = []
    for probe in probes:
        for index, (cs, kt) in enumerate(zip_longest(probe["csharp_only_lines"], probe["kotlin_only_lines"])):
            marker = (cs or "").partition(" ")[0]
            group = categories.get(marker, "unknown") if marker and marker == (kt or "").partition(" ")[0] else "unknown"
            if marker == "ACCESSOR_META_LIST" and group == "reflection":
                # Older captures also differed in the value returned by Object.get.
                if re.findall(r"derived_get=\S+", cs) != re.findall(r"derived_get=\S+", kt):
                    group = "call_result"
            row = dict(scene=probe["scene"], group=group, csharp=cs, kotlin=kt)
            if "different_rows" in probe:
                row["trace_row"] = probe["different_rows"][index]
            rows.append(row)
    return rows


def check_shared_report(report, observed_errors):
    """Enforce identical per-language diagnostics for full CI and focused runs."""
    probes = report["probes"]
    differences = shared_deltas(probes)
    contracts = Path(__file__).with_name("shared_scene_diagnostics.json")
    expected = json.loads(contracts.read_text())
    changed = sorted(key for key in expected.keys() | observed_errors.keys()
                     if observed_errors.get(key) != expected.get(key))
    report.update(differences=differences, diagnostics=observed_errors,
                  diagnostics_match=not changed, diagnostic_mismatches=changed,
                  diagnostics_sha256=sha256(contracts))
    return (not changed and report["kotlin_runtime"]["deployed_matches_build"]
            and [p["scene"] for p in probes] == [row[0] for row in PROBES]
            and all(p["comparison_passed"] and p["kotlin_passed"] and p["csharp_passed"] for p in probes)
            and all(row["group"] != "unknown" for row in differences))


def main():
    global LOGS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mono-archive", type=Path, default=ZIP,
                        help="local copy of the official Godot .NET archive")
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--only-shared", action="store_true",
                        help="rerun shared scenes and classify trace differences without replacing the full report")
    subset.add_argument("--only-editor-import-math", action="store_true",
                        help="run only the shared import and scene post-import math comparisons")
    subset.add_argument("--only-editor-export-options", action="store_true",
                        help="run only the shared export preset and plugin option comparisons")
    subset.add_argument("--only-property-snapshots", action="store_true",
                        help="run only typed Object metadata and Inspector clipboard comparisons")
    subset.add_argument("--only-animation-values", action="store_true",
                        help="run only Animation VALUE track reads and typed snapshot writes")
    subset.add_argument("--only-option-metadata", action="store_true",
                        help="run only OptionButton resource and typed metadata comparisons")
    subset.add_argument("--only-render-text-widths", action="store_true",
                        help="run only the shared render scene data and shaped text comparisons")
    subset.add_argument("--only-xr-interface-extension", action="store_true",
                        help="run only the shared XR interface extension comparison")
    subset.add_argument("--only-sprite-blank-frames", action="store_true",
                        help="run only SpriteFrames and AnimatedTexture blank-slot comparisons")
    subset.add_argument("--only-ui-item-icons", action="store_true",
                        help="run only UI item icons and masked inline images")
    subset.add_argument("--only-packed-integral-arguments", action="store_true",
                        help="run only packed mesh surfaces and generated packed integral input comparisons")
    subset.add_argument("--only-native-widths", action="store_true",
                        help="run only the generated scalar integer and floating-point width comparisons")
    args = parser.parse_args()
    if args.only_shared:
        LOGS = LOGS / "shared-scenes"
    full_reference = not (args.only_shared or args.only_editor_import_math or args.only_editor_export_options
                          or args.only_property_snapshots or args.only_animation_values or args.only_option_metadata
                          or args.only_render_text_widths or args.only_xr_interface_extension
                          or args.only_sprite_blank_frames or args.only_ui_item_icons
                          or args.only_packed_integral_arguments or args.only_native_widths)
    archive = args.mono_archive.resolve()
    LOGS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    report = {"trace_contracts_sha256": sha256(TRACE_PATH), "work": str(WORK), "base_commit": head.stdout.strip() if head.returncode == 0 else None,
              "tools_lock_sha256": sha256(ROOT / "tools.lock.json"), "passed": False}
    if full_reference:
        save_report(report)
    report["provenance"] = provenance(archive)
    binary, report["editor"] = unpack(archive, report["provenance"])
    sdk = subprocess.check_output([str(DOTNET), "--version"], text=True).strip()
    report["dotnet_sdk"] = {"path": str(DOTNET), "version": sdk}
    project, report["driver_copies"] = prepare_project(binary)
    env = dotnet_env()
    steps = report["steps"] = []
    code, out, secs = run([str(DOTNET), "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
                          LOGS / "csharp-reference-build.log", cwd=project, env=env)
    assembly = project / ".godot" / "mono" / "temp" / "bin" / "Debug" / "CSharpReference.dll"
    steps.append({"step": "dotnet build -c Debug", "exit": code, "seconds": secs,
                  "assembly_sha256": sha256(assembly) if assembly.exists() else None,
                  "warnings": len(re.findall(r": warning ", out)), "errors": len(re.findall(r": error ", out))})
    restored = sorted(p.name for p in (WORK / "nuget-packages").iterdir()) if (WORK / "nuget-packages").exists() else []
    report["nuget_restored_from_editor_nupkgs"] = restored
    if code != 0:
        if full_reference:
            save_report(report)
        raise SystemExit(f"dotnet build failed (exit {code}); see {LOGS / 'csharp-reference-build.log'}")
    # A fresh headless editor needs time for deferred work before exiting the first import.
    code, _, secs = run([str(binary), "--headless", "--disable-crash-handler", "--path", str(project), "--import", "--quit-after", "120"],
                         LOGS / "csharp-reference-import.log", env=env, timeout=600)
    steps.append({"step": "godot --headless --import --quit-after 120", "exit": code, "seconds": secs})
    if full_reference:
        save_report(report)
    if code != 0:
        raise SystemExit(f"Godot .NET import failed (exit {code}); see csharp-reference-import.log")
    sys.path.insert(0, str(ROOT))
    import dev  # the Kotlin side, exactly as dev.py check runs it
    if args.only_shared:
        dev.LOGS = LOGS
    starting_hashes = kotlin_runtime_hashes(dev)
    report["kotlin_runtime"] = {
        "engine_version": subprocess.check_output([str(dev.ENGINE), "--headless", "--version"], text=True).strip(),
        "begin": starting_hashes,
        "deployed_matches_build": starting_hashes["deployed_library_sha256"] == starting_hashes["built_library_sha256"],
    }

    def finish_runtime_report():
        try:
            ending_hashes = kotlin_runtime_hashes(dev)
        except OSError as error:
            report["kotlin_runtime"]["read_error"] = str(error)
            ending_hashes = None
        stable = starting_hashes == ending_hashes
        report["kotlin_runtime"].update(end=ending_hashes, unchanged=stable)
        report["passed"] = report["passed"] and stable

    if args.only_editor_import_math:
        file_import = compare_editor_import_math_options(binary, project, env, dev)
        scene_import = compare_scene_format_import_options(binary, project, env, dev)
        companion_import = compare_editor_companion_import(binary, project, env, dev)
        scene_post_import = compare_scene_post_import_options(binary, project, env, dev)
        advanced_scene = compare_advanced_scene_options(binary, project, env, dev)
        report.update(editor_import_math_options=file_import, scene_format_import_options=scene_import,
                      editor_companion_import=companion_import, scene_post_import_options=scene_post_import,
                      advanced_scene_options=advanced_scene,
                      passed=all(case["passed"] for case in (file_import, scene_import, companion_import,
                                                            scene_post_import, advanced_scene)))
        finish_runtime_report()
        target = LOGS / "csharp-reference-editor-import-math.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_EDITOR_IMPORT_MATH {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_editor_export_options:
        preset = compare_export_preset_options(binary, project, env, dev)
        plugin = compare_editor_export_plugin_options(binary, project, env, dev)
        report.update(export_preset_options=preset, editor_export_plugin_options=plugin,
                      passed=preset["passed"] and plugin["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-editor-export-options.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_EDITOR_EXPORT_OPTIONS {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_property_snapshots:
        clipboard = compare_inspector_clipboard(binary, project, env, dev)
        metadata = compare_typed_metadata(binary, project, env, dev)
        report.update(inspector_clipboard=clipboard, typed_metadata=metadata,
                      passed=clipboard["passed"] and metadata["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-property-snapshots.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_PROPERTY_SNAPSHOTS {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_animation_values:
        old_keys = compare_animation_track_values(binary, project, env, dev)
        snapshots = compare_animation_value_snapshots(binary, project, env, dev)
        report.update(animation_track_values=old_keys, animation_value_snapshots=snapshots,
                      passed=old_keys["passed"] and snapshots["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-animation-values.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_ANIMATION_VALUES {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_option_metadata:
        resources = compare_option_button_resources(binary, project, env, dev)
        snapshots = compare_option_metadata_snapshots(binary, project, env, dev)
        report.update(option_button_resources=resources, option_metadata_snapshots=snapshots,
                      passed=resources["passed"] and snapshots["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-option-metadata.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_OPTION_METADATA {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_render_text_widths:
        widths = compare_render_text_extension_widths(binary, project, env, dev)
        report.update(render_text_extension_widths=widths, passed=widths["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-render-text-widths.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_RENDER_TEXT_WIDTHS {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_xr_interface_extension:
        xr = compare_xr_interface_extension(binary, project, env, dev)
        report.update(xr_interface_extension=xr, passed=xr["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-xr-interface-extension.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_XR_INTERFACE_EXTENSION {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_sprite_blank_frames:
        frames = compare_sprite_blank_frames(binary, project, env, dev)
        report.update(sprite_blank_frames=frames, passed=frames["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-sprite-blank-frames.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_SPRITE_BLANK_FRAMES {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_ui_item_icons:
        icons = compare_ui_item_icon_clear(binary, project, env, dev)
        report.update(ui_item_icon_clear=icons, passed=icons["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-ui-item-icon-clear.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_UI_ITEM_ICONS {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_packed_integral_arguments:
        packed = compare_packed_mesh_surfaces(binary, project, env, dev)
        report.update(packed_mesh_surfaces=packed, passed=packed["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-packed-integral-arguments.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_PACKED_INTEGRAL_ARGUMENTS {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    if args.only_native_widths:
        widths = compare_native_integer_widths(binary, project, env, dev)
        report.update(native_integer_widths=widths, passed=widths["passed"])
        finish_runtime_report()
        target = LOGS / "csharp-reference-native-widths.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"CSHARP_NATIVE_WIDTHS {'passed' if report['passed'] else 'FAILED'} -> {target}")
        return 0 if report["passed"] else 1
    probes = []
    observed_errors = {}
    for scene, kotlin_log, prefix, quit_after in PROBES:
        cs_log = LOGS / f"csharp-reference-{scene}.log"
        debugger = scene in DEBUGGER_SCENES
        debug_args = ["--debug"] if debugger else []
        cs_code, cs_out, cs_secs = run([str(binary), "--headless", *debug_args, "--path", str(project),
                                        "--quit-after", str(quit_after), f"res://scene/{scene}.tscn"],
                                       cs_log, env=env, timeout=300)
        kotlin_error = None
        kt_log = LOGS / f"{kotlin_log}.log"
        kt_log.unlink(missing_ok=True)
        try:
            dev.run_scene(scene, kotlin_log, expected=f"{prefix.rstrip('_')}_RESULT failures=0",
                          quit_after=quit_after, debugger=debugger)
        except Exception as error:  # recorded, not hidden: the comparison still reads the log the run left
            kotlin_error = str(error)
        kt_out = kt_log.read_text() if kt_log.is_file() else ""
        cs_lines, kt_lines = prefixed(cs_out, prefix), prefixed(kt_out, prefix)
        expected_result = f"{prefix.rstrip('_')}_RESULT failures=0"
        cs_results = [line for line in cs_lines if line.startswith(f"{prefix.rstrip('_')}_RESULT ")]
        kt_results = [line for line in kt_lines if line.startswith(f"{prefix.rstrip('_')}_RESULT ")]
        result_line = cs_results[0] if len(cs_results) == 1 else None
        trace_results_passed = (cs_results == [expected_result] and kt_results == [expected_result]
                                and cs_lines[-1:] == [expected_result] and kt_lines[-1:] == [expected_result])
        pairs = list(zip_longest(cs_lines, kt_lines))
        same = [cs for cs, kt in pairs if cs == kt]
        only_cs = [cs for cs, kt in pairs if cs is not None and cs != kt]
        only_kt = [kt for cs, kt in pairs if kt is not None and cs != kt]
        engine_errors = [l for l in cs_out.splitlines() if l.startswith(("ERROR:", "SCRIPT ERROR:", "USER ERROR:"))]
        for language, output in (("csharp", cs_out), ("kotlin", kt_out)):
            diagnostics = [line for line in output.splitlines()
                           if line.startswith(("ERROR:", "SCRIPT ERROR:", "USER ERROR:"))]
            if diagnostics:
                observed_errors[scene + "/" + language] = diagnostics
        mismatch = unexpected_trace_difference(scene, cs_lines, kt_lines)
        comparison_passed = mismatch is None and trace_results_passed
        if debugger or scene in {"mixer_post_process_probe", "window_minimum_probe",
                                 "skeleton_modifier_reference_probe", "skeleton_modification_2d_reference_probe",
                                 "label_bidi_reference_probe"}:
            comparison_passed = comparison_passed and not dev.engine_diagnostic_lines(cs_out)
        if scene in REFERENCE_LIFECYCLES:
            release, callback_marker = REFERENCE_LIFECYCLES[scene]
            release_marker = f"{release} immediate="
            release_cs = [line for line in cs_lines if line.startswith(release_marker)]
            release_kt = [line for line in kt_lines if line.startswith(release_marker)]
            comparison_passed = (comparison_passed and cs_lines.count(callback_marker) == 1
                                 and release_kt == [release_marker + "true"]
                                 and release_cs in ([release_marker + "true"], [release_marker + "false"])
                                 and not dev.engine_diagnostic_lines(cs_out))
        probes.append({"scene": scene, "comparison_passed": comparison_passed, "unexpected_trace_difference": mismatch,
                       "trace_results_passed": trace_results_passed, "csharp_result_lines": cs_results,
                       "kotlin_result_lines": kt_results,
                       "csharp_exit": cs_code, "csharp_seconds": cs_secs, "csharp_result": result_line,
                       "csharp_passed": cs_code == 0 and cs_results == [expected_result] and cs_lines[-1:] == [expected_result],
                       "kotlin_error": kotlin_error, "kotlin_passed": kotlin_error is None,
                       "different_rows": [i for i, (cs, kt) in enumerate(pairs, 1) if cs != kt],
                       "same_lines": same, "csharp_only_lines": only_cs, "kotlin_only_lines": only_kt,
                       "csharp_engine_error_lines": engine_errors, "csharp_log": str(cs_log.relative_to(ROOT))})
    report["probes"] = probes
    shared_passed = check_shared_report(report, observed_errors)
    if report["diagnostic_mismatches"]:
        print("Unexpected shared diagnostics:", report["diagnostic_mismatches"])
    if args.only_shared:
        differences = report["differences"]
        report["passed"] = shared_passed
        finish_runtime_report()
        target = LOGS / "report.json"
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(f"SHARED_SCENES passed={report['passed']} scenes={len(probes)} differences={len(differences)}")
        return 0 if report["passed"] else 1
    mixed_report = compare_mixed_debugger(binary, project, env, dev)
    report["mixed_debugger"] = mixed_report
    print(f"mixed_debugger: {'passed' if mixed_report['passed'] else 'FAILED'}")
    importer_report = compare_editor_import(binary, project, env, dev)
    report["editor_import"] = importer_report
    print(f"editor_import: {'passed' if importer_report['passed'] else 'FAILED'}")
    postimport_report = compare_editor_postimport(binary, project, env, dev)
    report["editor_scene_postimport"] = postimport_report
    print(f"editor_scene_postimport: {'passed' if postimport_report['passed'] else 'FAILED'}")
    dependency_report = compare_dependency_rename(binary, project, env, dev)
    report["editor_dependency_rename"] = dependency_report
    print(f"editor_dependency_rename: {'passed' if dependency_report['passed'] else 'FAILED'}")
    uid_report = compare_resource_uid(binary, project, env, dev)
    report["editor_resource_uid"] = uid_report
    print(f"editor_resource_uid: {'passed' if uid_report['passed'] else 'FAILED'}")
    picker_report = compare_editor_resource_picker(binary, project, env, dev)
    report["editor_resource_picker"] = picker_report
    print(f"editor_resource_picker: {'passed' if picker_report['passed'] else 'FAILED'}")
    gltf_report = compare_gltf_supported_extensions(binary, project, env, dev)
    report["gltf_supported_extensions"] = gltf_report
    print(f"gltf_supported_extensions: {'passed' if gltf_report['passed'] else 'FAILED'}")
    export_customization_report = compare_export_customization(archive, env, dev)
    report["editor_export_customization"] = export_customization_report
    print(f"editor_export_customization: {'passed' if export_customization_report['passed'] else 'FAILED'}")
    layout_minimum_size_report = compare_layout_minimum_size(binary, project, env, dev)
    report["layout_minimum_size_domain"] = layout_minimum_size_report
    print(f"layout_minimum_size_domain: {'passed' if layout_minimum_size_report['passed'] else 'FAILED'}")
    stylebox_report = compare_stylebox_draw_rect(binary, project, env, dev)
    report["stylebox_draw_rect"] = stylebox_report
    print(f"stylebox_draw_rect: {'passed' if stylebox_report['passed'] else 'FAILED'}")
    gltf_image_report = compare_gltf_image_decoder(binary, project, env, dev)
    report["gltf_image_decoder"] = gltf_image_report
    print(f"gltf_image_decoder: {'passed' if gltf_image_report['passed'] else 'FAILED'}")
    gltf_image_export_report = compare_gltf_image_export(binary, project, env, dev)
    report["gltf_image_export"] = gltf_image_export_report
    print(f"gltf_image_export: {'passed' if gltf_image_export_report['passed'] else 'FAILED'}")
    game_control_tooltip_report = compare_game_control_tooltip(binary, project, env, dev)
    report["game_control_tooltip"] = game_control_tooltip_report
    print(f"game_control_tooltip: {'passed' if game_control_tooltip_report['passed'] else 'FAILED'}")
    gltf_node_injection_report = compare_gltf_node_injection(binary, project, env, dev)
    report["gltf_node_injection"] = gltf_node_injection_report
    print(f"gltf_node_injection: {'passed' if gltf_node_injection_report['passed'] else 'FAILED'}")
    gltf_export_settings_report = compare_gltf_export_settings(binary, project, env, dev)
    report["gltf_export_settings"] = gltf_export_settings_report
    print(f"gltf_export_settings: {'passed' if gltf_export_settings_report['passed'] else 'FAILED'}")
    gltf_export_conversion_report = compare_gltf_export_conversion(binary, project, env, dev)
    report["gltf_export_conversion"] = gltf_export_conversion_report
    print(f"gltf_export_conversion: {'passed' if gltf_export_conversion_report['passed'] else 'FAILED'}")
    gltf_import_policy_report = compare_gltf_import_policy(binary, project, env, dev)
    report["gltf_import_policy"] = gltf_import_policy_report
    print(f"gltf_import_policy: {'passed' if gltf_import_policy_report['passed'] else 'FAILED'}")
    gltf_scene_node_report = compare_gltf_scene_node(binary, project, env, dev)
    report["gltf_scene_node"] = gltf_scene_node_report
    print(f"gltf_scene_node: {'passed' if gltf_scene_node_report['passed'] else 'FAILED'}")
    gltf_document_extras_report = compare_gltf_document_extras(binary, project, env, dev)
    report["gltf_document_extras"] = gltf_document_extras_report
    print(f"gltf_document_extras: {'passed' if gltf_document_extras_report['passed'] else 'FAILED'}")
    gltf_export_report = compare_gltf_node_export(binary, project, env, dev)
    report["gltf_node_export"] = gltf_export_report
    print(f"gltf_node_export: {'passed' if gltf_export_report['passed'] else 'FAILED'}")
    gltf_index_dictionaries_report = compare_gltf_index_dictionaries(binary, project, env, dev)
    report["gltf_index_dictionaries"] = gltf_index_dictionaries_report
    print(f"gltf_index_dictionaries: {'passed' if gltf_index_dictionaries_report['passed'] else 'FAILED'}")
    meshlibrary_null_slots_report = compare_meshlibrary_null_slots(binary, project, env, dev)
    report["meshlibrary_null_slots"] = meshlibrary_null_slots_report
    print(f"meshlibrary_null_slots: {'passed' if meshlibrary_null_slots_report['passed'] else 'FAILED'}")
    surface_material_slots_report = compare_surface_material_slots(binary, project, env, dev)
    report["surface_material_slots"] = surface_material_slots_report
    print(f"surface_material_slots: {'passed' if surface_material_slots_report['passed'] else 'FAILED'}")
    tile_resource_slots_report = compare_tile_resource_slots(binary, project, env, dev)
    report["tile_resource_slots"] = tile_resource_slots_report
    print(f"tile_resource_slots: {'passed' if tile_resource_slots_report['passed'] else 'FAILED'}")
    stream_slot_clear_report = compare_stream_slot_clear(binary, project, env, dev)
    report["stream_slot_clear"] = stream_slot_clear_report
    print(f"stream_slot_clear: {'passed' if stream_slot_clear_report['passed'] else 'FAILED'}")
    render_texture_clear_report = compare_render_texture_clear(binary, project, env, dev)
    report["render_texture_clear"] = render_texture_clear_report
    print(f"render_texture_clear: {'passed' if render_texture_clear_report['passed'] else 'FAILED'}")
    gridmap_shape_write_report = compare_gridmap_shape_write(binary, project, env, dev)
    report["gridmap_shape_write"] = gridmap_shape_write_report
    print(f"gridmap_shape_write: {'passed' if gridmap_shape_write_report['passed'] else 'FAILED'}")
    animation_method_keys_report = compare_animation_method_keys(binary, project, env, dev)
    report["animation_method_keys"] = animation_method_keys_report
    print(f"animation_method_keys: {'passed' if animation_method_keys_report['passed'] else 'FAILED'}")
    csg_mesh_ownership_report = compare_csg_mesh_ownership(binary, project, env, dev)
    report["csg_mesh_ownership"] = csg_mesh_ownership_report
    print(f"csg_mesh_ownership: {'passed' if csg_mesh_ownership_report['passed'] else 'FAILED'}")
    nav_indexed_source_report = compare_nav_indexed_source(binary, project, env, dev)
    report["nav_indexed_source"] = nav_indexed_source_report
    print(f"nav_indexed_source: {'passed' if nav_indexed_source_report['passed'] else 'FAILED'}")
    builder_material_clear_report = compare_builder_material_clear(binary, project, env, dev)
    report["builder_material_clear"] = builder_material_clear_report
    print(f"builder_material_clear: {'passed' if builder_material_clear_report['passed'] else 'FAILED'}")
    ui_item_icon_clear_report = compare_ui_item_icon_clear(binary, project, env, dev)
    report["ui_item_icon_clear"] = ui_item_icon_clear_report
    print(f"ui_item_icon_clear: {'passed' if ui_item_icon_clear_report['passed'] else 'FAILED'}")
    sprite_blank_frames_report = compare_sprite_blank_frames(binary, project, env, dev)
    report["sprite_blank_frames"] = sprite_blank_frames_report
    print(f"sprite_blank_frames: {'passed' if sprite_blank_frames_report['passed'] else 'FAILED'}")
    method_key_snapshots_report = compare_method_key_snapshots(binary, project, env, dev)
    report["method_key_snapshots"] = method_key_snapshots_report
    print(f"method_key_snapshots: {'passed' if method_key_snapshots_report['passed'] else 'FAILED'}")
    physics_shape_data_report = compare_physics_shape_data(binary, project, env, dev)
    report["physics_shape_data"] = physics_shape_data_report
    print(f"physics_shape_data: {'passed' if physics_shape_data_report['passed'] else 'FAILED'}")
    packed_morph_transfer_report = compare_packed_morph_transfer(binary, project, env, dev)
    report["packed_morph_transfer"] = packed_morph_transfer_report
    print(f"packed_morph_transfer: {'passed' if packed_morph_transfer_report['passed'] else 'FAILED'}")
    meshdata_metadata_report = compare_meshdata_metadata(binary, project, env, dev)
    report["meshdata_metadata"] = meshdata_metadata_report
    print(f"meshdata_metadata: {'passed' if meshdata_metadata_report['passed'] else 'FAILED'}")
    skeleton_damping_curves_report = compare_skeleton_damping_curves(binary, project, env, dev)
    report["skeleton_damping_curves"] = skeleton_damping_curves_report
    print(f"skeleton_damping_curves: {'passed' if skeleton_damping_curves_report['passed'] else 'FAILED'}")
    option_button_resources_report = compare_option_button_resources(binary, project, env, dev)
    report["option_button_resources"] = option_button_resources_report
    option_metadata_snapshots_report = compare_option_metadata_snapshots(binary, project, env, dev)
    report["option_metadata_snapshots"] = option_metadata_snapshots_report
    print(f"option_metadata_snapshots: {'passed' if option_metadata_snapshots_report['passed'] else 'FAILED'}")
    print(f"option_button_resources: {'passed' if option_button_resources_report['passed'] else 'FAILED'}")
    codeedit_gutter_resources_report = compare_codeedit_gutter_resources(binary, project, env, dev)
    report["codeedit_gutter_resources"] = codeedit_gutter_resources_report
    print(f"codeedit_gutter_resources: {'passed' if codeedit_gutter_resources_report['passed'] else 'FAILED'}")
    graph_port_resources_report = compare_graph_port_resources(binary, project, env, dev)
    report["graph_port_resources"] = graph_port_resources_report
    print(f"graph_port_resources: {'passed' if graph_port_resources_report['passed'] else 'FAILED'}")
    tab_null_icons_report = compare_tab_null_icons(binary, project, env, dev)
    report["tab_null_icons"] = tab_null_icons_report
    print(f"tab_null_icons: {'passed' if tab_null_icons_report['passed'] else 'FAILED'}")
    randomizer_null_streams_report = compare_randomizer_null_streams(binary, project, env, dev)
    report["randomizer_null_streams"] = randomizer_null_streams_report
    print(f"randomizer_null_streams: {'passed' if randomizer_null_streams_report['passed'] else 'FAILED'}")
    packed_mesh_surfaces_report = compare_packed_mesh_surfaces(binary, project, env, dev)
    report["packed_mesh_surfaces"] = packed_mesh_surfaces_report
    print(f"packed_mesh_surfaces: {'passed' if packed_mesh_surfaces_report['passed'] else 'FAILED'}")
    triangle_mesh_hits_report = compare_triangle_mesh_hits(binary, project, env, dev)
    report["triangle_mesh_hits"] = triangle_mesh_hits_report
    print(f"triangle_mesh_hits: {'passed' if triangle_mesh_hits_report['passed'] else 'FAILED'}")
    text_span_features_report = compare_text_span_features(binary, project, env, dev)
    report["text_span_features"] = text_span_features_report
    print(f"text_span_features: {'passed' if text_span_features_report['passed'] else 'FAILED'}")
    gltf_animation_pointer_report = compare_gltf_animation_pointer(binary, project, env, dev)
    report["gltf_animation_pointer"] = gltf_animation_pointer_report
    print(f"gltf_animation_pointer: {'passed' if gltf_animation_pointer_report['passed'] else 'FAILED'}")
    astar3d_report = compare_astar3d(binary, project, env, dev)
    report["astar3d"] = astar3d_report
    print(f"astar3d: {'passed' if astar3d_report['passed'] else 'FAILED'}")
    astar2d_routes_report = compare_astar2d_routes(binary, project, env, dev)
    report["astar2d_routes"] = astar2d_routes_report
    print(f"astar2d_routes: {'passed' if astar2d_routes_report['passed'] else 'FAILED'}")
    export_device_options_report = compare_export_device_options(binary, project, env, dev)
    report["export_device_options"] = export_device_options_report
    print(f"export_device_options: {'passed' if export_device_options_report['passed'] else 'FAILED'}")
    export_preset_options_report = compare_export_preset_options(binary, project, env, dev)
    report["export_preset_options"] = export_preset_options_report
    print(f"export_preset_options: {'passed' if export_preset_options_report['passed'] else 'FAILED'}")
    graph_ports_report = compare_graph_ports(binary, project, env, dev)
    report["graph_ports"] = graph_ports_report
    print(f"graph_ports: {'passed' if graph_ports_report['passed'] else 'FAILED'}")
    graph_draw_report = compare_graph_node_draw(binary, project, env, dev)
    report["graph_node_draw"] = graph_draw_report
    print(f"graph_node_draw: {'passed' if graph_draw_report['passed'] else 'FAILED'}")
    unsigned_double_rows_report = compare_unsigned_double_rows(binary, project, env, dev)
    report["unsigned_double_rows"] = unsigned_double_rows_report
    print(f"unsigned_double_rows: {'passed' if unsigned_double_rows_report['passed'] else 'FAILED'}")
    float32_rows_report = compare_float32_rows(binary, project, env, dev)
    report["float32_rows"] = float32_rows_report
    print(f"float32_rows: {'passed' if float32_rows_report['passed'] else 'FAILED'}")
    projected_obstructions_report = compare_projected_obstructions(binary, project, env, dev)
    report["projected_obstructions"] = projected_obstructions_report
    print(f"projected_obstructions: {'passed' if projected_obstructions_report['passed'] else 'FAILED'}")
    projected_obstructions_3d_report = compare_projected_obstructions(binary, project, env, dev, three_dimensional=True)
    report["projected_obstructions_3d"] = projected_obstructions_3d_report
    print(f"projected_obstructions_3d: {'passed' if projected_obstructions_3d_report['passed'] else 'FAILED'}")
    node_child_options_report = compare_node_child_options(binary, project, env, dev)
    report["node_child_options"] = node_child_options_report
    print(f"node_child_options: {'passed' if node_child_options_report['passed'] else 'FAILED'}")
    navigation_path_snapshots_report = compare_navigation_path_snapshots(binary, project, env, dev)
    report["navigation_path_snapshots"] = navigation_path_snapshots_report
    print(f"navigation_path_snapshots: {'passed' if navigation_path_snapshots_report['passed'] else 'FAILED'}")
    outline_rows_report = compare_outline_rows(binary, project, env, dev)
    report["outline_rows"] = outline_rows_report
    animation_track_values_report = compare_animation_track_values(binary, project, env, dev)
    report["animation_track_values"] = animation_track_values_report
    print(f"animation_track_values: {'passed' if animation_track_values_report['passed'] else 'FAILED'}")
    animation_value_snapshots_report = compare_animation_value_snapshots(binary, project, env, dev)
    report["animation_value_snapshots"] = animation_value_snapshots_report
    print(f"animation_value_snapshots: {'passed' if animation_value_snapshots_report['passed'] else 'FAILED'}")
    callable_result_value_report = compare_callable_result_value(binary, project, env, dev)
    report["callable_result_value"] = callable_result_value_report
    print(f"callable_result_value: {'passed' if callable_result_value_report['passed'] else 'FAILED'}")
    owned_metadata_report = compare_owned_metadata(binary, project, env, dev)
    report["owned_metadata"] = owned_metadata_report
    print(f"owned_metadata: {'passed' if owned_metadata_report['passed'] else 'FAILED'}")
    typed_metadata_report = compare_typed_metadata(binary, project, env, dev)
    report["typed_metadata"] = typed_metadata_report
    print(f"typed_metadata: {'passed' if typed_metadata_report['passed'] else 'FAILED'}")
    stream_packet_variants_report = compare_stream_packet_variants(binary, project, env, dev)
    report["stream_packet_variants"] = stream_packet_variants_report
    print(f"stream_packet_variants: {'passed' if stream_packet_variants_report['passed'] else 'FAILED'}")
    file_integral_keys_report = compare_file_integral_keys(binary, project, env, dev)
    report["file_integral_keys"] = file_integral_keys_report
    print(f"file_integral_keys: {'passed' if file_integral_keys_report['passed'] else 'FAILED'}")
    file_name_path_keys_report = compare_file_name_path_keys(binary, project, env, dev)
    report["file_name_path_keys"] = file_name_path_keys_report
    print(f"file_name_path_keys: {'passed' if file_name_path_keys_report['passed'] else 'FAILED'}")
    file_dictionary_types_report = compare_file_dictionary_types(binary, project, env, dev)
    report["file_dictionary_types"] = file_dictionary_types_report
    dictionary_identity_report = compare_reference_script(
        "file-dictionary-identity", "DICTIONARY_VALUE_IDENTITY ", [
            "DICTIONARY_VALUE_IDENTITY borrowed=true retained=true distinct=true nil=true owned=true released=true fixture_removed=true",
        ], binary, project, env, dev)
    report["file_dictionary_identity"] = dictionary_identity_report
    print(f"file_dictionary_identity: {'passed' if dictionary_identity_report['passed'] else 'FAILED'}")
    numeric_values_report = compare_reference_script(
        "file-dictionary-numeric-values", "DICTIONARY_NUMERIC_VALUES ", [
            "DICTIONARY_NUMERIC_VALUES nested_array=true string_like=true packed_width=true packed_types=true packed_vectors=true zeros=true nan=true width=true math=true distinct=true fixture_removed=true",
        ], binary, project, env, dev)
    report["file_dictionary_numeric_values"] = numeric_values_report
    print(f"file_dictionary_numeric_values: {'passed' if numeric_values_report['passed'] else 'FAILED'}")
    mixed_values_report = compare_reference_script(
        "file-dictionary-mixed-values", "DICTIONARY_MIXED_VALUES ", [
            "DICTIONARY_MIXED_VALUES direct=true order=true array=true nested=true strict=true nan=true missing=true fixture_removed=true",
        ], binary, project, env, dev)
    report["file_dictionary_mixed_values"] = mixed_values_report
    print(f"file_dictionary_mixed_values: {'passed' if mixed_values_report['passed'] else 'FAILED'}")
    print(f"file_dictionary_types: {'passed' if file_dictionary_types_report['passed'] else 'FAILED'}")
    file_dictionary_keys_report = compare_file_dictionary_keys(binary, project, env, dev)
    report["file_dictionary_keys"] = file_dictionary_keys_report
    print(f"file_dictionary_keys: {'passed' if file_dictionary_keys_report['passed'] else 'FAILED'}")
    packed_file_variants_report = compare_packed_file_variants(binary, project, env, dev)
    report["packed_file_variants"] = packed_file_variants_report
    print(f"packed_file_variants: {'passed' if packed_file_variants_report['passed'] else 'FAILED'}")
    visual_shader_port_types_report = compare_visual_shader_port_types(binary, project, env, dev)
    report["visual_shader_port_types"] = visual_shader_port_types_report
    print(f"visual_shader_port_types: {'passed' if visual_shader_port_types_report['passed'] else 'FAILED'}")
    visual_shader_hooks_report = compare_visual_shader_hooks(binary, project, env, dev)
    report["visual_shader_hooks"] = visual_shader_hooks_report
    print(f"visual_shader_hooks: {'passed' if visual_shader_hooks_report['passed'] else 'FAILED'}")
    visual_shader_code_report = compare_visual_shader_code(binary, project, env, dev)
    report["visual_shader_code"] = visual_shader_code_report
    print(f"visual_shader_code: {'passed' if visual_shader_code_report['passed'] else 'FAILED'}")
    named_2d_paths_report = compare_named_2d_paths(binary, project, env, dev)
    report["named_2d_paths"] = named_2d_paths_report
    print(f"named_2d_paths: {'passed' if named_2d_paths_report['passed'] else 'FAILED'}")
    named_mesh_indices_report = compare_named_mesh_indices(binary, project, env, dev)
    report["named_mesh_indices"] = named_mesh_indices_report
    print(f"named_mesh_indices: {'passed' if named_mesh_indices_report['passed'] else 'FAILED'}")
    named_mesh_tangents_report = compare_named_mesh_tangents(binary, project, env, dev)
    report["named_mesh_tangents"] = named_mesh_tangents_report
    print(f"named_mesh_tangents: {'passed' if named_mesh_tangents_report['passed'] else 'FAILED'}")
    named_astar_routes_report = compare_named_astar_routes(binary, project, env, dev)
    report["named_astar_routes"] = named_astar_routes_report
    print(f"named_astar_routes: {'passed' if named_astar_routes_report['passed'] else 'FAILED'}")
    named_translation_rows_report = compare_named_translation_rows(binary, project, env, dev)
    report["named_translation_rows"] = named_translation_rows_report
    print(f"named_translation_rows: {'passed' if named_translation_rows_report['passed'] else 'FAILED'}")
    named_animation_samples_report = compare_named_animation_samples(binary, project, env, dev)
    report["named_animation_samples"] = named_animation_samples_report
    print(f"named_animation_samples: {'passed' if named_animation_samples_report['passed'] else 'FAILED'}")
    print(f"outline_rows: {'passed' if outline_rows_report['passed'] else 'FAILED'}")
    packed_byte_rows_report = compare_packed_byte_rows(binary, project, env, dev)
    report["packed_byte_rows"] = packed_byte_rows_report
    print(f"packed_byte_rows: {'passed' if packed_byte_rows_report['passed'] else 'FAILED'}")
    ulong_rows_report = compare_ulong_rows(binary, project, env, dev)
    report["ulong_rows"] = ulong_rows_report
    print(f"ulong_rows: {'passed' if ulong_rows_report['passed'] else 'FAILED'}")
    nullable_ulong_rows_report = compare_nullable_ulong_rows(binary, project, env, dev)
    report["nullable_ulong_rows"] = nullable_ulong_rows_report
    print(f"nullable_ulong_rows: {'passed' if nullable_ulong_rows_report['passed'] else 'FAILED'}")
    ulong_key_rows_report = compare_ulong_key_rows(binary, project, env, dev)
    report["ulong_key_rows"] = ulong_key_rows_report
    print(f"ulong_key_rows: {'passed' if ulong_key_rows_report['passed'] else 'FAILED'}")
    int32_rows_report = compare_int32_rows(binary, project, env, dev)
    report["int32_rows"] = int32_rows_report
    print(f"int32_rows: {'passed' if int32_rows_report['passed'] else 'FAILED'}")
    unsigned_boolean_rows_report = compare_unsigned_boolean_rows(binary, project, env, dev)
    report["unsigned_boolean_rows"] = unsigned_boolean_rows_report
    print(f"unsigned_boolean_rows: {'passed' if unsigned_boolean_rows_report['passed'] else 'FAILED'}")
    unsigned_string_rows_report = compare_unsigned_string_rows(binary, project, env, dev)
    report["unsigned_string_rows"] = unsigned_string_rows_report
    print(f"unsigned_string_rows: {'passed' if unsigned_string_rows_report['passed'] else 'FAILED'}")
    unsigned_integral_rows_report = compare_unsigned_integral_rows(binary, project, env, dev)
    report["unsigned_integral_rows"] = unsigned_integral_rows_report
    print(f"unsigned_integral_rows: {'passed' if unsigned_integral_rows_report['passed'] else 'FAILED'}")
    unsigned_narrow_rows_report = compare_unsigned_narrow_rows(binary, project, env, dev)
    report["unsigned_narrow_rows"] = unsigned_narrow_rows_report
    print(f"unsigned_narrow_rows: {'passed' if unsigned_narrow_rows_report['passed'] else 'FAILED'}")
    unsigned_enum_rows_report = compare_unsigned_enum_rows(binary, project, env, dev)
    report["unsigned_enum_rows"] = unsigned_enum_rows_report
    print(f"unsigned_enum_rows: {'passed' if unsigned_enum_rows_report['passed'] else 'FAILED'}")
    keyed_ulong_rows_report = compare_keyed_ulong_rows(binary, project, env, dev)
    report["keyed_ulong_rows"] = keyed_ulong_rows_report
    print(f"keyed_ulong_rows: {'passed' if keyed_ulong_rows_report['passed'] else 'FAILED'}")
    tile_runtime_report = compare_tile_runtime(binary, project, env, dev)
    report["tile_runtime"] = tile_runtime_report
    print(f"tile_runtime: {'passed' if tile_runtime_report['passed'] else 'FAILED'}")
    wav_import_report = compare_wav_import(binary, project, env, dev)
    report["wav_import"] = wav_import_report
    print(f"wav_import: {'passed' if wav_import_report['passed'] else 'FAILED'}")
    audio_playlist_metadata_report = compare_audio_playlist_metadata(binary, project, env, dev)
    report["audio_playlist_metadata"] = audio_playlist_metadata_report
    print(f"audio_playlist_metadata: {'passed' if audio_playlist_metadata_report['passed'] else 'FAILED'}")
    mesh_blend_shapes_report = compare_mesh_blend_shapes(binary, project, env, dev)
    report["mesh_blend_shapes"] = mesh_blend_shapes_report
    print(f"mesh_blend_shapes: {'passed' if mesh_blend_shapes_report['passed'] else 'FAILED'}")
    text_layout_policy_report = compare_text_layout_policy(binary, project, env, dev)
    report["text_layout_policy"] = text_layout_policy_report
    print(f"text_layout_policy: {'passed' if text_layout_policy_report['passed'] else 'FAILED'}")
    font_rasterization_policy_report = compare_font_rasterization_policy(binary, project, env, dev)
    report["font_rasterization_policy"] = font_rasterization_policy_report
    print(f"font_rasterization_policy: {'passed' if font_rasterization_policy_report['passed'] else 'FAILED'}")
    font_metrics_text_server_report = compare_font_metrics_text_server(binary, project, env, dev)
    report["font_metrics_text_server"] = font_metrics_text_server_report
    print(f"font_metrics_text_server: {'passed' if font_metrics_text_server_report['passed'] else 'FAILED'}")
    locale_text_server_report = compare_locale_text_server(binary, project, env, dev)
    report["locale_text_server"] = locale_text_server_report
    print(f"locale_text_server: {'passed' if locale_text_server_report['passed'] else 'FAILED'}")
    rendering_widths_report = compare_rendering_integer_widths(binary, project, env, dev)
    report["rendering_integer_widths"] = rendering_widths_report
    print(f"rendering_integer_widths: {'passed' if rendering_widths_report['passed'] else 'FAILED'}")
    native_widths_report = compare_native_integer_widths(binary, project, env, dev)
    report["native_integer_widths"] = native_widths_report
    print(f"native_integer_widths: {'passed' if native_widths_report['passed'] else 'FAILED'}")
    handwritten_widths_report = compare_handwritten_integer_widths(binary, project, env, dev)
    report["handwritten_integer_widths"] = handwritten_widths_report
    print(f"handwritten_integer_widths: {'passed' if handwritten_widths_report['passed'] else 'FAILED'}")
    camera_report = compare_camera_feed(binary, project, env, dev)
    report["camera_feed"] = camera_report
    print(f"camera_feed: {'passed' if camera_report['passed'] else 'FAILED'}")
    image_format_loader_report = compare_image_format_loader(binary, project, env, dev)
    report["image_format_loader"] = image_format_loader_report
    print(f"image_format_loader: {'passed' if image_format_loader_report['passed'] else 'FAILED'}")
    physics_shape_snapshots_report = compare_physics_shape_snapshots(binary, project, env, dev)
    report["physics_shape_snapshots"] = physics_shape_snapshots_report
    physics_ray_snapshots_report = compare_physics_ray_snapshots(binary, project, env, dev)
    report["physics_ray_snapshots"] = physics_ray_snapshots_report
    physics_motion_snapshots_report = compare_physics_motion_snapshots(binary, project, env, dev)
    report["physics_motion_snapshots"] = physics_motion_snapshots_report
    print(f"physics_motion_snapshots: {'passed' if physics_motion_snapshots_report['passed'] else 'FAILED'}")
    physics_contact_snapshots_report = compare_physics_contact_snapshots(binary, project, env, dev)
    report["physics_contact_snapshots"] = physics_contact_snapshots_report
    print(f"physics_contact_snapshots: {'passed' if physics_contact_snapshots_report['passed'] else 'FAILED'}")
    physics_body_motion_snapshots_report = compare_physics_body_motion_snapshots(binary, project, env, dev)
    report["physics_body_motion_snapshots"] = physics_body_motion_snapshots_report
    print(f"physics_body_motion_snapshots: {'passed' if physics_body_motion_snapshots_report['passed'] else 'FAILED'}")
    print(f"physics_ray_snapshots: {'passed' if physics_ray_snapshots_report['passed'] else 'FAILED'}")
    print(f"physics_shape_snapshots: {'passed' if physics_shape_snapshots_report['passed'] else 'FAILED'}")
    rpc_payload_report = compare_rpc_payload(binary, project, env, dev)
    report["rpc_payload"] = rpc_payload_report
    multiplayer_command_errors_report = compare_multiplayer_command_errors(binary, project, env, dev)
    report["multiplayer_command_errors"] = multiplayer_command_errors_report
    print(f"multiplayer_command_errors: {'passed' if multiplayer_command_errors_report['passed'] else 'FAILED'}")
    callback_ids_report = compare_multiplayer_callback_ids(binary, project, env, dev)
    report["multiplayer_callback_ids"] = callback_ids_report
    print(f"multiplayer_callback_ids: {'passed' if callback_ids_report['passed'] else 'FAILED'}")
    print(f"rpc_payload: {'passed' if rpc_payload_report['passed'] else 'FAILED'}")
    admission_report = compare_multiplayer_admission(binary, project, env, dev)
    report["multiplayer_admission"] = admission_report
    web_rtc_channel_report = compare_web_rtc_channel_widths(binary, project, env, dev)
    report["webrtc_channel_widths"] = web_rtc_channel_report
    xr_status_widths_report = compare_xr_status_widths(binary, project, env, dev)
    report["xr_status_widths"] = xr_status_widths_report
    print(f"xr_status_widths: {'passed' if xr_status_widths_report['passed'] else 'FAILED'}")
    saver_errors_report = compare_resource_saver_errors(binary, project, env, dev)
    report["resource_saver_errors"] = saver_errors_report
    print(f"resource_saver_errors: {'passed' if saver_errors_report['passed'] else 'FAILED'}")
    webrtc_mesh_report = verify_webrtc_mesh_reference(binary, env)
    report["webrtc_mesh"] = webrtc_mesh_report
    print(f"webrtc_mesh: {'passed' if webrtc_mesh_report['passed'] else 'FAILED'}")
    scene_state_snapshot_report = verify_scene_state_snapshot_reference(binary, env)
    report["scene_state_snapshots"] = scene_state_snapshot_report
    print(f"scene_state_snapshots: {'passed' if scene_state_snapshot_report['passed'] else 'FAILED'}")
    web_rtc_peer_commands_report = compare_web_rtc_peer_commands(binary, project, env, dev)
    report["webrtc_peer_commands"] = web_rtc_peer_commands_report
    print(f"webrtc_peer_commands: {'passed' if web_rtc_peer_commands_report['passed'] else 'FAILED'}")
    web_rtc_peer_report = compare_web_rtc_peer_widths(binary, project, env, dev)
    report["webrtc_peer_widths"] = web_rtc_peer_report
    print(f"webrtc_peer_widths: {'passed' if web_rtc_peer_report['passed'] else 'FAILED'}")
    peer_extension_report = compare_stream_packet_extension_widths(binary, project, env, dev)
    report["stream_packet_extension_widths"] = peer_extension_report
    render_text_widths_report = compare_render_text_extension_widths(binary, project, env, dev)
    report["render_text_extension_widths"] = render_text_widths_report
    direct_body_widths_report = compare_direct_body_extension_widths(binary, project, env, dev)
    report["direct_body_extension_widths"] = direct_body_widths_report
    cursor_layer_widths_report = compare_cursor_layer_extension_widths(binary, project, env, dev)
    report["cursor_layer_extension_widths"] = cursor_layer_widths_report
    print(f"cursor_layer_extension_widths: {'passed' if cursor_layer_widths_report['passed'] else 'FAILED'}")
    print(f"direct_body_extension_widths: {'passed' if direct_body_widths_report['passed'] else 'FAILED'}")
    print(f"render_text_extension_widths: {'passed' if render_text_widths_report['passed'] else 'FAILED'}")
    print(f"stream_packet_extension_widths: {'passed' if peer_extension_report['passed'] else 'FAILED'}")
    print(f"webrtc_channel_widths: {'passed' if web_rtc_channel_report['passed'] else 'FAILED'}")
    print(f"multiplayer_admission: {'passed' if admission_report['passed'] else 'FAILED'}")
    name_keyed_groups_report = compare_name_keyed_groups(binary, project, env, dev)
    report["name_keyed_integer_groups"] = name_keyed_groups_report
    print(f"name_keyed_integer_groups: {'passed' if name_keyed_groups_report['passed'] else 'FAILED'}")
    weight_profiles_report = compare_named_weight_profiles(binary, project, env, dev)
    report["named_weight_profiles"] = weight_profiles_report
    print(f"named_weight_profiles: {'passed' if weight_profiles_report['passed'] else 'FAILED'}")
    nested_map_report = compare_nested_int64_map(binary, project, env, dev)
    report["nested_int64_map"] = nested_map_report
    print(f"nested_int64_map: {'passed' if nested_map_report['passed'] else 'FAILED'}")
    material_report = compare_material_properties(binary, project, env, dev)
    report["material_properties"] = material_report
    print(f"material_properties: {'passed' if material_report['passed'] else 'FAILED'}")
    volume_report = compare_texture_volume(binary, project, env, dev)
    report["texture_volume"] = volume_report
    print(f"texture_volume: {'passed' if volume_report['passed'] else 'FAILED'}")
    texture_formats_report = compare_texture_format_widths(binary, project, env, dev)
    report["texture_formats"] = texture_formats_report
    print(f"texture_formats: {'passed' if texture_formats_report['passed'] else 'FAILED'}")
    dimensions_report = compare_texture_callback_dimensions(binary, project, env, dev)
    report["texture_callback_dimensions"] = dimensions_report
    print(f"texture_callback_dimensions: {'passed' if dimensions_report['passed'] else 'FAILED'}")
    profile_report = compare_editor_build_profile(binary, project, env, dev)
    report["editor_build_profile"] = profile_report
    print(f"editor_build_profile: {'passed' if profile_report['passed'] else 'FAILED'}")
    translation_report = compare_editor_translation(binary, project, env, dev)
    report["editor_translation"] = translation_report
    print(f"editor_translation: {'passed' if translation_report['passed'] else 'FAILED'}")
    converter_report = compare_editor_converter(binary, project, env, dev)
    report["editor_resource_converter"] = converter_report
    print(f"editor_resource_converter: {'passed' if converter_report['passed'] else 'FAILED'}")
    advanced_scene_options_report = compare_advanced_scene_options(binary, project, env, dev)
    report["advanced_scene_options"] = advanced_scene_options_report
    print(f"advanced_scene_options: {'passed' if advanced_scene_options_report['passed'] else 'FAILED'}")
    scene_post_import_options_report = compare_scene_post_import_options(binary, project, env, dev)
    report["scene_post_import_options"] = scene_post_import_options_report
    print(f"scene_post_import_options: {'passed' if scene_post_import_options_report['passed'] else 'FAILED'}")
    scene_subresources_report = compare_editor_scene_subresources(binary, project, env, dev)
    report["editor_scene_subresources"] = scene_subresources_report
    print(f"editor_scene_subresources: {'passed' if scene_subresources_report['passed'] else 'FAILED'}")
    export_plugin_options_report = compare_editor_export_plugin_options(binary, project, env, dev)
    report["editor_export_plugin_options"] = export_plugin_options_report
    editor_export_files_report = compare_editor_export_files(binary, project, env, dev)
    report["editor_export_files"] = editor_export_files_report
    editor_export_archives_report = compare_editor_export_archives(binary, project, env, dev)
    report["editor_export_archives"] = editor_export_archives_report
    print(f"editor_export_archives: {'passed' if editor_export_archives_report['passed'] else 'FAILED'}")
    print(f"editor_export_files: {'passed' if editor_export_files_report['passed'] else 'FAILED'}")
    print(f"editor_export_plugin_options: {'passed' if export_plugin_options_report['passed'] else 'FAILED'}")
    inspector_authoring_report = compare_editor_inspector_authoring(binary, project, env, dev)
    report["editor_inspector_authoring"] = inspector_authoring_report
    inspector_property_batch_report = compare_inspector_property_batch(binary, project, env, dev)
    report["inspector_property_batch"] = inspector_property_batch_report
    inspector_clipboard_report = compare_inspector_clipboard(binary, project, env, dev)
    report["inspector_clipboard"] = inspector_clipboard_report
    print(f"inspector_clipboard: {'passed' if inspector_clipboard_report['passed'] else 'FAILED'}")
    inspector_undo_redo_hook_report = compare_inspector_undo_redo_hook(binary, project, env, dev)
    report["inspector_undo_redo_hook"] = inspector_undo_redo_hook_report
    print(f"inspector_undo_redo_hook: {'passed' if inspector_undo_redo_hook_report['passed'] else 'FAILED'}")
    print(f"inspector_property_batch: {'passed' if inspector_property_batch_report['passed'] else 'FAILED'}")
    print(f"editor_inspector_authoring: {'passed' if inspector_authoring_report['passed'] else 'FAILED'}")
    editor_script_report = compare_editor_script(binary, project, env, dev)
    report["editor_script"] = editor_script_report
    print(f"editor_script: {'passed' if editor_script_report['passed'] else 'FAILED'}")
    editor_main_screen_report = compare_editor_main_screen(binary, project, env, dev)
    report["editor_main_screen"] = editor_main_screen_report
    print(f"editor_main_screen: {'passed' if editor_main_screen_report['passed'] else 'FAILED'}")
    editor_inspection_report = compare_editor_inspection(binary, project, env, dev)
    report["editor_inspection"] = editor_inspection_report
    print(f"editor_inspection: {'passed' if editor_inspection_report['passed'] else 'FAILED'}")
    editor_owned_dock_report = compare_editor_owned_dock(binary, project, env, dev)
    report["editor_owned_dock"] = editor_owned_dock_report
    editor_dock_relocation_report = compare_editor_dock_relocation(binary, project, env, dev)
    report["editor_dock_relocation"] = editor_dock_relocation_report
    print(f"editor_dock_relocation: {'passed' if editor_dock_relocation_report['passed'] else 'FAILED'}")
    print(f"editor_owned_dock: {'passed' if editor_owned_dock_report['passed'] else 'FAILED'}")
    layout_report = compare_editor_layout(binary, project, env, dev)
    report["editor_layout"] = layout_report
    print(f"editor_layout: {'passed' if layout_report['passed'] else 'FAILED'}")

    editor_play_report = compare_editor_play(binary, project, env, dev)
    report["editor_play"] = editor_play_report
    print(f"editor_play: {'passed' if editor_play_report['passed'] else 'FAILED'}")
    scene_state_report = compare_editor_scene_state(binary, project, env, dev)
    report["editor_scene_state"] = scene_state_report
    print(f"editor_scene_state: {'passed' if scene_state_report['passed'] else 'FAILED'}")
    breakpoint_panel_report = compare_editor_breakpoint_panel(binary, project, env, dev)
    report["editor_breakpoint_panel"] = breakpoint_panel_report
    print(f"editor_breakpoint_panel: {'passed' if breakpoint_panel_report['passed'] else 'FAILED'}")
    size_flags_report = compare_editor_size_flags(binary, project, env, dev)
    report["editor_container_size_flags"] = size_flags_report
    print(f"editor_container_size_flags: {'passed' if size_flags_report['passed'] else 'FAILED'}")
    caption_report = compare_editor_animation_caption(binary, project, env, dev)
    report["editor_animation_caption"] = caption_report
    print(f"editor_animation_caption: {'passed' if caption_report['passed'] else 'FAILED'}")
    csharp_source_refresh_report = verify_csharp_source_refresh(binary, dev.PROJECT / 'addons/godot-kotlin', env)
    report["csharp_source_refresh"] = csharp_source_refresh_report
    print(f"csharp_source_refresh: {'passed' if csharp_source_refresh_report['passed'] else 'FAILED'}")
    csharp_pull_rebuild_report = verify_csharp_pull_rebuild(binary, dev.PROJECT / 'addons/godot-kotlin', env)
    report["csharp_pull_rebuild"] = csharp_pull_rebuild_report
    print(f"csharp_pull_rebuild: {'passed' if csharp_pull_rebuild_report['passed'] else 'FAILED'}")
    editor_report = compare_editor_warnings(binary, project, env, dev)
    report["editor_configuration_warning"] = editor_report
    print(f"editor_configuration_warning: {'passed' if editor_report['passed'] else 'FAILED'}")
    preview_registration_report = compare_editor_preview_registration(binary, project, env, dev)
    report["preview_registration"] = preview_registration_report
    print(f"preview_registration: {'passed' if preview_registration_report['passed'] else 'FAILED'}")
    extension_report = compare_animation_node_extension(binary, project, env, dev)
    report["animation_node_extension"] = extension_report
    print(f"animation_node_extension: {'passed' if extension_report['passed'] else 'FAILED'}")
    xr_report = compare_xr_interface_extension(binary, project, env, dev)
    report["xr_interface_extension"] = xr_report
    print(f"xr_interface_extension: {'passed' if xr_report['passed'] else 'FAILED'}")
    loader_packing_report = compare_loader_packing(binary, project, env, dev)
    report["loader_packing"] = loader_packing_report
    print(f"loader_packing: {'passed' if loader_packing_report['passed'] else 'FAILED'}")
    xr_suggestions_report = compare_xr_suggestions(binary, project, env, dev)
    report["xr_suggestions"] = xr_suggestions_report
    print(f"xr_suggestions: {'passed' if xr_suggestions_report['passed'] else 'FAILED'}")
    audio_parameters_report = compare_audio_player_parameters(binary, project, env, dev)
    report["audio_player_parameters"] = audio_parameters_report
    print(f"audio_player_parameters: {'passed' if audio_parameters_report['passed'] else 'FAILED'}")
    video_worker_pause_report = compare_video_worker_pause(binary, project, env, dev)
    report["video_worker_pause"] = video_worker_pause_report
    print(f"video_worker_pause: {'passed' if video_worker_pause_report['passed'] else 'FAILED'}")
    video_audio_report = compare_video_playback_audio(binary, project, env, dev)
    report["video_playback_audio"] = video_audio_report
    print(f"video_playback_audio: {'passed' if video_audio_report['passed'] else 'FAILED'}")
    unicode_metadata_report = compare_reference_script(
        "unicode-script-metadata", "UNICODE_METADATA ", [
            "UNICODE_METADATA names=true property=true method=true signal_identity=true emissions=true release=true",
        ], binary, project, env, dev)
    report["unicode_script_metadata"] = unicode_metadata_report
    print(f"unicode_script_metadata: {'passed' if unicode_metadata_report['passed'] else 'FAILED'}")
    named_packed_resources_report = compare_named_packed_resources(binary, project, env, dev)
    report["named_packed_resources"] = named_packed_resources_report
    print(f"named_packed_resources: {'passed' if named_packed_resources_report['passed'] else 'FAILED'}")
    named_integral_groups_report = compare_named_integral_groups(binary, project, env, dev)
    report["named_integral_groups"] = named_integral_groups_report
    print(f"named_integral_groups: {'passed' if named_integral_groups_report['passed'] else 'FAILED'}")
    named_grouped_paths_report = compare_named_grouped_paths(binary, project, env, dev)
    report["named_grouped_paths"] = named_grouped_paths_report
    print(f"named_grouped_paths: {'passed' if named_grouped_paths_report['passed'] else 'FAILED'}")
    grouped_inspector_report = compare_grouped_paths_inspector(binary, project, env, dev)
    report["grouped_paths_inspector"] = grouped_inspector_report
    print(f"grouped_paths_inspector: {'passed' if grouped_inspector_report['passed'] else 'FAILED'}")
    grouped_palettes_report = compare_grouped_palettes(binary, project, env, dev)
    report["grouped_palettes"] = grouped_palettes_report
    print(f"grouped_palettes: {'passed' if grouped_palettes_report['passed'] else 'FAILED'}")
    grouped_geometry_report = compare_grouped_geometry(binary, project, env, dev)
    report["grouped_geometry"] = grouped_geometry_report
    print(f"grouped_geometry: {'passed' if grouped_geometry_report['passed'] else 'FAILED'}")
    editor_highlighter_factory_report = compare_editor_highlighter_factory(binary, project, env, dev)
    report["editor_highlighter_factory"] = editor_highlighter_factory_report
    print(f"editor_highlighter_factory: {'passed' if editor_highlighter_factory_report['passed'] else 'FAILED'}")
    editor_workspace_state_report = compare_editor_workspace_state(binary, project, env, dev)
    report["editor_workspace_state"] = editor_workspace_state_report
    print(f"editor_workspace_state: {'passed' if editor_workspace_state_report['passed'] else 'FAILED'}")
    editor_dock_layout_report = compare_editor_dock_layout(binary, project, env, dev)
    report["editor_dock_layout"] = editor_dock_layout_report
    print(f"editor_dock_layout: {'passed' if editor_dock_layout_report['passed'] else 'FAILED'}")
    typed_editor_import_report = compare_typed_editor_import(binary, project, env, dev)
    report["typed_editor_import"] = typed_editor_import_report
    print(f"typed_editor_import: {'passed' if typed_editor_import_report['passed'] else 'FAILED'}")
    editor_import_math_report = compare_editor_import_math_options(binary, project, env, dev)
    report["editor_import_math_options"] = editor_import_math_report
    print(f"editor_import_math_options: {'passed' if editor_import_math_report['passed'] else 'FAILED'}")
    scene_format_import_report = compare_scene_format_import_options(binary, project, env, dev)
    report["scene_format_import_options"] = scene_format_import_report
    print(f"scene_format_import_options: {'passed' if scene_format_import_report['passed'] else 'FAILED'}")
    companion_import_report = compare_editor_companion_import(binary, project, env, dev)
    report["editor_companion_import"] = companion_import_report
    print(f"editor_companion_import: {'passed' if companion_import_report['passed'] else 'FAILED'}")
    shape_cast_snapshots_report = compare_shape_cast_snapshots(binary, project, env, dev)
    report["shape_cast_snapshots"] = shape_cast_snapshots_report
    print(f"shape_cast_snapshots: {'passed' if shape_cast_snapshots_report['passed'] else 'FAILED'}")
    tile_map_region_snapshots_report = compare_tile_map_region_snapshots(binary, project, env, dev)
    report["tile_map_region_snapshots"] = tile_map_region_snapshots_report
    print(f"tile_map_region_snapshots: {'passed' if tile_map_region_snapshots_report['passed'] else 'FAILED'}")
    input_action_bindings_report = compare_input_action_bindings(binary, project, env, dev)
    report["input_action_bindings"] = input_action_bindings_report
    print(f"input_action_bindings: {'passed' if input_action_bindings_report['passed'] else 'FAILED'}")
    graph_connection_snapshots_report = compare_graph_connection_snapshots(binary, project, env, dev)
    report["graph_connection_snapshots"] = graph_connection_snapshots_report
    print(f"graph_connection_snapshots: {'passed' if graph_connection_snapshots_report['passed'] else 'FAILED'}")
    astar_grid_snapshots_report = compare_astar_grid_snapshots(binary, project, env, dev)
    report["astar_grid_snapshots"] = astar_grid_snapshots_report
    print(f"astar_grid_snapshots: {'passed' if astar_grid_snapshots_report['passed'] else 'FAILED'}")
    ogg_packet_pages_report = compare_ogg_packet_pages(binary, project, env, dev)
    report["ogg_packet_pages"] = ogg_packet_pages_report
    print(f"ogg_packet_pages: {'passed' if ogg_packet_pages_report['passed'] else 'FAILED'}")
    indexed_resource_rows_report = compare_indexed_resource_rows(binary, project, env, dev)
    report["indexed_resource_rows"] = indexed_resource_rows_report
    print(f"indexed_resource_rows: {'passed' if indexed_resource_rows_report['passed'] else 'FAILED'}")
    native_resource_rows_report = compare_native_resource_rows(binary, project, env, dev)
    report["native_resource_rows"] = native_resource_rows_report
    print(f"native_resource_rows: {'passed' if native_resource_rows_report['passed'] else 'FAILED'}")
    native_resource_groups_report = compare_native_resource_groups(binary, project, env, dev)
    report["native_resource_groups"] = native_resource_groups_report
    print(f"native_resource_groups: {'passed' if native_resource_groups_report['passed'] else 'FAILED'}")
    native_resource_maps_report = compare_native_resource_maps(binary, project, env, dev)
    report["native_resource_maps"] = native_resource_maps_report
    print(f"native_resource_maps: {'passed' if native_resource_maps_report['passed'] else 'FAILED'}")
    named_animation_libraries_report = compare_named_animation_libraries(binary, project, env, dev)
    report["named_animation_libraries"] = named_animation_libraries_report
    print(f"named_animation_libraries: {'passed' if named_animation_libraries_report['passed'] else 'FAILED'}")
    path_keyed_sprite_textures_report = compare_path_keyed_sprite_textures(binary, project, env, dev)
    report["path_keyed_sprite_textures"] = path_keyed_sprite_textures_report
    print(f"path_keyed_sprite_textures: {'passed' if path_keyed_sprite_textures_report['passed'] else 'FAILED'}")
    path_keyed_material_overrides_report = compare_path_keyed_material_overrides(binary, project, env, dev)
    report["path_keyed_material_overrides"] = path_keyed_material_overrides_report
    print(f"path_keyed_material_overrides: {'passed' if path_keyed_material_overrides_report['passed'] else 'FAILED'}")
    path_keyed_navigation_tiles_report = compare_path_keyed_navigation_tiles(binary, project, env, dev)
    report["path_keyed_navigation_tiles"] = path_keyed_navigation_tiles_report
    print(f"path_keyed_navigation_tiles: {'passed' if path_keyed_navigation_tiles_report['passed'] else 'FAILED'}")
    path_keyed_packed_polygons_report = compare_path_keyed_packed_polygons(binary, project, env, dev)
    report["path_keyed_packed_polygons"] = path_keyed_packed_polygons_report
    print(f"path_keyed_packed_polygons: {'passed' if path_keyed_packed_polygons_report['passed'] else 'FAILED'}")
    named_flat_packed_strings_report = compare_named_flat_packed_strings(binary, project, env, dev)
    report["named_flat_packed_strings"] = named_flat_packed_strings_report
    print(f"named_flat_packed_strings: {'passed' if named_flat_packed_strings_report['passed'] else 'FAILED'}")
    named_flat_packed_floats_report = compare_named_flat_packed_floats(binary, project, env, dev)
    report["named_flat_packed_floats"] = named_flat_packed_floats_report
    print(f"named_flat_packed_floats: {'passed' if named_flat_packed_floats_report['passed'] else 'FAILED'}")
    named_flat_packed_integrals_report = compare_named_flat_packed_integrals(binary, project, env, dev)
    report["named_flat_packed_integrals"] = named_flat_packed_integrals_report
    print(f"named_flat_packed_integrals: {'passed' if named_flat_packed_integrals_report['passed'] else 'FAILED'}")
    named_flat_packed_math_report = compare_named_flat_packed_math(binary, project, env, dev)
    report["named_flat_packed_math"] = named_flat_packed_math_report
    print(f"named_flat_packed_math: {'passed' if named_flat_packed_math_report['passed'] else 'FAILED'}")
    grouped_geometry_inspector_report = compare_grouped_geometry_inspector(binary, project, env, dev)
    report["grouped_geometry_inspector"] = grouped_geometry_inspector_report
    print(f"grouped_geometry_inspector: {'passed' if grouped_geometry_inspector_report['passed'] else 'FAILED'}")
    grouped_animation_samples_report = compare_grouped_animation_samples(binary, project, env, dev)
    report["grouped_animation_samples"] = grouped_animation_samples_report
    print(f"grouped_animation_samples: {'passed' if grouped_animation_samples_report['passed'] else 'FAILED'}")
    grouped_animation_inspector_report = compare_grouped_animation_inspector(binary, project, env, dev)
    report["grouped_animation_inspector"] = grouped_animation_inspector_report
    print(f"grouped_animation_inspector: {'passed' if grouped_animation_inspector_report['passed'] else 'FAILED'}")
    grouped_integer_rows_report = compare_grouped_integer_rows(binary, project, env, dev)
    report["grouped_integer_rows"] = grouped_integer_rows_report
    print(f"grouped_integer_rows: {'passed' if grouped_integer_rows_report['passed'] else 'FAILED'}")
    grouped_translation_rows_report = compare_grouped_translation_rows(binary, project, env, dev)
    report["grouped_translation_rows"] = grouped_translation_rows_report
    print(f"grouped_translation_rows: {'passed' if grouped_translation_rows_report['passed'] else 'FAILED'}")
    grouped_binary_chunks_report = compare_grouped_binary_chunks(binary, project, env, dev)
    report["grouped_binary_chunks"] = grouped_binary_chunks_report
    print(f"grouped_binary_chunks: {'passed' if grouped_binary_chunks_report['passed'] else 'FAILED'}")
    report["passed"] = weight_profiles_report["passed"] and grouped_binary_chunks_report["passed"] and grouped_translation_rows_report["passed"] and grouped_integer_rows_report["passed"] and grouped_animation_inspector_report["passed"] and grouped_animation_samples_report["passed"] and native_resource_maps_report["passed"] and named_animation_libraries_report["passed"] and path_keyed_sprite_textures_report["passed"] and path_keyed_material_overrides_report["passed"] and path_keyed_navigation_tiles_report["passed"] and path_keyed_packed_polygons_report["passed"] and named_flat_packed_strings_report["passed"] and named_flat_packed_floats_report["passed"] and named_flat_packed_integrals_report["passed"] and named_flat_packed_math_report["passed"] and grouped_geometry_inspector_report["passed"] and grouped_geometry_report["passed"] and grouped_palettes_report["passed"] and grouped_inspector_report["passed"] and named_grouped_paths_report["passed"] and named_integral_groups_report["passed"] and named_packed_resources_report["passed"] and audio_parameters_report["passed"] and video_worker_pause_report["passed"] and video_audio_report["passed"] and unicode_metadata_report["passed"] and xr_report["passed"] and loader_packing_report["passed"] and xr_suggestions_report["passed"] and extension_report["passed"] and preview_registration_report["passed"] and outline_rows_report["passed"] and visual_shader_code_report["passed"] and visual_shader_hooks_report["passed"] and visual_shader_port_types_report["passed"] and packed_file_variants_report["passed"] and file_dictionary_keys_report["passed"] and file_dictionary_types_report["passed"] and dictionary_identity_report["passed"] and numeric_values_report["passed"] and mixed_values_report["passed"] and file_name_path_keys_report["passed"] and file_integral_keys_report["passed"] and stream_packet_variants_report["passed"] and owned_metadata_report["passed"] and callable_result_value_report["passed"] and animation_track_values_report["passed"] and named_2d_paths_report["passed"] and named_mesh_indices_report["passed"] and named_mesh_tangents_report["passed"] and named_astar_routes_report["passed"] and named_translation_rows_report["passed"] and named_animation_samples_report["passed"] and projected_obstructions_report["passed"] and projected_obstructions_3d_report["passed"] and navigation_path_snapshots_report["passed"] and node_child_options_report["passed"] and packed_byte_rows_report["passed"] and ulong_rows_report["passed"] and ulong_key_rows_report["passed"] and nullable_ulong_rows_report["passed"] and int32_rows_report["passed"] and unsigned_boolean_rows_report["passed"] and unsigned_string_rows_report["passed"] and unsigned_integral_rows_report["passed"] and unsigned_narrow_rows_report["passed"] and unsigned_enum_rows_report["passed"] and keyed_ulong_rows_report["passed"] and float32_rows_report["passed"] and unsigned_double_rows_report["passed"] and tile_runtime_report["passed"] and audio_playlist_metadata_report["passed"] and wav_import_report["passed"] and text_layout_policy_report["passed"] and font_rasterization_policy_report["passed"] and font_metrics_text_server_report["passed"] and mesh_blend_shapes_report["passed"] and locale_text_server_report["passed"] and native_widths_report["passed"] and handwritten_widths_report["passed"] and rendering_widths_report["passed"] and camera_report["passed"] and image_format_loader_report["passed"] and admission_report["passed"] and web_rtc_channel_report["passed"] and web_rtc_peer_report["passed"] and webrtc_mesh_report["passed"] and web_rtc_peer_commands_report["passed"] and saver_errors_report["passed"] and xr_status_widths_report["passed"] and peer_extension_report["passed"] and render_text_widths_report["passed"] and direct_body_widths_report["passed"] and cursor_layer_widths_report["passed"] and rpc_payload_report["passed"] and multiplayer_command_errors_report["passed"] and callback_ids_report["passed"] and physics_shape_snapshots_report["passed"] and physics_ray_snapshots_report["passed"] and physics_motion_snapshots_report["passed"] and physics_contact_snapshots_report["passed"] and physics_body_motion_snapshots_report["passed"] and graph_draw_report["passed"] and graph_ports_report["passed"] and astar3d_report["passed"] and astar2d_routes_report["passed"] and export_device_options_report["passed"] and export_preset_options_report["passed"] and dependency_report["passed"] and uid_report["passed"] and picker_report["passed"] and gltf_report["passed"] and gltf_export_report["passed"] and gltf_document_extras_report["passed"] and gltf_animation_pointer_report["passed"] and gltf_image_report["passed"] and gltf_image_export_report["passed"] and game_control_tooltip_report["passed"] and gltf_scene_node_report["passed"] and gltf_import_policy_report["passed"] and gltf_export_settings_report["passed"] and gltf_export_conversion_report["passed"] and gltf_node_injection_report["passed"] and layout_minimum_size_report["passed"] and stylebox_report["passed"] and export_customization_report["passed"] and nested_map_report["passed"] and name_keyed_groups_report["passed"] and material_report["passed"] and volume_report["passed"] and dimensions_report["passed"] and texture_formats_report["passed"] and profile_report["passed"] and caption_report["passed"] and size_flags_report["passed"] and inspector_authoring_report["passed"] and breakpoint_panel_report["passed"] and scene_state_report["passed"] and editor_inspection_report["passed"] and editor_owned_dock_report["passed"] and editor_script_report["passed"] and editor_main_screen_report["passed"] and layout_report["passed"] and editor_play_report["passed"] and export_plugin_options_report["passed"] and advanced_scene_options_report["passed"] and scene_subresources_report["passed"] and converter_report["passed"] and translation_report["passed"] and postimport_report["passed"] and csharp_source_refresh_report["passed"] and editor_report["passed"] and mixed_report["passed"] and importer_report["passed"] and all(p["csharp_passed"] and p["kotlin_passed"] and p["comparison_passed"] for p in probes) and \
        all(s["exit"] == 0 for s in steps)
    report["passed"] = report["passed"] and native_resource_groups_report["passed"]
    report["passed"] = report["passed"] and native_resource_rows_report["passed"]
    report["passed"] = report["passed"] and indexed_resource_rows_report["passed"]
    report["passed"] = report["passed"] and ogg_packet_pages_report["passed"]
    report["passed"] = report["passed"] and astar_grid_snapshots_report["passed"]
    report["passed"] = report["passed"] and graph_connection_snapshots_report["passed"]
    report["passed"] = report["passed"] and input_action_bindings_report["passed"]
    report["passed"] = report["passed"] and tile_map_region_snapshots_report["passed"]
    report["passed"] = report["passed"] and shape_cast_snapshots_report["passed"]
    report["passed"] = (report["passed"] and typed_editor_import_report["passed"]
                        and editor_import_math_report["passed"] and scene_format_import_report["passed"]
                        and companion_import_report["passed"] and scene_post_import_options_report["passed"])
    report["passed"] = report["passed"] and inspector_undo_redo_hook_report["passed"]
    report["passed"] = report["passed"] and inspector_property_batch_report["passed"]
    report["passed"] = report["passed"] and inspector_clipboard_report["passed"]
    report["passed"] = report["passed"] and typed_metadata_report["passed"]
    report["passed"] = (report["passed"] and animation_value_snapshots_report["passed"]
                        and option_metadata_snapshots_report["passed"])
    report["passed"] = report["passed"] and editor_dock_relocation_report["passed"]
    report["passed"] = report["passed"] and editor_export_files_report["passed"]
    report["passed"] = report["passed"] and editor_export_archives_report["passed"]
    report["passed"] = report["passed"] and editor_workspace_state_report["passed"]
    report["passed"] = report["passed"] and editor_highlighter_factory_report["passed"]
    report["passed"] = report["passed"] and editor_dock_layout_report["passed"]
    report["passed"] = report["passed"] and scene_state_snapshot_report["passed"]
    report["passed"] = report["passed"] and csharp_pull_rebuild_report["passed"]
    report["passed"] = report["passed"] and gltf_index_dictionaries_report["passed"]
    report["passed"] = report["passed"] and text_span_features_report["passed"]
    report["passed"] = report["passed"] and triangle_mesh_hits_report["passed"]
    report["passed"] = report["passed"] and meshlibrary_null_slots_report["passed"] and surface_material_slots_report["passed"] and tile_resource_slots_report["passed"] and stream_slot_clear_report["passed"] and render_texture_clear_report["passed"] and gridmap_shape_write_report["passed"] and animation_method_keys_report["passed"] and csg_mesh_ownership_report["passed"] and nav_indexed_source_report["passed"] and builder_material_clear_report["passed"] and ui_item_icon_clear_report["passed"] and sprite_blank_frames_report["passed"] and packed_mesh_surfaces_report["passed"] and randomizer_null_streams_report["passed"] and tab_null_icons_report["passed"] and graph_port_resources_report["passed"] and codeedit_gutter_resources_report["passed"] and option_button_resources_report["passed"] and skeleton_damping_curves_report["passed"] and meshdata_metadata_report["passed"] and packed_morph_transfer_report["passed"] and physics_shape_data_report["passed"] and method_key_snapshots_report["passed"]
    report["passed"] = report["passed"] and shared_passed
    finish_runtime_report()
    save_report(report)
    for p in probes:
        print(f"{p['scene']}: C# exit {p['csharp_exit']} {p['csharp_result']} | Kotlin {'passed' if p['kotlin_passed'] else p['kotlin_error']} | "
              f"same {len(p['same_lines'])}, C#-only {len(p['csharp_only_lines'])}, Kotlin-only {len(p['kotlin_only_lines'])}")
        if not p["comparison_passed"]:
            reason = (p["unexpected_trace_difference"] or
                      ("result must appear exactly once at the end of each trace"
                       if not p["trace_results_passed"] else "media lifecycle contract"))
            print(f"  Unexpected comparison outcome: {reason}")
    print("CSHARP_REFERENCE " + ("passed" if report["passed"] else "FAILED") + f" -> {LOGS / 'csharp-reference.json'}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
