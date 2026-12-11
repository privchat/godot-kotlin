// ---------------------------------------------------------------------------
// B4 — the engine API is read from the pinned JSON dump, never mirrored by hand.
//
// Matrix 1.1 says one source of truth. The honest first step is not a generator that writes new bindings, it
// is a check that the bindings already in this repository describe the same engine the dump describes: every
// `("Class", "method", <hash>)` triple in `src/nativeMain` is a claim about the pinned 4.8-beta2 build, and
// `verifyEngineApi` fails the build on the first claim the dump cannot match. `generateEngineApi` then emits
// what the dump says about the classes a game script reaches, restricted to the signature shapes the call
// boundary already carries, and writes a coverage report naming what was left out and why — a report, not a
// silent subset.
//
// Why a compat hash belongs in a build check: `method_bind` answers null when the hash does not match the
// engine's own `MethodBind::get_hash()`, so a stale number is a runtime "Missing Godot method X.y" raised from
// inside a script frame — the symptom surfaces far from the edit that caused it. The hash covers the
// signature only, which is why `is_inside_tree` and `is_node_ready` legitimately share one number in
// `NodeAccess.kt`; it is also why an engine signature change can silently re-point a hand-written number at a
// different method of the same shape. Only the dump can tell the two apart, and this task reads it.
//
// Input:  `godot-api/4.8-beta3/extension_api.json` (7.1 MB, committed, pinned by `apiVersion`).
// Output: `build/generated/godotApi/*.kt`, added to `nativeMain` by build.gradle.kts, and
//         `logs/development/api-coverage.json` — the report `desktop:api_probe` cross-checks against the
//         numbers the generated table carries into the binary (`godot.api.EngineApiStats`, printed as
//         `API_STATS` and compared with that file by `dev.py`).
//
// The report lists **every member one by one** (`classes[].members[]`: declaring class, the dump's own signature,
// `generated`/`coveredByProperty`/`skipped`, the named reason, and the Kotlin declaration a generated one got),
// and the counts beside it are a summary of that list rather than a second tally: [reconcile] re-derives each
// per-class number, each per-reason map and both grand totals from the members, and separately requires the set of
// Kotlin spellings the report lists to equal the set this build emitted — because four equal counts do not prove
// two surfaces are the same surface. [ApiManifest] is the same idea against the inputs: the SHA-256 of the dump's
// own member lines and of the emitted sources, the second one compiled into `EngineApiStats.MANIFEST` so a running
// product states which sources it was built from, and `dev.py verify-coverage` rebuilds both with its own reader.
//
// Parsing uses Groovy's `JsonSlurper`, which Gradle itself ships. This build runs `--offline` on a machine
// with no repository access, so adding a JSON dependency is not an option, and hand-rolling a parser for a
// 7 MB file is a bug farm. If Gradle ever drops Groovy from its classpath, `parseEngineApi` fails loudly at the
// `Class.forName` below rather than quietly falling back to a weaker read.
//
// What a generated member is allowed to look like, and why each rule is where it is:
//   * **The Variant path only.** `EngineCall` states the reason: the engine substitutes the defaults it declares
//     for arguments this side leaves off, and every argument is a Variant, so no builtin struct layout has to be
//     assumed. A `ptrcall` generator would have to encode `Vector2()` and `Color()` in Kotlin, which is matrix
//     1.4's work, not this one.
//   * **Only types the boundary already marshals**: `bool`, `int`, `float`, `String`, `StringName`, and an object
//     whose engine class has a wrapper in `godot.scripting` or in the generated set. `int` becomes `Long` and
//     `float` becomes `Double` because that is what a Godot Variant holds — the dump's `precision` field says
//     `single`, which changes `Vector2`'s width, not a float Variant's. The `meta` field (`int32`, `double`) is
//     what the ptrcall path would need; the Variant path does not read it, and the report does not pretend
//     otherwise.
//   * **Enums and bitfields cross as the engine's own INT, but only through a property.** The dump types
//     `Label.horizontal_alignment` as `int` while its accessor pair says `enum::HorizontalAlignment`: the
//     property is generated as `Long` and the two methods are not (reason `argument alignment: enum::…`). That is
//     a deliberate half-step — a property is the shape a game writes, and a named Kotlin enum per ClassDB enum is
//     matrix 1.12's work. `desktop:api_probe` is what earns the claim about an INT/enum round trip.
//   * **Builtin structs, `Variant`, `Array`, `Dictionary`, `Callable`, `RID` are skipped by name**, each one in
//     the report, each traceable to the matrix row that owns it (1.4, 1.10/1.11, 1.13).
//   * **Object answers are nullable.** The dump states no nullability for a return value or a property, so a
//     generated member answers `Node?` rather than inventing a promise the engine never made. A bad index on
//     `get_child` is refused by the engine as a call error, which this side reports as a failed call, not as null.
//   * **Object arguments follow the dump's own optionality**: a parameter with no default is a non-null wrapper,
//     one whose default is `null` is a nullable wrapper defaulting to null, and passing null writes a NIL Variant,
//     which is what Godot's `ERR_FAIL_NULL` guards read.
//   * **A reference counted answer is not generated.** `callGenerated` reads the returned Variant as an id and
//     destroys it, so a member whose type is `Resource`/`RefCounted`/`Object` would hand the script an id whose only
//     reference just died — `Resource.duplicate()` is the case that looks harmless and is not. A `Node` answer is
//     fine because a Variant holds no reference on a node. The reason is in the report; the ownership-carrying call
//     path is matrix 1.10/1.11's work, not this one's.
//   * **A name the receiver's own wrapper chain already uses is skipped, not shadowed.** `Node.name`, `Node.path`,
//     `Node2D.visible`, `RefCounted.referenceCount` are members of the receiver or of a class it extends, and Kotlin
//     resolves a member ahead of an extension — emitting both would leave two spellings of one thing, only one of
//     them ever reached. The set is harvested from the real wrapper sources at build time and scoped to that chain,
//     so `StringName.text` does not delete `Label.text` from the surface while `Node2D.rotation` still keeps
//     `rotation` off `CanvasItem`.
//   * **Static, virtual, vararg, editor-only and deprecated methods are skipped** with those reasons: a static has
//     no receiver (matrix 1.14's singletons), a virtual is an override rather than a call (1.15).
//   * **Engine defaults are transcribed when they are expressible** (`true`, `42`, `1.5`, `"hero"`) and the Kotlin
//     parameter becomes required when they are not (`Vector2()`, `&""`, `NodePath()`). A generated call always
//     passes every argument it was given, so an inexpressible default costs ergonomics and nothing else.
//
// One pass decides both halves: `buildModel` emits a member *and* records the reason for each member it refused, so
// the report cannot describe a different build than the one the code came out of. Generation is deterministic — no
// timestamps, sorted decisions, and the output directory is wiped first, so a class dropped from `apiClasses`
// cannot leave a stale wrapper behind.
// ---------------------------------------------------------------------------

import java.io.File
import java.lang.reflect.Method

val apiVersion = project.extra["godotApiVersion"] as String

/**
 * The dump is addressed *by* the version the binding is pinned to, so bumping [apiVersion] moves the file too and
 * a stale snapshot cannot be read as the current one.
 */
val apiDump = file("../godot-api/$apiVersion/extension_api.json").canonicalFile
val generatedApiDir = layout.buildDirectory.dir("generated/godotApi").get().asFile
val coverageReport = rootProject.file("../logs/development/api-coverage.json")

/**
 * The classes this batch generates for, base-first: a generated wrapper's ancestor has to appear earlier in this
 * list, or in [handWrittenWrappers]. A later batch widens it; the report is per class either way.
 */
val explicitApiClasses = listOf(
    "Object", "RefCounted", "Resource", "Node", "Node2D", "CanvasItem", "Control", "Label", "Timer",
    // P2-5 — same order as [generatedWrappers].
    "Texture", "Texture2D", "Font", "Material", "StyleBox", "Theme", "LabelSettings", "AudioStream", "InputEvent",
    "Tween", "Sprite2D", "Camera2D", "CollisionObject2D", "Area2D", "CanvasLayer", "AudioStreamPlayer",
    "AnimationMixer", "AnimationPlayer", "BaseButton", "Button",
    // P2-9 — singletons (emitted as Kotlin `object`s) and the next class set: the scene tree and windows, 3D's root
    // node, 2D physics bodies and shapes, the key event chain.
    "Engine", "OS", "Time", "Input", "InputMap", "ResourceLoader",
    "MainLoop", "SceneTree", "Viewport", "Window", "Node3D", "PhysicsBody2D", "StaticBody2D", "CharacterBody2D",
    "RigidBody2D", "CollisionShape2D", "Shape2D", "RectangleShape2D", "CircleShape2D", "KinematicCollision2D",
    "InputEventFromWindow", "InputEventWithModifiers", "InputEventKey",
    // P2-13 — what the item-70 game paths need from Kotlin: saving resources, instancing scenes, mouse input.
    "ResourceSaver", "PackedScene", "InputEventMouse", "InputEventMouseButton",
    // P2-16 — the 3D game path: visuals, camera and light, 3D physics bodies and shapes, a primitive mesh.
    "Mesh", "VisualInstance3D", "GeometryInstance3D", "MeshInstance3D", "Camera3D", "Light3D", "DirectionalLight3D",
    "CollisionObject3D", "PhysicsBody3D", "StaticBody3D", "CharacterBody3D", "Area3D", "CollisionShape3D",
    "Shape3D", "BoxShape3D", "PrimitiveMesh", "BoxMesh",
    // P2-17 — touch and joypad input, the common UI controls and containers, and three more singletons.
    "InputEventScreenTouch", "InputEventScreenDrag", "InputEventJoypadButton", "InputEventJoypadMotion",
    "Range", "ProgressBar", "Slider", "HSlider", "Container", "BoxContainer", "VBoxContainer", "HBoxContainer",
    "MarginContainer", "Panel", "ColorRect", "TextureRect", "LineEdit", "CheckBox",
    "ProjectSettings", "AudioServer", "DisplayServer",
    // P5-5 — files and directories (matrix 1.9).
    "FileAccess", "DirAccess",
    // P5-12 — `Script` as a value and an export type (a script held by a property, C#'s `Script` export).
    "Script",
    // P5-26 — sprite animation, the animation tree, and 2D physics queries (matrix 1.5/1.6).
    "SpriteFrames", "AnimatedSprite2D", "AnimationTree", "World2D", "PhysicsDirectSpaceState2D",
    "PhysicsRayQueryParameters2D",
    // Matrix 1.6 — the 2D point/shape queries' parameter classes, and the 3D world and ray query.
    "PhysicsPointQueryParameters2D", "PhysicsShapeQueryParameters2D",
    "World3D", "PhysicsDirectSpaceState3D", "PhysicsRayQueryParameters3D",
    "PhysicsPointQueryParameters3D", "PhysicsShapeQueryParameters3D", "SphereShape3D",
    // Matrix 1.5 — the AnimationTree state machine's playback (travel / current state), reached as the tree's
    // `parameters/playback` value.
    "AnimationNodeStateMachinePlayback",
    // Matrix 1.15 (P5-129) — the state a physics body's `_integrate_forces` virtual receives.
    "PhysicsDirectBodyState2D", "PhysicsDirectBodyState3D",
    // Matrix 1.2/1.3 (P5-128) — the common 2D/3D game classes and their ancestors: lights, shapes, 3D sprites and
    // bodies, paths and curves, tile maps, lines/polygons, particles, markers, ray/shape casts, navigation agents and
    // regions, materials and shaders, environment, images, HTTP, sub-viewports, 2D lights and skeletons, animation
    // libraries and the remaining everyday Controls and dialogs.
    "OmniLight3D", "SpotLight3D", "CapsuleShape2D", "CapsuleShape3D", "AudioStreamPlayer2D", "AudioStreamPlayer3D",
    "SpriteBase3D", "Sprite3D", "AnimatedSprite3D", "RigidBody3D", "Path2D", "PathFollow2D", "Path3D",
    "PathFollow3D", "Curve2D", "Curve3D", "TileMapLayer", "TileSet", "Line2D", "Polygon2D", "GPUParticles2D",
    "CPUParticles2D", "GPUParticles3D", "Marker2D", "Marker3D", "RayCast2D", "RayCast3D", "ShapeCast2D",
    "NavigationAgent2D", "NavigationAgent3D", "NavigationRegion2D", "NavigationRegion3D", "PhysicsMaterial",
    "BaseMaterial3D", "StandardMaterial3D", "ShaderMaterial", "Shader", "Environment", "WorldEnvironment",
    "Gradient", "Curve", "AudioStreamWAV", "ImageTexture", "Image", "FontFile", "StyleBoxFlat", "HTTPRequest",
    "SubViewport", "SubViewportContainer", "VisibleOnScreenNotifier2D", "RemoteTransform2D", "Skeleton2D", "Bone2D",
    "CanvasModulate", "Parallax2D", "Light2D", "PointLight2D", "DirectionalLight2D", "LightOccluder2D",
    "AnimationLibrary", "Animation", "TextureButton", "RichTextLabel", "ScrollContainer", "GridContainer",
    "CenterContainer", "OptionButton", "ItemList", "Tree", "TabContainer", "SpinBox", "CheckButton", "Popup",
    "PopupMenu", "AcceptDialog", "ConfirmationDialog", "FileDialog",
    // P5-40 — three more singletons (matrix 1.14): engine monitors and the 2D physics and rendering servers.
    "Performance", "PhysicsServer2D", "RenderingServer",
    // Matrix 1.14 — localisation, the 3D physics server and the 2D navigation server.
    "TranslationServer", "PhysicsServer3D", "NavigationServer2D",
    // Matrix 1.14 (P5-104) — the remaining runtime singletons a macOS game reaches: 3D navigation, XR, camera feeds,
    // geometry helpers, resource UIDs, theme defaults, encoding helpers, networking addresses, class reflection, the
    // debugger channel, the native menu and the text servers. Out: the editor singletons, the Java/JavaScript bridges
    // (other platforms), the `*Manager` server registries and `WorkerThreadPool` (task callbacks run off the main thread).
    "NavigationServer3D", "XRServer", "CameraServer", "Geometry2D", "Geometry3D", "ResourceUID", "ThemeDB",
    "Marshalls", "IP", "ClassDB", "EngineDebugger", "NativeMenu", "TextServerManager",
    // P5-117 — the last four: the thread pool (tasks are Callables run on worker threads), accessibility, texture
    // streaming and the navigation mesh generator.
    "WorkerThreadPool", "AccessibilityServer", "TextureStreaming", "NavigationMeshGenerator",
)

/**
 * Engine class → the Kotlin wrapper that already exists in `godot.scripting`.
 *
 * These are not regenerated: they carry script lifecycle (`Node._ready`), ownership (`RefCounted.retainFor`) and a
 * hand-measured surface a generated file must not replace. Their generated members are emitted as **extension**
 * functions and properties, which is what makes them reachable on every subclass receiver — a `Label` is a
 * `Control` is a `Node`, so a member declared on `Node` serves all three.
 */
val handWrittenWrappers = mapOf(
    "Object" to "GodotObject",
    "RefCounted" to "RefCounted",
    "Node" to "Node",
    "Node2D" to "Node2D",
)

/** The engine classes this task generates a wrapper class for, with their own members inside. */
val explicitGeneratedWrappers = listOf(
    "Resource", "CanvasItem", "Control", "Label", "Timer",
    // P2-5 — the classes that blocked the most members (Font/Texture2D arguments) and the first game-node set.
    // Base-first, as the list has to be: every entry's parent is earlier here or hand-written.
    "Texture", "Texture2D", "Font", "Material", "StyleBox", "Theme", "LabelSettings", "AudioStream", "InputEvent",
    "Tween", "Sprite2D", "Camera2D", "CollisionObject2D", "Area2D", "CanvasLayer", "AudioStreamPlayer",
    "AnimationMixer", "AnimationPlayer", "BaseButton", "Button",
    // P2-9 — singletons (emitted as Kotlin `object`s) and the next class set: the scene tree and windows, 3D's root
    // node, 2D physics bodies and shapes, the key event chain.
    "Engine", "OS", "Time", "Input", "InputMap", "ResourceLoader",
    "MainLoop", "SceneTree", "Viewport", "Window", "Node3D", "PhysicsBody2D", "StaticBody2D", "CharacterBody2D",
    "RigidBody2D", "CollisionShape2D", "Shape2D", "RectangleShape2D", "CircleShape2D", "KinematicCollision2D",
    "InputEventFromWindow", "InputEventWithModifiers", "InputEventKey",
    // P2-13 — what the item-70 game paths need from Kotlin: saving resources, instancing scenes, mouse input.
    "ResourceSaver", "PackedScene", "InputEventMouse", "InputEventMouseButton",
    // P2-16 — the 3D game path: visuals, camera and light, 3D physics bodies and shapes, a primitive mesh.
    "Mesh", "VisualInstance3D", "GeometryInstance3D", "MeshInstance3D", "Camera3D", "Light3D", "DirectionalLight3D",
    "CollisionObject3D", "PhysicsBody3D", "StaticBody3D", "CharacterBody3D", "Area3D", "CollisionShape3D",
    "Shape3D", "BoxShape3D", "PrimitiveMesh", "BoxMesh",
    // P2-17 — touch and joypad input, the common UI controls and containers, and three more singletons.
    "InputEventScreenTouch", "InputEventScreenDrag", "InputEventJoypadButton", "InputEventJoypadMotion",
    "Range", "ProgressBar", "Slider", "HSlider", "Container", "BoxContainer", "VBoxContainer", "HBoxContainer",
    "MarginContainer", "Panel", "ColorRect", "TextureRect", "LineEdit", "CheckBox",
    "ProjectSettings", "AudioServer", "DisplayServer",
    // P5-5 — files and directories (matrix 1.9).
    "FileAccess", "DirAccess",
    // P5-12 — `Script` as a value and an export type (a script held by a property, C#'s `Script` export).
    "Script",
    // P5-26 — sprite animation, the animation tree, and 2D physics queries (matrix 1.5/1.6).
    "SpriteFrames", "AnimatedSprite2D", "AnimationTree", "World2D", "PhysicsDirectSpaceState2D",
    "PhysicsRayQueryParameters2D",
    // Matrix 1.6 — the 2D point/shape queries' parameter classes, and the 3D world and ray query.
    "PhysicsPointQueryParameters2D", "PhysicsShapeQueryParameters2D",
    "World3D", "PhysicsDirectSpaceState3D", "PhysicsRayQueryParameters3D",
    "PhysicsPointQueryParameters3D", "PhysicsShapeQueryParameters3D", "SphereShape3D",
    // Matrix 1.5 — the AnimationTree state machine's playback (travel / current state), reached as the tree's
    // `parameters/playback` value.
    "AnimationNodeStateMachinePlayback",
    // Matrix 1.15 (P5-129) — the state a physics body's `_integrate_forces` virtual receives.
    "PhysicsDirectBodyState2D", "PhysicsDirectBodyState3D",
    // Matrix 1.2/1.3 (P5-128) — the common 2D/3D game classes and their ancestors: lights, shapes, 3D sprites and
    // bodies, paths and curves, tile maps, lines/polygons, particles, markers, ray/shape casts, navigation agents and
    // regions, materials and shaders, environment, images, HTTP, sub-viewports, 2D lights and skeletons, animation
    // libraries and the remaining everyday Controls and dialogs.
    "OmniLight3D", "SpotLight3D", "CapsuleShape2D", "CapsuleShape3D", "AudioStreamPlayer2D", "AudioStreamPlayer3D",
    "SpriteBase3D", "Sprite3D", "AnimatedSprite3D", "RigidBody3D", "Path2D", "PathFollow2D", "Path3D",
    "PathFollow3D", "Curve2D", "Curve3D", "TileMapLayer", "TileSet", "Line2D", "Polygon2D", "GPUParticles2D",
    "CPUParticles2D", "GPUParticles3D", "Marker2D", "Marker3D", "RayCast2D", "RayCast3D", "ShapeCast2D",
    "NavigationAgent2D", "NavigationAgent3D", "NavigationRegion2D", "NavigationRegion3D", "PhysicsMaterial",
    "BaseMaterial3D", "StandardMaterial3D", "ShaderMaterial", "Shader", "Environment", "WorldEnvironment",
    "Gradient", "Curve", "AudioStreamWAV", "ImageTexture", "Image", "FontFile", "StyleBoxFlat", "HTTPRequest",
    "SubViewport", "SubViewportContainer", "VisibleOnScreenNotifier2D", "RemoteTransform2D", "Skeleton2D", "Bone2D",
    "CanvasModulate", "Parallax2D", "Light2D", "PointLight2D", "DirectionalLight2D", "LightOccluder2D",
    "AnimationLibrary", "Animation", "TextureButton", "RichTextLabel", "ScrollContainer", "GridContainer",
    "CenterContainer", "OptionButton", "ItemList", "Tree", "TabContainer", "SpinBox", "CheckButton", "Popup",
    "PopupMenu", "AcceptDialog", "ConfirmationDialog", "FileDialog",
    // P5-40 — three more singletons (matrix 1.14): engine monitors and the 2D physics and rendering servers.
    "Performance", "PhysicsServer2D", "RenderingServer",
    // Matrix 1.14 — localisation, the 3D physics server and the 2D navigation server.
    "TranslationServer", "PhysicsServer3D", "NavigationServer2D",
    // Matrix 1.14 (P5-104) — the remaining runtime singletons a macOS game reaches: 3D navigation, XR, camera feeds,
    // geometry helpers, resource UIDs, theme defaults, encoding helpers, networking addresses, class reflection, the
    // debugger channel, the native menu and the text servers. Out: the editor singletons, the Java/JavaScript bridges
    // (other platforms), the `*Manager` server registries and `WorkerThreadPool` (task callbacks run off the main thread).
    "NavigationServer3D", "XRServer", "CameraServer", "Geometry2D", "Geometry3D", "ResourceUID", "ThemeDB",
    "Marshalls", "IP", "ClassDB", "EngineDebugger", "NativeMenu", "TextServerManager",
    // P5-117 — the last four: the thread pool (tasks are Callables run on worker threads), accessibility, texture
    // streaming and the navigation mesh generator.
    "WorkerThreadPool", "AccessibilityServer", "TextureStreaming", "NavigationMeshGenerator",
)

val apiScalarToKotlin = mapOf(
    "bool" to "Boolean",
    "int" to "Long",
    "float" to "Double",
    "String" to "String",
    "StringName" to "StringName",
)

/**
 * P2-4 — the builtin structs the script boundary already marshals (P2-1/P2-2), now usable by generated engine calls
 * too: each maps to the `godot.scripting` value class of the same name and crosses the Variant path as `SArg.Math`
 * through the one codec in MathMarshalling.kt. The value is the Kotlin constructor's component count, which is what
 * a dump default like `Vector2(0, 0)` has to match to be transcribed, and whether the components are integers.
 */
val apiMathTypes = mapOf(
    "Vector2" to (2 to false), "Vector2i" to (2 to true), "Vector3" to (3 to false), "Vector3i" to (3 to true),
    "Vector4" to (4 to false), "Vector4i" to (4 to true), "Rect2" to (4 to false), "Rect2i" to (4 to true),
    "Color" to (4 to false), "Quaternion" to (4 to false), "Plane" to (4 to false), "AABB" to (6 to false),
    "Transform2D" to (6 to false), "Basis" to (9 to false), "Transform3D" to (12 to false),
    "Projection" to (16 to false),
)

/**
 * P2-7 — Packed arrays as the Kotlin List of their element, with the reader each answer goes through. The element of
 * a vector/colour array is the P2-1 value class; PackedByteArray/PackedInt32Array widen to Long like every engine
 * integer on this boundary.
 */
val apiPackedTypes = mapOf(
    "PackedByteArray" to ("List<Long>" to "packedLongs"),
    "PackedInt32Array" to ("List<Long>" to "packedLongs"),
    "PackedInt64Array" to ("List<Long>" to "packedLongs"),
    "PackedFloat32Array" to ("List<Double>" to "packedDoubles"),
    "PackedFloat64Array" to ("List<Double>" to "packedDoubles"),
    "PackedStringArray" to ("List<String>" to "packedStrings"),
    "PackedVector2Array" to ("List<godot.scripting.Vector2>" to "Vector2"),
    "PackedVector3Array" to ("List<godot.scripting.Vector3>" to "Vector3"),
    "PackedColorArray" to ("List<godot.scripting.Color>" to "Color"),
    "PackedVector4Array" to ("List<godot.scripting.Vector4>" to "Vector4"),
)

fun packedEnum(type: String): String =
    "godot.gdext.GDEXTENSION_VARIANT_TYPE_" + type.removePrefix("Packed").removeSuffix("Array").uppercase()
        .let { "PACKED_${it}_ARRAY" }

/** A type that crosses as a value, not a wrapper: the scalars, math structs, enums, Packed arrays and NodePath. */
fun isValueType(type: String): Boolean = type in apiScalarToKotlin.keys || type in apiMathTypes || isEnumLike(type) ||
    type in apiPackedTypes || type == "NodePath" || type == "Variant" || type == "RID"

/** The `MathKind` constant for one math type (`Transform2D` → `TRANSFORM2D`). */
fun mathKindOf(type: String): String = "godot.binding.MathKind." + type.uppercase()

/** Names Kotlin reserves, plus the `Any` members a generated member may not re-declare. */
val reservedKotlinNames = setOf(
    "as", "break", "continue", "do", "else", "false", "for", "fun", "if", "in", "interface", "is", "null",
    "object", "package", "return", "super", "this", "throw", "true", "try", "typealias", "val", "var",
    "when", "while", "field", "init", "constructor", "companion", "get", "set", "class", "toString",
    "hashCode", "equals",
)

/**
 * The engine classes that can occupy an argument or return position for the classes above — the closed set a
 * signature is tested against, so a `Texture2D` argument is a named gap in the report rather than a type error
 * in the generated file.
 */
val explicitKnownObjectTypes = setOf(
    "Object", "RefCounted", "Resource", "Node", "Node2D", "CanvasItem", "Control", "Label", "Timer",
    "Texture2D", "Font", "Material", "StyleBox", "AudioStream", "InputEvent", "Theme", "LabelSettings",
    "Tween", "SceneTree", "Viewport", "Window", "Mesh", "World2D", "CanvasLayer", "MultiplayerAPI",
    "Texture", "Sprite2D", "Camera2D", "CollisionObject2D", "Area2D", "AudioStreamPlayer", "AnimationMixer",
    "AnimationPlayer", "BaseButton", "Button",
    // P2-9 — singletons (emitted as Kotlin `object`s) and the next class set: the scene tree and windows, 3D's root
    // node, 2D physics bodies and shapes, the key event chain.
    "Engine", "OS", "Time", "Input", "InputMap", "ResourceLoader",
    "MainLoop", "SceneTree", "Viewport", "Window", "Node3D", "PhysicsBody2D", "StaticBody2D", "CharacterBody2D",
    "RigidBody2D", "CollisionShape2D", "Shape2D", "RectangleShape2D", "CircleShape2D", "KinematicCollision2D",
    "InputEventFromWindow", "InputEventWithModifiers", "InputEventKey",
    // P2-13 — what the item-70 game paths need from Kotlin: saving resources, instancing scenes, mouse input.
    "ResourceSaver", "PackedScene", "InputEventMouse", "InputEventMouseButton",
    // P2-16 — the 3D game path: visuals, camera and light, 3D physics bodies and shapes, a primitive mesh.
    "VisualInstance3D", "GeometryInstance3D", "MeshInstance3D", "Camera3D", "Light3D", "DirectionalLight3D",
    "CollisionObject3D", "PhysicsBody3D", "StaticBody3D", "CharacterBody3D", "Area3D", "CollisionShape3D",
    "Shape3D", "BoxShape3D", "PrimitiveMesh", "BoxMesh",
    // P2-17 — touch and joypad input, the common UI controls and containers, and three more singletons.
    "InputEventScreenTouch", "InputEventScreenDrag", "InputEventJoypadButton", "InputEventJoypadMotion",
    "Range", "ProgressBar", "Slider", "HSlider", "Container", "BoxContainer", "VBoxContainer", "HBoxContainer",
    "MarginContainer", "Panel", "ColorRect", "TextureRect", "LineEdit", "CheckBox",
    "ProjectSettings", "AudioServer", "DisplayServer",
    // P5-5 — files and directories (matrix 1.9).
    "FileAccess", "DirAccess",
    // P5-12 — `Script` as a value and an export type (a script held by a property, C#'s `Script` export).
    "Script",
    // P5-26 — sprite animation, the animation tree, and 2D physics queries (matrix 1.5/1.6).
    "SpriteFrames", "AnimatedSprite2D", "AnimationTree", "World2D", "PhysicsDirectSpaceState2D",
    "PhysicsRayQueryParameters2D",
    // Matrix 1.6 — the 2D point/shape queries' parameter classes, and the 3D world and ray query.
    "PhysicsPointQueryParameters2D", "PhysicsShapeQueryParameters2D",
    "World3D", "PhysicsDirectSpaceState3D", "PhysicsRayQueryParameters3D",
    "PhysicsPointQueryParameters3D", "PhysicsShapeQueryParameters3D", "SphereShape3D",
    // Matrix 1.5 — the AnimationTree state machine's playback (travel / current state), reached as the tree's
    // `parameters/playback` value.
    "AnimationNodeStateMachinePlayback",
    // Matrix 1.15 (P5-129) — the state a physics body's `_integrate_forces` virtual receives.
    "PhysicsDirectBodyState2D", "PhysicsDirectBodyState3D",
    // Matrix 1.2/1.3 (P5-128) — the common 2D/3D game classes and their ancestors: lights, shapes, 3D sprites and
    // bodies, paths and curves, tile maps, lines/polygons, particles, markers, ray/shape casts, navigation agents and
    // regions, materials and shaders, environment, images, HTTP, sub-viewports, 2D lights and skeletons, animation
    // libraries and the remaining everyday Controls and dialogs.
    "OmniLight3D", "SpotLight3D", "CapsuleShape2D", "CapsuleShape3D", "AudioStreamPlayer2D", "AudioStreamPlayer3D",
    "SpriteBase3D", "Sprite3D", "AnimatedSprite3D", "RigidBody3D", "Path2D", "PathFollow2D", "Path3D",
    "PathFollow3D", "Curve2D", "Curve3D", "TileMapLayer", "TileSet", "Line2D", "Polygon2D", "GPUParticles2D",
    "CPUParticles2D", "GPUParticles3D", "Marker2D", "Marker3D", "RayCast2D", "RayCast3D", "ShapeCast2D",
    "NavigationAgent2D", "NavigationAgent3D", "NavigationRegion2D", "NavigationRegion3D", "PhysicsMaterial",
    "BaseMaterial3D", "StandardMaterial3D", "ShaderMaterial", "Shader", "Environment", "WorldEnvironment",
    "Gradient", "Curve", "AudioStreamWAV", "ImageTexture", "Image", "FontFile", "StyleBoxFlat", "HTTPRequest",
    "SubViewport", "SubViewportContainer", "VisibleOnScreenNotifier2D", "RemoteTransform2D", "Skeleton2D", "Bone2D",
    "CanvasModulate", "Parallax2D", "Light2D", "PointLight2D", "DirectionalLight2D", "LightOccluder2D",
    "AnimationLibrary", "Animation", "TextureButton", "RichTextLabel", "ScrollContainer", "GridContainer",
    "CenterContainer", "OptionButton", "ItemList", "Tree", "TabContainer", "SpinBox", "CheckButton", "Popup",
    "PopupMenu", "AcceptDialog", "ConfirmationDialog", "FileDialog",
    // P5-40 — three more singletons (matrix 1.14): engine monitors and the 2D physics and rendering servers.
    "Performance", "PhysicsServer2D", "RenderingServer",
    // Matrix 1.14 — localisation, the 3D physics server and the 2D navigation server.
    "TranslationServer", "PhysicsServer3D", "NavigationServer2D",
    // Matrix 1.14 (P5-104) — the remaining runtime singletons a macOS game reaches: 3D navigation, XR, camera feeds,
    // geometry helpers, resource UIDs, theme defaults, encoding helpers, networking addresses, class reflection, the
    // debugger channel, the native menu and the text servers. Out: the editor singletons, the Java/JavaScript bridges
    // (other platforms), the `*Manager` server registries and `WorkerThreadPool` (task callbacks run off the main thread).
    "NavigationServer3D", "XRServer", "CameraServer", "Geometry2D", "Geometry3D", "ResourceUID", "ThemeDB",
    "Marshalls", "IP", "ClassDB", "EngineDebugger", "NativeMenu", "TextServerManager",
    // P5-117 — the last four: the thread pool (tasks are Callables run on worker threads), accessibility, texture
    // streaming and the navigation mesh generator.
    "WorkerThreadPool", "AccessibilityServer", "TextureStreaming", "NavigationMeshGenerator",
)

/**
 * Matrix 1.2/1.3 (P5-136) — every other core class of the pinned dump, base-first: the classes the explicit batches
 * above did not name, minus the editor API (`api_type: editor`, not present in an exported game), the singletons
 * deliberately left out (the `*Manager` server registries, other platforms' bridges) and other platforms' bridge
 * classes. Each still goes through the per-member signature check, so a member whose shape this binding cannot carry
 * is a named skip in the coverage report, not a type error. Read from the dump at configuration time, once.
 */
val bulkExcluded = setOf(
    "NavigationServer2DManager", "NavigationServer3DManager", "PhysicsServer2DManager", "PhysicsServer3DManager",
    "JavaClassWrapper", "JavaScriptBridge", "JavaClass", "JavaObject", "JavaScriptObject", "GDScriptLanguageProtocol",
)

val bulkCoreClasses: List<String> by lazy {
    val slurper = Class.forName("groovy.json.JsonSlurper").getDeclaredConstructor().newInstance()
    val root = slurper.javaClass.getMethod("parse", File::class.java).invoke(slurper, apiDump) as Map<*, *>
    val classes = (root["classes"] as List<*>).map { it as Map<*, *> }.associateBy { it["name"] as String }
    val known = HashSet(explicitApiClasses + explicitGeneratedWrappers + listOf("Object", "RefCounted", "Node", "Node2D"))
    val order = ArrayList<String>()
    fun add(name: String): Boolean {
        if (name in known) return true
        val json = classes[name] ?: return false
        if (json["api_type"] == "editor" || name in bulkExcluded) return false
        // A class deriving from a singleton (`PhysicsServer2DExtension`, `PhysicsServer3DExtension`) is for engine-server
        // implementers, and the singleton is a Kotlin `object` here, which nothing can extend. P5-304 ruled this a named
        // refusal rather than an inheritable representation: the custom-server creation callback is startup-only
        // (PhysicsServer2DManager::initialize_server, main.cpp:3893, before any script), fires only from the unbound
        // new_server/new_default_server (physics_server_2d_manager.cpp:142/154; _bind_methods binds only register_server
        // and set_default_server, :94-95), the physics_engine setting is restart-if-changed (:89), and no unregister API
        // exists — so registration -> callback -> unregistration cannot be triggered through a real engine entry headless,
        // for C# either. X24 (api_probe) and logs/qoder-parity/p5304-* prove it; see docs/SPEC.md.
        val parent = json["inherits"] as String?
        if (parent != null && parent in apiSingletons) return false
        if (parent != null && !add(parent)) return false
        known.add(name)
        order.add(name)
        return true
    }
    classes.keys.sorted().forEach { add(it) }
    order
}

/**
 * P5-164 — a representative editor-only surface: the editor singleton and the editor objects a tool script reaches
 * through it (selection, filesystem and its directories, paths, undo/redo, settings). Like C#'s GodotSharpEditor types
 * they live in the same package as the runtime API; unlike C# there is one binary, so the isolation is at the call
 * boundary: these classes are listed in [godot.api.generatedEditorClasses], and a call into one that the running
 * process does not register (every exported game: export templates are built without the editor) is refused by name
 * before anything is looked up, and the singleton resolves to id 0 instead of failing its object's initialisation.
 * Base-first, as every list here: each entry's parent is a runtime class or earlier in the list.
 */
val editorApiClasses = listOf(
    "EditorInterface", "EditorSelection", "EditorFileSystemDirectory", "EditorFileSystem", "EditorPaths",
    "EditorUndoRedoManager", "EditorSettings",
    // P5-169 — the base a Kotlin editor plugin derives from (its callbacks are script virtuals; its calls are editor API).
    "EditorPlugin",
    // P5-172 — the inspector extension point a Kotlin editor plugin registers (reference counted: the owner rule holds).
    "EditorInspectorPlugin",
    // P5-174 — the import and export extension points (both reference counted; EditorImportPlugin's parent
    // ResourceImporter is a runtime class).
    "EditorImportPlugin", "EditorExportPlugin",
    // P5-177 — the 3D gizmo extension point (the plugin is a Resource; the gizmo a Node3DGizmo, both reference counted).
    "EditorNode3DGizmoPlugin", "EditorNode3DGizmo",
    // P5-178 — the debugger extension point and the session it is handed.
    "EditorDebuggerPlugin", "EditorDebuggerSession",
    // P5-181 — the translation-template parser extension point.
    "EditorTranslationParserPlugin",
    // P5-188 — the scene-format importer extension point (a custom extension imported as a scene).
    "EditorSceneFormatImporter",
    // P5-189 — the resource conversion extension point (the Inspector's "Convert to …" menu).
    "EditorResourceConversionPlugin",
    "EditorResourceTooltipPlugin", "EditorDock", "FileSystemDock",
    // P5-197 — the scene post-import plugin extension point (pre/post/internal processing of every scene import).
    "EditorScenePostImportPlugin",
    // P5-198 — the per-file post-import script (scene import option import_script/path).
    "EditorScenePostImport",
    // P5-201 — the context-menu extension point (FileSystem dock right-click).
    "EditorContextMenuPlugin",
    // P5-202 — the editor-script extension point (run from the Command Palette).
    "EditorScript",
    "ScriptEditor", "ScriptEditorBase", "EditorSyntaxHighlighter", "GDScriptSyntaxHighlighter",
    "EditorInspector", "EditorProperty", "EditorFileDialog", "EditorResourcePicker", "EditorCommandPalette",
    "ScriptCreateDialog",
    "EditorExportPreset", "EditorExportPlatform", "EditorExportPlatformExtension", "EditorToaster",
    "EditorResourcePreview", "EditorResourcePreviewGenerator",
    "EditorFeatureProfile", "EditorFileSystemImportFormatSupportQuery", "EditorScriptPicker", "EditorSpinSlider",
    "EditorVCSInterface", "GridMapEditorPlugin", "ScenePaint2DEditor",
    "OpenXRBindingModifierEditor", "OpenXRInteractionProfileEditorBase", "OpenXRInteractionProfileEditor",
    "GDScriptLanguageProtocol", "GDScriptTextDocument", "GDScriptWorkspace",
    "EditorExportPlatformAndroid", "EditorExportPlatformAppleEmbedded", "EditorExportPlatformIOS",
    "EditorExportPlatformVisionOS", "EditorExportPlatformPC", "EditorExportPlatformLinuxBSD",
    "EditorExportPlatformMacOS", "EditorExportPlatformWeb", "EditorExportPlatformWindows",
    "EditorSceneFormatImporterBlend", "EditorSceneFormatImporterFBX2GLTF", "EditorSceneFormatImporterGLTF",
    "EditorSceneFormatImporterUFBX",
    "ResourceImporterBMFont", "ResourceImporterBitMap", "ResourceImporterCSVTranslation",
    "ResourceImporterDynamicFont", "ResourceImporterImage", "ResourceImporterImageFont",
    "ResourceImporterLayeredTexture", "ResourceImporterMP3", "ResourceImporterOBJ", "ResourceImporterOggVorbis",
    "ResourceImporterSVG", "ResourceImporterScene", "ResourceImporterShaderFile", "ResourceImporterStreamedTexture",
    "ResourceImporterTexture", "ResourceImporterTextureAtlas", "ResourceImporterWAV",
)

val apiClasses: List<String> by lazy { explicitApiClasses + bulkCoreClasses + editorApiClasses }
val generatedWrappers: List<String> by lazy { explicitGeneratedWrappers + bulkCoreClasses + (editorApiClasses - "EditorInterface") }
val knownObjectTypes: Set<String> by lazy { explicitKnownObjectTypes + bulkCoreClasses + (editorApiClasses - "EditorInterface") }

// --- reading the dump ---------------------------------------------------------------------------------

/** One `(class, method, hash)` triple written into the binding by hand. */
class MirrorClaim(val site: String, val className: String, val methodName: String, val hash: Long)

class ApiArg(val name: String, val type: String, val default: String?, val meta: String? = null)

class ApiMethod(
    val name: String,
    val hash: Long,
    val arguments: List<ApiArg>,
    val returnType: String?,
    val isVararg: Boolean,
    val isStatic: Boolean,
    val isVirtual: Boolean,
    val isEditor: Boolean,
    val isConst: Boolean,
    val deprecated: String,
)

class ApiProperty(val name: String, val type: String, val getter: String?, val setter: String?, val index: Long?)

class ApiClass(
    val name: String,
    val inherits: String?,
    val methods: List<ApiMethod>,
    val properties: List<ApiProperty>,
    val isRefCounted: Boolean,
    val isInstantiable: Boolean,
)

/** P2-14 — one engine enum or bitfield, as the dump states it. */
class ApiEnum(val name: String, val values: List<Pair<String, Long>>, val isBitfield: Boolean)

/** P2-14 — the dump's global enums and every class's own, read once per generation. */
class ApiEnums(val global: List<ApiEnum>, val byClass: Map<String, List<ApiEnum>>)

@Suppress("UNCHECKED_CAST")
fun parseEngineEnums(jsonFile: File): ApiEnums {
    val slurper = Class.forName("groovy.json.JsonSlurper").getDeclaredConstructor().newInstance()
    val parse: Method = slurper.javaClass.getMethod("parse", File::class.java)
    val root = parse.invoke(slurper, jsonFile) as Map<*, *>
    fun read(raw: Any?): ApiEnum {
        val json = raw as Map<*, *>
        val values = (json["values"] as List<*>).map { value ->
            val entry = value as Map<*, *>
            (entry["name"] as String) to (entry["value"] as Number).toLong()
        }
        return ApiEnum(json["name"] as String, values, json["is_bitfield"] == true)
    }
    val global = (root["global_enums"] as List<*>).map { read(it) }
    val byClass = LinkedHashMap<String, List<ApiEnum>>()
    for (entry in root["classes"] as List<*>) {
        val json = entry as Map<*, *>
        val enums = (json["enums"] as List<*>?)?.map { read(it) } ?: emptyList()
        if (enums.isNotEmpty()) byClass[json["name"] as String] = enums
    }
    // Matrix 1.12 — builtin types' enums too (`Vector3.Axis`), which a generated member may name as a parameter.
    for (entry in (root["builtin_classes"] as List<*>?).orEmpty()) {
        val json = entry as Map<*, *>
        val name = json["name"] as String
        val enums = (json["enums"] as List<*>?)?.map { read(it) } ?: emptyList()
        if (enums.isNotEmpty() && name !in byClass) byClass[name] = enums
    }
    return ApiEnums(global, byClass)
}

/**
 * P2-14 — an enum as a Kotlin `object` of `Long` constants: the parameters stay `Long` (the engine's int64, P2-6),
 * and these give the values their names, the way C#'s enums and GDScript's `Control.FOCUS_ALL` do. Each value drops
 * the prefix every value shares (`SIDE_LEFT` → `LEFT`) unless that would not leave a Kotlin identifier (`KEY_0`).
 * `Variant.Type`-style dotted names become `VariantType`.
 */
fun enumConstants(enum: ApiEnum): Map<String, Long> {
    val names = enum.values.map { it.first }
    var prefix = names.firstOrNull()?.substringBefore('_', "")?.plus("_") ?: ""
    if (prefix.isEmpty() || names.any { !it.startsWith(prefix) }) prefix = ""
    // A longer shared prefix (`MOUSE_BUTTON_`) is taken whole, one segment at a time.
    while (prefix.isNotEmpty()) {
        val longer = names.first().removePrefix(prefix).substringBefore('_', "")
        val candidate = prefix + longer + "_"
        if (longer.isEmpty() || names.any { !it.startsWith(candidate) }) break
        prefix = candidate
    }
    return buildMap {
        for ((name, value) in enum.values) {
            var constant = name.removePrefix(prefix)
            if (constant.isEmpty() || !constant[0].isLetter() || constant in reservedKotlinNames) constant = name
            if (constant !in this) put(constant, value)
        }
    }
}

fun renderEnum(enum: ApiEnum, objectName: String, indent: String): String = buildString {
    append(indent).append("/** `").append(enum.name).append("`").append(if (enum.isBitfield) " (bitfield)" else "")
    append(" — a typed engine value from the pinned ").append(apiVersion).append(" dump (P2-14, typed since P5-29). ")
    append("[value] is the engine integer. */\n")
    // Kotlin/Native: a `value class` needs no annotation (`@JvmInline` is a JVM-only marker; this binding builds no
    // JVM target, and `verifyNativeOnly` refuses JVM-only annotations in generated output as well as hand-written).
    append(indent).append("value class ").append(objectName).append("(val value: Long) {\n")
    // The engine integer, as the `Long` printed before P5-29 and as GDScript prints an enum value.
    append(indent).append("    override fun toString(): String = value.toString()\n")
    if (enum.isBitfield) {
        // Flags combine: `MouseButtonMask.LEFT or MouseButtonMask.RIGHT`, and `in` tests one.
        append(indent).append("    infix fun or(other: ").append(objectName).append("): ").append(objectName)
            .append(" = ").append(objectName).append("(value or other.value)\n")
        append(indent).append("    infix fun and(other: ").append(objectName).append("): ").append(objectName)
            .append(" = ").append(objectName).append("(value and other.value)\n")
        append(indent).append("    operator fun contains(flag: ").append(objectName)
            .append("): Boolean = (value and flag.value) == flag.value\n")
    }
    append(indent).append("    companion object {\n")
    for ((constant, value) in enumConstants(enum)) {
        append(indent).append("        val ").append(constant).append(" = ").append(objectName).append("(").append(value).append("L)\n")
    }
    append(indent).append("    }\n")
    append(indent).append("}\n")
}

@Suppress("UNCHECKED_CAST")
fun parseEngineApi(jsonFile: File): Map<String, ApiClass> {
    check(jsonFile.isFile) { "the pinned API dump is missing at $jsonFile" }
    val slurper = Class.forName("groovy.json.JsonSlurper").getDeclaredConstructor().newInstance()
    val parse: Method = slurper.javaClass.getMethod("parse", File::class.java)
    val root = parse.invoke(slurper, jsonFile) as Map<*, *>
    val header = root["header"] as Map<*, *>
    val version = "${header["version_major"]}.${header["version_minor"]}-${header["version_status"]}"
    check(version == apiVersion) {
        "extension_api.json describes ${header["version_full_name"]} ($version) but the binding is pinned to $apiVersion"
    }
    val byName = LinkedHashMap<String, ApiClass>()
    for (entry in root["classes"] as List<*>) {
        val json = entry as Map<*, *>
        val name = json["name"] as? String ?: continue
        val methods = ArrayList<ApiMethod>()
        for (raw in (json["methods"] ?: emptyList<Any>()) as List<*>) {
            val method = raw as Map<*, *>
            val methodName = method["name"] as? String ?: continue
            val arguments = ArrayList<ApiArg>()
            for (rawArg in (method["arguments"] ?: emptyList<Any>()) as List<*>) {
                val arg = rawArg as Map<*, *>
                arguments.add(
                    ApiArg(
                        arg["name"] as? String ?: "?",
                        arg["type"] as? String ?: error("$name.$methodName has an argument with no type"),
                        arg["default_value"] as? String,
                        arg["meta"] as? String,
                    ),
                )
            }
            val returnValue = method["return_value"] as? Map<*, *>
            methods.add(
                ApiMethod(
                    methodName,
                    (method["hash"] as? Number)?.toLong() ?: error("$name.$methodName has no compat hash"),
                    arguments,
                    (returnValue?.get("type") as? String)?.takeIf { it != "void" },
                    method["is_vararg"] == true,
                    method["is_static"] == true,
                    method["is_virtual"] == true,
                    method["is_editor"] == true,
                    method["is_const"] == true,
                    method["deprecated"] as? String ?: "",
                ),
            )
        }
        val properties = ArrayList<ApiProperty>()
        for (raw in (json["properties"] ?: emptyList<Any>()) as List<*>) {
            val property = raw as Map<*, *>
            val propertyName = property["name"] as? String ?: continue
            // A dotted name is a script-declared member of a registered GDScript class, not a ClassDB property.
            if (propertyName.contains('.')) continue
            properties.add(
                ApiProperty(
                    propertyName,
                    property["type"] as? String ?: error("$name has a property with no type"),
                    (property["getter"] as? String)?.takeIf { it.isNotEmpty() },
                    (property["setter"] as? String)?.takeIf { it.isNotEmpty() },
                    (property["index"] as? Number)?.toLong(),
                ),
            )
        }
        byName[name] = ApiClass(
            name,
            json["inherits"] as? String,
            methods,
            properties,
            json["is_refcounted"] == true,
            json["is_instantiable"] == true,
        )
    }
    return byName
}

/**
 * Every `("Class", "method", <hash>)` triple in the binding, with the file:line it came from.
 *
 * The scan is textual and deliberately wider than one call shape — `method(…)`, `ptrcall(…)` and `callText(…)` all
 * spell the same claim. A triple inside a comment still has to be true: the cheaper mistake to allow is a stale
 * number that reads as documentation, not a real call site.
 */
fun mirroredHashes(sourceRoot: File): List<MirrorClaim> {
    val pattern = Regex(""""([A-Za-z][A-Za-z0-9_]*)",\s*"([a-zA-Z_][A-Za-z0-9_]*)",\s*(\d+)L""")
    val claims = ArrayList<MirrorClaim>()
    sourceRoot.walkTopDown().filter { it.isFile && it.extension == "kt" }.forEach { file ->
        file.readLines().forEachIndexed { index, line ->
            for (match in pattern.findAll(line)) {
                claims.add(
                    MirrorClaim(
                        "${file.name}:${index + 1}",
                        match.groupValues[1],
                        match.groupValues[2],
                        match.groupValues[3].toLong(),
                    ),
                )
            }
        }
    }
    return claims
}

/**
 * The member names the hand-written wrappers already own, keyed by the wrapper class that declares them.
 *
 * Harvested rather than listed, so the day someone writes `fun Node.get_child(…)` by hand the generator stops
 * emitting its own spelling of it. Two properties of the harvest matter:
 *  * **Declarations only.** The first version matched every `val` in these files, so a local named `text` inside
 *    some getter deleted `Label.text` from the generated surface — and the report blamed a wrapper that never had
 *    the member. A class-body member (this repository's four-space indent) counts; a body line does not.
 *  * **Per class, not global.** `StringName.text` and `Vector2.x` are real members but cannot shadow anything a
 *    `Label` wrapper declares, so [occupiedNames] collects only the classes on the receiver's own Kotlin
 *    supertype chain. `rotation` on `Node2D` still keeps `rotation` off `CanvasItem`, which is the case the rule
 *    exists for.
 */
fun handWrittenMemberNames(scriptingDir: File): Map<String, Set<String>> {
    val member = Regex(
        """^ {4}(?:(?:open|override|final|abstract|internal|private|protected|inline|operator|lateinit|suspend)\s+)*""" +
            """(?:fun|val|var)\s+(?:<[^>]*>\s+)?([A-Za-z_][A-Za-z0-9_]*)""",
    )
    val declaration = Regex("""^(?:@\w+\s+)*(?:open |abstract |sealed |data |private |internal |value )*class\s+(\w+)""")
    val names = LinkedHashMap<String, MutableSet<String>>()
    scriptingDir.listFiles { file -> file.extension == "kt" }?.forEach { file ->
        var owner: String? = null
        file.readLines().forEach { line ->
            if (!line.startsWith(" ")) {
                declaration.find(line)?.let { owner = it.groupValues[1] }
                // A primary-constructor property is a member of the class being declared, not of a body.
                if (owner != null) {
                    Regex("""(?:val|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*:""")
                        .findAll(line).forEach { names.getOrPut(owner) { HashSet() }.add(it.groupValues[1]) }
                }
            }
            if (owner != null) member.find(line)?.let { names.getOrPut(owner) { HashSet() }.add(it.groupValues[1]) }
        }
    }
    return names
}

/**
 * The names a generated member of [engineClass] may not re-declare: the members of every hand-written wrapper on
 * its Kotlin supertype chain, which is what a member actually shadows. `GodotScript` roots every wrapper, so its
 * own members ([godot.scripting.GodotScript.instanceId], `emitSignal`) are in the set for every class.
 */
fun occupiedNames(
    api: Map<String, ApiClass>,
    handWrittenMembers: Map<String, Set<String>>,
    engineClass: String,
): Set<String> {
    val names = HashSet<String>()
    handWrittenMembers["GodotScript"]?.let { names.addAll(it) }
    var current = api[engineClass]
    val seen = HashSet<String>()
    while (current != null && seen.add(current.name)) {
        val wrapper = handWrittenWrappers[current.name] ?: current.name
        if (wrapperName(current.name) != null) names.addAll(handWrittenMembers[wrapper] ?: emptySet())
        current = current.inherits?.let { api[it] }
    }
    return names
}

// --- the generation model -----------------------------------------------------------------------------

/** A member the generator decided to emit: the triple to call with, and the Kotlin shape it wears. */
class GenMethod(
    val receiver: String,
    val declaring: String,
    val engineName: String,
    val hash: Long,
    /** The dump's own `arguments.size` for this bind, emitted at the call site for `EngineCall`'s arity guard. */
    val declaredArgs: Int,
    // (P2-8 adds isStatic at the end, so every existing construction keeps its positional order.)
    val kotlinName: String,
    val parameters: List<String>,
    val writers: List<String>,
    val returnType: String?,
    /**
     * P2-3 — the answer is a reference counted object. The binding has no collector, so the reference the engine's
     * returned Variant carries has to be taken over by someone with a lifetime: the generated function gains an
     * `owner: GodotScript` first parameter, the same rule `Godot.instantiateRef` and `RefCounted.retainFor` follow,
     * and answers a wrapper that owns that reference until `release()` or the owner's death.
     */
    val ownedReturn: Boolean = false,
    /**
     * P2-8 — a static bind: no receiver. Emitted inside the wrapper's `companion object` and called with the
     * receiver id `0L`, which `NodeAccess.callGenerated` turns into a null receiver **only** for the
     * `(class, method)` pairs listed in the generated `GeneratedStaticCalls` set — so a zero-initialised wrapper
     * calling an instance method is still refused by `objectOf`, never quietly sent as a static call.
     */
    val isStatic: Boolean = false,
)

/**
 * A property read and written through an accessor pair, which is what every ClassDB property is.
 *
 * P5-298 — [channelRead] / [channelWrite] mark a side whose dump accessor the engine never published
 * (`extension_api_dump.cpp:1096` hides every non-virtual method whose name starts with `_`). That side goes through
 * `Object.get` / `Object.set` with [engineName]; `Object::get_native` and `Object::set_native`
 * (core/object/object.cpp:395, :349) forward to the very accessor the dump names, supplying the property's own
 * index, so a channel side passes no index argument. The triple keeps the property's class rather than `Object`:
 * the bind is found through the inherits chain (class_db.cpp:1103) and the receiver class test stays the one the
 * property promises.
 */
class GenProperty(
    val receiver: String,
    val kotlinName: String,
    val engineType: String,
    val getter: Pair<String, ApiMethod>,
    val setter: Pair<String, ApiMethod>?,
    val index: Long?,
    val engineName: String,
    val channelRead: Boolean,
    val channelWrite: Boolean,
    /** P5-301 — the read takes a lease for the ambient owner; see [ownedPropertyRead]. */
    val ownedRead: Boolean,
)

/**
 * One engine member as the report states it: what the dump declared, what this build did with it, and why.
 *
 * The class-level counts are a summary of this list, never a separate tally — [reconcile] re-derives them from
 * the members and fails the build when they disagree, so "the report says 171" and "the report lists 171
 * generated methods" cannot come apart. `reason` is non-null exactly for a `skipped` member (the named refusal)
 * and for a `coveredByProperty` one (which property's accessor pair it is); `kotlin` is non-null exactly for a
 * `generated` one, and spells the member with its receiver so one line names the class it landed on.
 */
class MemberReport(
    val kind: String,
    val engineName: String,
    val signature: String,
    val status: String,
    val reason: String?,
    val kotlin: String?,
)

class ClassReport(
    val name: String,
    val wrapper: String,
    val wrapperKind: String,
    val inherits: String?,
    val methodsTotal: Int,
    val methodsGenerated: Int,
    val methodsCoveredByProperty: Int,
    val methodsSkipped: Map<String, Int>,
    val propertiesTotal: Int,
    val propertiesGenerated: Int,
    val propertiesSkipped: Map<String, Int>,
    val members: List<MemberReport>,
)

class GenerationResult(
    val methods: List<GenMethod>,
    val properties: List<GenProperty>,
    val reports: List<ClassReport>,
)

fun camelCase(snake: String): String {
    val parts = snake.split('_').filter { it.isNotEmpty() }
    if (parts.isEmpty()) return snake
    return parts.first().lowercase() + parts.drop(1).joinToString("") { it.replaceFirstChar(Char::uppercase) }
}

fun isEnumLike(type: String): Boolean = type.startsWith("enum::") || type.startsWith("bitfield::")

/**
 * P5-29 — the Kotlin type an engine enum or bitfield is declared with: the value class [renderEnum] emits for it, or
 * null when it has none (an enum of a class outside the generated surface), which keeps the engine's `Long`. The
 * placement mirrors [emit]: a global enum is top-level (`Error` as `GodotError`, `Variant.Type` as `VariantType`), a
 * generated class's enum is nested (`Control.FocusMode`), a hand-written base's enum is top-level `NodeProcessMode`.
 */
/** Matrix 1.12 — (owner class, `Owner.Enum`) for each out-of-surface enum a generated member names. */
val foreignEnums: MutableSet<Pair<String, String>> by lazy { java.util.TreeSet<Pair<String, String>>(compareBy({ it.first }, { it.second })) }

fun enumKotlinType(type: String): String? {
    if (!isEnumLike(type)) return null
    val name = type.substringAfter("::")
    if (!name.contains('.')) return if (name == "Error") "GodotError" else name
    val owner = name.substringBefore('.')
    val inner = name.substringAfter('.')
    return when {
        owner == "Variant" -> "Variant$inner"
        // Matrix 1.12 — an enum of a class outside the generated surface is still typed: a top-level `OwnerInner`
        // value class, emitted into engine-foreign-enums.kt for every one a generated member names.
        owner !in apiClasses -> (owner + inner).also { foreignEnums.add(owner to name) }
        owner in handWrittenWrappers -> owner + inner
        else -> "$owner.$inner"
    }
}

/** The Kotlin wrapper name for an engine class, or null when this binding has no wrapper for it yet. */
fun wrapperName(type: String): String? =
    handWrittenWrappers[type] ?: type.takeIf { it in generatedWrappers && it !in apiSingletons }

/**
 * P2-9 — engine singletons, emitted as a Kotlin `object` named after the class: `Engine.getFramesDrawn()`. The
 * object's `instanceId` is the singleton's, resolved once through `global_get_singleton`. A singleton is never a
 * value — nothing constructs, wraps or downcasts to one — so [wrapperName] answers null for these and a member that
 * takes or answers one stays skipped with the usual "no wrapper" reason.
 */
val apiSingletons = setOf(
    "Engine", "OS", "Time", "Input", "InputMap", "ResourceLoader", "ResourceSaver",
    "ProjectSettings", "AudioServer", "DisplayServer",
    // P5-40
    "Performance", "PhysicsServer2D", "RenderingServer",
    // Matrix 1.14 — localisation, the 3D physics server and the 2D navigation server.
    "TranslationServer", "PhysicsServer3D", "NavigationServer2D",
    // Matrix 1.14 (P5-104) — the remaining runtime singletons a macOS game reaches: 3D navigation, XR, camera feeds,
    // geometry helpers, resource UIDs, theme defaults, encoding helpers, networking addresses, class reflection, the
    // debugger channel, the native menu and the text servers. Out: the editor singletons, the Java/JavaScript bridges
    // (other platforms), the `*Manager` server registries and `WorkerThreadPool` (task callbacks run off the main thread).
    "NavigationServer3D", "XRServer", "CameraServer", "Geometry2D", "Geometry3D", "ResourceUID", "ThemeDB",
    "Marshalls", "IP", "ClassDB", "EngineDebugger", "NativeMenu", "TextServerManager",
    // P5-117 — the last four: the thread pool (tasks are Callables run on worker threads), accessibility, texture
    // streaming and the navigation mesh generator.
    "WorkerThreadPool", "AccessibilityServer", "TextureStreaming", "NavigationMeshGenerator",
    // P5-164 — the editor singleton (editor processes only; see [editorApiClasses]).
    "EditorInterface",
)

// P3-2a — the classes a script class may derive from: every wrapper class there is, singletons excepted (they are
// Kotlin `object`s). `script-tables.gradle.kts` reads this at task time.
extra["scriptBaseClasses"] = listOf("Node", "Node2D", "RefCounted") + generatedWrappers.filter { it !in apiSingletons }

// Share the enum value classes this generator owns with the script-method generator.
extra["scriptEngineEnums"] = provider {
    val enums = parseEngineEnums(apiDump)
    buildMap {
        for (enum in enums.global) {
            val kotlinName = if (enum.name == "Error") "GodotError" else enum.name.replace(".", "")
            put("godot.api.$kotlinName", Triple(enum.name, enum.isBitfield, enumConstants(enum)))
        }
        for (owner in apiClasses) {
            for (enum in enums.byClass[owner].orEmpty()) {
                val inner = enum.name.replace(".", "")
                val kotlinName = if (owner in handWrittenWrappers) "$owner$inner" else "$owner.$inner"
                put("godot.api.$kotlinName", Triple("$owner.${enum.name}", enum.isBitfield, enumConstants(enum)))
            }
        }
    }
}

/** Whether an engine class's instances are reference counted, walking `inherits` because the dump states the flag once. */
fun isRefCountedClass(api: Map<String, ApiClass>, type: String): Boolean {
    var current = api[type]
    val seen = HashSet<String>()
    while (current != null && seen.add(current.name)) {
        if (current.isRefCounted) return true
        current = current.inherits?.let { api[it] }
    }
    return false
}

/**
 * The engine methods that add or drop a reference on their own receiver.
 *
 * Not generated, on purpose: [godot.scripting.RefCounted] gives a Kotlin-held reference a declared owner
 * (`retainFor`, `release`) and `Godot.instantiateRef` registers the first one. `reference()`/`init_ref()` from a
 * game script take a reference with no owner behind it, which the engine then never drops, and `unreference()` can
 * free an object a Kotlin wrapper is still holding. The read `get_reference_count()` is refused with the same
 * reason because `RefCounted.referenceCount` already answers it — one spelling per question.
 */
val refCountingMethods = setOf("reference", "unreference", "init_ref", "dispose", "get_reference_count")

/** Whether a *method*'s whole signature crosses the boundary, answering the reason it does not. */
fun methodShapeBlocker(api: Map<String, ApiClass>, method: ApiMethod): String? {
    // P5-156 — a vararg bind is generated with its fixed parameters plus `vararg args: Any?`; see [generatedMethod].
    if (method.isVirtual) return "virtual (an override, not a call)"
    if (method.isEditor) return "editor-only"
    if (method.deprecated.isNotEmpty()) return "deprecated"
    if (method.name in refCountingMethods) return "manual reference counting belongs to the wrapper"
    val type = method.returnType
    when {
        type == null -> Unit
        isValueType(type) -> Unit
        type in knownObjectTypes -> {
            if (wrapperName(type) == null) return "return $type has no wrapper yet"
            // The ownership gap, stated rather than papered over: `callGenerated` reads the returned Variant as an id
            // and destroys it, so for a reference counted answer the id outlives the only reference the engine handed
            // this side. `Object` is refused for the same reason with the class unknown. Nodes are not: the Variant
            // holds no reference on one, so the id is all the engine ever gave.
            // P2-3: a reference counted answer is now taken *while the returned Variant is alive* and registered to
            // an owner the caller names (see [GenMethod.ownedReturn]); `Object` stays refused, because with the
            // class unknown the call site cannot tell whether there is a reference to take.
            // P5-155 — `Object` is generated with an owner: whether the answer carries a reference is decided while
            // it is alive ([EngineCall.ownedObject]), owned when reference counted and id-only otherwise.
        }
        // P5-26 — Variant containers as answers: read through the Variant path into Kotlin collections.
        isContainerResult(type) -> Unit
        // P5-155 — a Callable answer is kept for an owner ([EngineCall.heldCallable]).
        type == "Callable" || type == "EditorInterface" -> Unit
        else -> return "return type $type"
    }
    for (argument in method.arguments) {
        when {
            isValueType(argument.type) -> Unit
            // P5-117 — a Callable *argument* crosses as the Variant the wrapper stands for (a handout, a retained or
            // a borrowed copy), the writer `Callable.callWith`/`bind` already use. A Callable *answer* stays skipped:
            // it would need an owner to hold it past the call.
            argument.type == "Callable" || argument.type == "Signal" -> Unit
            // P5-137 — an Array / Dictionary / typedarray argument whose elements have a Kotlin spelling crosses as a
            // List / Map built into the engine's container by the Variant path (a typed parameter is assigned from it
            // by the engine, which checks every element).
            containerArgumentType(argument.type) != null -> Unit
            argument.type in knownObjectTypes -> {
                if (wrapperName(argument.type) == null) {
                    return "argument ${argument.name}: ${argument.type} has no wrapper yet"
                }
            }
            else -> return "argument ${argument.name}: ${argument.type}"
        }
    }
    return null
}

/** An engine default literal in Kotlin form, or null when there is none or it cannot be spelled here. */
/**
 * Matrix 1.2 (P5-137) — the Kotlin element spelling of a container *argument*'s element, or null when the element has
 * none: scalars, text, names, math structs, RID, NodePath, a wrapped engine class, a Dictionary, or a Packed array.
 */
fun containerArgumentElement(type: String): String? = when {
    type in apiScalarToKotlin -> apiScalarToKotlin.getValue(type)
    type == "StringName" -> "godot.scripting.StringName"
    type == "NodePath" -> "godot.scripting.NodePath"
    type == "RID" -> "godot.scripting.RID"
    type == "Dictionary" -> "Map<String, Any?>"
    type == "Array" -> "List<Any?>"
    type == "Variant" -> "Any?"
    type in apiPackedTypes -> apiPackedTypes.getValue(type).first
    type in apiMathTypes -> "godot.scripting.$type"
    type in knownObjectTypes -> wrapperName(type)
    else -> null
}

/**
 * P5-332 — the Kotlin element type of a `typedarray::E` *answer*, or null when the read path does not produce it.
 *
 * C# declares `Godot.Collections.Array<E>` for every typed array the dump names (bindings_generator.cpp:5012-5020,
 * appended to the property type at :2785 and the argument type at :2924); this binding erased all of them to
 * `List<Any?>`. The element spelling is the argument one ([containerArgumentElement]) because the write and the read
 * agree on it — except for the three kinds they do not: the container walk answers text for a `StringName`
 * (GodotContainers.kt:987-988), a base `GodotObject` for an object (:995-997, `GodotObject.wrap` at Node.kt:87), and
 * `Any?` for a `Variant`, which is the erasure already. Declaring those would promise a type the read cannot keep.
 */
fun typedArrayAnswerElement(type: String): String? =
    if (type == "StringName" || type == "Variant" || type in knownObjectTypes) null else containerArgumentElement(type)

/** P5-137 — the Kotlin parameter type of an `Array`, `Dictionary` or `typedarray::X` argument, or null. */
fun containerArgumentType(type: String): String? = when {
    type == "Array" -> "List<Any?>"
    type == "Dictionary" -> "Map<String, Any?>"
    type.startsWith("typedarray::") -> containerArgumentElement(type.removePrefix("typedarray::"))?.let { "List<$it>" }
    else -> null
}

fun kotlinDefault(type: String, literal: String?): String? = when {
    literal == null -> null
    type == "bool" && (literal == "true" || literal == "false") -> literal
    type == "int" && literal.matches(Regex("-?\\d+")) -> "${literal}L"
    // The dump writes a whole-number real as `0`, which in Kotlin is an Int; a Double parameter needs the point.
    type == "float" && literal.matches(Regex("-?\\d+")) -> "${literal}.0"
    type == "float" && literal.matches(Regex("-?\\d+\\.\\d+")) -> literal
    // A `$` inside an engine default would read as a Kotlin string template, and a backslash as an escape; the
    // dump has neither today, and a parameter without a default is cheaper than a mis-transcribed one.
    type == "String" && literal.matches(Regex(""""[^"\\$]*"""")) -> literal
    type == "StringName" && literal.matches(Regex("""&?"[^"\\$]*"""")) -> "StringName(${literal.removePrefix("&")})"
    type in knownObjectTypes && literal == "null" -> "null"
    // P2-4 — `Vector2(0, 0)`, `Color(1, 1, 1, 1)`, `Transform2D(1, 0, 0, 1, 0, 0)`: transcribed only when the dump's
    // component count is exactly the Kotlin flat constructor's and every component is a plain number. Anything else
    // leaves the parameter required, which is safe: the arity guard demands every declared argument anyway.
    type in apiMathTypes -> mathDefault(type, literal)
    // P2-6 — an enum/bitfield default is the engine's integer, as the dump writes it.
    isEnumLike(type) && literal.matches(Regex("-?\\d+")) ->
        enumKotlinType(type)?.let { "$it(${literal}L)" } ?: "${literal}L"
    // P2-7 — an empty Packed array and a literal NodePath.
    type in apiPackedTypes && literal == "$type()" -> "emptyList()"
    // P2-8 — a Variant parameter defaulted to nothing.
    type == "Variant" && literal == "null" -> "null"
    type == "Variant" && literal.toLongOrNull() != null -> "${literal.toLong()}L"
    type == "RID" && literal == "RID()" -> "godot.scripting.RID(0L)"
    type == "Callable" && literal == "Callable()" -> "null"
    type == "NodePath" && literal.matches(Regex("""NodePath\("[^"\\$]*"\)""")) -> "godot.scripting.$literal"
    // P5-137 — an empty container default (`[]`, `Array[RID]([])`, `{}`).
    containerArgumentType(type) != null && (literal == "[]" || literal.matches(Regex("""Array\[[A-Za-z0-9_]+]\(\[]\)"""))) -> "emptyList()"
    type == "Dictionary" && literal == "{}" -> "emptyMap()"
    else -> null
}

fun mathDefault(type: String, literal: String): String? {
    val (count, integer) = apiMathTypes.getValue(type)
    val match = Regex("""^$type\((.*)\)$""").find(literal) ?: return null
    val parts = match.groupValues[1].split(",").map { it.trim() }
    if (parts.size != count) return null
    val written = parts.map { part ->
        when {
            integer && part.matches(Regex("-?\\d+")) -> part
            !integer && part.matches(Regex("-?\\d+")) -> "$part.0"
            !integer && part.matches(Regex("-?\\d+\\.\\d+(e-?\\d+)?")) -> part
            else -> return null
        }
    }
    return "godot.scripting.$type(${written.joinToString(", ")})"
}

fun sArgFor(type: String, expression: String, nullable: Boolean): String = when {
    type in apiMathTypes -> "godot.binding.mathSArg($expression)"
    // P2-6 — an enum or bitfield crosses as the engine's int64, the shape its Variant has (`Variant::INT`).
    isEnumLike(type) -> if (enumKotlinType(type) != null) "SArg.Number($expression.value)" else "SArg.Number($expression)"
    type == "PackedByteArray" || type == "PackedInt32Array" ->
        "godot.binding.packedIntegerSArg(${packedEnum(type)}, $expression)"
    type in apiPackedTypes -> "godot.binding.packedSArg(${packedEnum(type)}, $expression)"
    type == "NodePath" -> "godot.binding.nodePathSArg($expression)"
    type == "Variant" -> "godot.binding.variantSArg($expression)"
    type == "Callable" -> if (nullable) "if ($expression == null) SArg.EmptyCallable else SArg.CallableArg($expression)"
        else "SArg.CallableArg($expression)"
    type == "Signal" -> "SArg.SignalValue($expression)"
    type == "typedarray::Array" -> "godot.binding.arrayRowsSArg($expression)"
    type == "typedarray::PackedByteArray" || type == "typedarray::PackedInt32Array" ->
        "godot.binding.packedIntegerRowsSArg(${packedEnum(type.removePrefix("typedarray::"))}, $expression)"
    type.startsWith("typedarray::") && type.removePrefix("typedarray::") in apiPackedTypes ->
        "godot.binding.packedRowsSArg(${packedEnum(type.removePrefix("typedarray::"))}, $expression)"
    containerArgumentType(type) != null -> "godot.binding.variantSArg($expression)"
    type == "RID" -> "godot.binding.ridSArg($expression)"
    type == "bool" -> "SArg.Flag($expression)"
    type == "int" -> "SArg.Number($expression)"
    type == "float" -> "SArg.Decimal($expression)"
    type == "String" -> "SArg.Text($expression)"
    type == "StringName" -> "SArg.Name($expression.text)"
    // A parameter the dump defaults to `null` is the one shape that may be handed nothing, and a NIL Variant is
    // what the engine's own `ERR_FAIL_NULL` guards read. Anything else is a live wrapper or a refusal.
    nullable -> "if ($expression == null) SArg.Nil else SArg.Object($expression.instanceId)"
    else -> "SArg.Object($expression.instanceId)"
}

/** The Kotlin type an argument is declared with; an object the dump defaults to `null` is nullable. */
fun kotlinParameterType(type: String, defaultLiteral: String?): String = apiScalarToKotlin[type]
    ?: apiMathTypes[type]?.let { "godot.scripting.$type" }
    ?: apiPackedTypes[type]?.first ?: (if (type == "NodePath") "godot.scripting.NodePath" else null)
    ?: (if (type == "Variant") "Any?" else null) ?: (if (type == "RID") "godot.scripting.RID" else null)
    ?: (if (type == "Callable") "godot.scripting.Callable" else null)
    ?: (if (type == "Signal") "godot.scripting.GodotSignal" else null)
    ?: containerArgumentType(type)
    ?: if (isEnumLike(type)) (enumKotlinType(type) ?: "Long") else if (defaultLiteral == "null") "${wrapperName(type)}?" else "${wrapperName(type)}"

/**
 * P5-26 — an engine `Dictionary`, `Array` or `typedarray::X` answer, read through the same Variant path a `Variant`
 * answer takes (`EngineCall.variant`, which already turns ARRAY into a `List` and DICTIONARY into a `Map`, RID/NodePath/
 * math/object elements included). A RefCounted element has no owner to take its reference and is refused at the
 * call with that reason, exactly as for a `Variant` answer.
 */
/** The `typedarray::X` spellings, for a `when` over the answer type (a `when` branch cannot call a predicate). */
object TypedArrayResults {
    operator fun contains(type: String?): Boolean = type != null && type.startsWith("typedarray::")
}

fun isContainerResult(type: String): Boolean = type == "Dictionary" || type == "Array" || type.startsWith("typedarray::")

/**
 * P5-144 — why a container *property* stays out, or null when it is generated. A typed array whose element has no
 * Kotlin spelling (the dump's resource-hint forms such as `typedarray::24/17:Font`, nested arrays, Packed elements)
 * keeps the old reason; a typed array of a reference counted class is refused because every read would hand out
 * references with no owner to hold them (the same gap a RefCounted property states).
 */
fun containerPropertyBlocker(api: Map<String, ApiClass>, type: String): String? {
    if (!type.startsWith("typedarray::")) return null
    // P5-301 — reference counted elements no longer refuse. The read takes one lease per element for the ambient
    // owner, all of them or none (`EngineCall.ownedRefList`), which is the rule the accessor's `getX(owner)` already
    // applied; property syntax now reaches the same owner through `ScriptOwner` instead of a parameter.
    if (resourceHintElement(api, type) != null) return null
    val element = type.removePrefix("typedarray::")
    if (containerArgumentElement(element) == null) return "type $type"
    return null
}

/**
 * P5-301 — does this property's read hand back a reference the engine's Variant alone owns?
 *
 * A property read *is* a return value, so this is the same question [methodShapeBlocker] asks of a method's answer,
 * and it decides whether the generated getter takes a lease for the ambient owner. The shapes are the class itself
 * being reference counted, and a typed array whose elements are — including the resource-hint spelling
 * `typedarray::24/17:X`, which [resourceHintElement] already resolves only for reference counted classes.
 *
 * P5-302 — the two answers whose class is unknown until read are owned too, mirroring the method side's `owned`
 * decision exactly: `Callable` is copied into a hold for the owner ([EngineCall.heldCallable]) and `Object` is
 * decided while the Variant is alive ([EngineCall.ownedObject]: reference counted gets a ticket, else id-only).
 */
fun ownedPropertyRead(api: Map<String, ApiClass>, type: String): Boolean {
    if (type == "Callable" || type == "Object") return true
    if (type in knownObjectTypes) return isRefCountedClass(api, type)
    if (!type.startsWith("typedarray::")) return false
    if (resourceHintElement(api, type) != null) return true
    val element = type.removePrefix("typedarray::")
    return element in knownObjectTypes && isRefCountedClass(api, element)
}

/**
 * P5-150 — the element class of a `typedarray::X` answer whose elements are reference counted (and wrapped), or null.
 * Such an answer is generated like a single reference counted return: an `owner` parameter, every element's
 * reference taken for it. The resource-hint spelling `typedarray::24/17:X` is a *property* type only; its accessors
 * answer the plain `typedarray::X`.
 */
fun ownedListElement(api: Map<String, ApiClass>, type: String): String? {
    if (!type.startsWith("typedarray::")) return null
    val element = type.removePrefix("typedarray::")
    if (element !in knownObjectTypes || wrapperName(element) == null || !isRefCountedClass(api, element)) return null
    return element
}

/** P5-150 — the reference counted, wrapped element class of a resource-hint array type `typedarray::24/17:X`, or null. */
fun resourceHintElement(api: Map<String, ApiClass>, type: String): String? {
    // Inspector exclusions (for example InputEvent,-InputEventShortcut) narrow editor selection.
    // The positive class still describes the ownership and wrapper type of the accessor elements.
    val match = Regex("""^typedarray::24/17:([A-Za-z0-9_]+)(?:,-[A-Za-z0-9_]+)*$""").find(type) ?: return null
    val element = match.groupValues[1]
    if (element !in knownObjectTypes || wrapperName(element) == null || !isRefCountedClass(api, element)) return null
    return element
}

/**
 * P5-301 — the reference counted element class a resource-hint declaration names, in either dump spelling.
 *
 * `typedarray::24/17:X` states it in the type (`Shortcut.events`). A bare `X` states it in the hint while the
 * accessor answers a container: `openxr_action_map.cpp:40` registers `Variant::ARRAY` with
 * `PROPERTY_HINT_RESOURCE_TYPE`, so the declaration names the *element*, not the property. Both are arrays.
 */
fun hintedArrayElement(api: Map<String, ApiClass>, declaration: String, accessorType: String?): String? {
    resourceHintElement(api, declaration)?.let { return it }
    if (declaration !in knownObjectTypes || wrapperName(declaration) == null ||
        !isRefCountedClass(api, declaration)
    ) return null
    if (accessorType != "Array" && accessorType?.startsWith("typedarray::") != true) return null
    return declaration
}

/** P5-150 — [method] with its plain `Array` answer or single `Array` argument spelled as [typed]; otherwise unchanged. */
fun withHintedArray(method: ApiMethod, typed: String): ApiMethod = when {
    method.returnType == "Array" && method.arguments.isEmpty() -> ApiMethod(
        method.name, method.hash, method.arguments, typed, method.isVararg, method.isStatic, method.isVirtual,
        method.isEditor, method.isConst, method.deprecated,
    )
    method.returnType == null && method.arguments.size == 1 && method.arguments[0].type == "Array" -> ApiMethod(
        method.name, method.hash, listOf(ApiArg(method.arguments[0].name, typed, method.arguments[0].default)), null,
        method.isVararg, method.isStatic, method.isVirtual, method.isEditor, method.isConst, method.deprecated,
    )
    else -> method
}

// GraphEdit is the only Dictionary array property with this raw hint in the pinned API.
val graphConnectionsHint = "typedarray::27/0:"

/** Typed Dictionary hints in the pinned dump whose value types need no owner. */
val typedDictionaryShapes = mapOf(
    "typeddictionary::int;String" to ("Long, String" to "INT,STRING"),
    "typeddictionary::Color;Color" to ("godot.scripting.Color, godot.scripting.Color" to "COLOR,COLOR"),
)

fun typedDictionaryWriter(type: String, expression: String): String {
    val builtins = typedDictionaryShapes.getValue(type).second.split(",")
        .joinToString(", ") { "godot.gdext.GDEXTENSION_VARIANT_TYPE_$it" }
    return "godot.binding.typedDictionarySArg($expression, $builtins)"
}

/** The Kotlin type a return value or property is declared with. Objects are nullable; the dump promises less. */
fun kotlinResultType(type: String, owned: Boolean = false): String? =
    if (owned && type.startsWith("typedarray::")) "List<${wrapperName(type.removePrefix("typedarray::"))}?>" else
    if (owned && type == "Object") "godot.scripting.GodotObject?" else
    if (type == "Callable") "godot.scripting.Callable?" else
    if (type == "EditorInterface") "EditorInterface?" else
    apiScalarToKotlin[type] ?: apiMathTypes[type]?.let { "godot.scripting.$type" }
        ?: (if (isEnumLike(type)) (enumKotlinType(type) ?: "Long") else null) ?: apiPackedTypes[type]?.first
        ?: (if (type == "NodePath") "godot.scripting.NodePath" else null) ?: (if (type == "Variant") "Any?" else null)
        ?: (if (type == "RID") "godot.scripting.RID" else null)
        ?: (if (type == "Dictionary") "Map<Any?, Any?>" else null)
        ?: typedDictionaryShapes[type]?.first?.let { "Map<$it>" }
        ?: (if (type == graphConnectionsHint) "List<godot.scripting.GraphConnection>" else null)
        // P5-332 — a typed array declares its element, the way C#'s Array<T> does; only the kinds the read path
        // cannot produce (StringName, an object class, Variant) keep the erased spelling below.
        ?: (if (type.startsWith("typedarray::")) {
            typedArrayAnswerElement(type.removePrefix("typedarray::"))?.let { "List<$it>" }
        } else null)
        ?: (if (type == "Array" || type.startsWith("typedarray::")) "List<Any?>" else null)
        ?: wrapperName(type)?.plus("?")

fun resolveMethod(api: Map<String, ApiClass>, from: String, name: String): Pair<String, ApiMethod>? {
    var current: String? = from
    while (current != null) {
        val found = api[current]?.methods?.firstOrNull { it.name == name }
        if (found != null) return current to found
        current = api[current]?.inherits
    }
    return null
}

/** Indexed properties carry the engine's own integer index as their first accessor argument. */
fun propertyAccessorFits(accessor: ApiMethod, index: Long?, valueArguments: Int): Boolean =
    !accessor.isVararg && !accessor.isStatic && !accessor.isVirtual && !accessor.isEditor &&
        accessor.deprecated.isEmpty() &&
        accessor.arguments.size == valueArguments + (if (index == null) 0 else 1) &&
        (index == null || accessor.arguments.first().type == "int" || isEnumLike(accessor.arguments.first().type))

fun getterFits(property: ApiProperty, accessor: ApiMethod): Boolean =
    propertyAccessorFits(accessor, property.index, 0) &&
        (accessor.returnType == property.type || (property.type == "int" && isEnumLike(accessor.returnType ?: "")) ||
            (property.type in typedDictionaryShapes && accessor.returnType == "Dictionary") ||
            (property.type == graphConnectionsHint && accessor.returnType == "typedarray::Dictionary"))

fun setterFits(property: ApiProperty, accessor: ApiMethod): Boolean =
    propertyAccessorFits(accessor, property.index, 1) &&
        (accessor.arguments.last().type == property.type ||
            (property.type == "int" && isEnumLike(accessor.arguments.last().type)) ||
            (property.type in typedDictionaryShapes && accessor.arguments.last().type == "Dictionary") ||
            (property.type == graphConnectionsHint && accessor.arguments.last().type == "typedarray::Dictionary"))

/** Font resources and TextServer share OpenType dictionaries with both integer tags and text names. */
fun writesOpenTypeDictionary(declaring: String, method: String): Boolean = when (declaring) {
    "TextServer" -> method == "font_set_variation_coordinates" || method == "font_set_opentype_feature_overrides"
    "FontFile" -> method == "set_variation_coordinates"
    "FontVariation" -> method == "set_variation_opentype" || method == "set_opentype_features"
    else -> false
}

// Use the native width from the pinned API dump. Variant INT and Kotlin Long can both carry
// any 64-bit pattern, so 64-bit bindings must keep that transport unchanged.
private val checkedIntegerRanges = mapOf(
    "int8" to (Byte.MIN_VALUE.toLong() to Byte.MAX_VALUE.toLong()),
    "uint8" to (0L to UByte.MAX_VALUE.toLong()),
    "int16" to (Short.MIN_VALUE.toLong() to Short.MAX_VALUE.toLong()),
    "uint16" to (0L to UShort.MAX_VALUE.toLong()),
    "int32" to (Int.MIN_VALUE.toLong() to Int.MAX_VALUE.toLong()),
    "uint32" to (0L to UInt.MAX_VALUE.toLong()),
    "char32" to (0L to UInt.MAX_VALUE.toLong()),
)

fun checkedIntegerArgument(declaring: String, argument: ApiArg, name: String): String? {
    if (argument.type != "int") return null
    val (minimum, maximum) = checkedIntegerRanges[argument.meta] ?: return null
    return "godot.binding.checkedIntegerSArg($name, ${minimum}L, ${maximum}L, \"$declaring $name\", \"${argument.meta}\")"
}

fun checkedFloatArgument(declaring: String, argument: ApiArg, name: String): String? =
    if (argument.type == "float" && argument.meta == "float")
        "godot.binding.checkedFloat32SArg($name, \"$declaring $name\")"
    else null

// Methods that clear a slot or restore a fallback when given an empty native Ref.
private val nullableRefSetters = mapOf(
    "SceneTree" to mapOf("set_multiplayer" to (0 to "MultiplayerAPI")),
    "SkeletonProfile" to mapOf("set_texture" to (1 to "Texture2D")),
    "SpringBoneSimulator3D" to mapOf(
        "set_radius_damping_curve" to (1 to "Curve"),
        "set_stiffness_damping_curve" to (1 to "Curve"),
        "set_drag_damping_curve" to (1 to "Curve"),
        "set_gravity_damping_curve" to (1 to "Curve"),
    ),
    "BoneTwistDisperser3D" to mapOf("set_damping_curve" to (1 to "Curve")),
    "MeshLibrary" to mapOf(
        "set_item_mesh" to (1 to "Mesh"),
        "set_item_navigation_mesh" to (1 to "NavigationMesh"),
        "set_item_preview" to (1 to "Texture2D"),
    ),
    "Mesh" to mapOf("surface_set_material" to (1 to "Material")),
    "MeshInstance3D" to mapOf("set_surface_override_material" to (1 to "Material")),
    "SurfaceTool" to mapOf("set_material" to (0 to "Material")),
    "MeshDataTool" to mapOf("set_material" to (0 to "Material")),
    "ImporterMesh" to mapOf("set_surface_material" to (1 to "Material")),
    "BaseMaterial3D" to mapOf("set_texture" to (1 to "Texture2D")),
    "ParticleProcessMaterial" to mapOf("set_param_texture" to (1 to "Texture2D")),
    "CPUParticles2D" to mapOf("set_param_curve" to (1 to "Curve")),
    "CPUParticles3D" to mapOf("set_param_curve" to (1 to "Curve")),
    "Shader" to mapOf("set_default_texture_parameter" to (1 to "Texture")),
    "Decal" to mapOf("set_texture" to (1 to "Texture2D")),
    "OptionButton" to mapOf(
        "add_icon_item" to (0 to "Texture2D"),
        "set_item_icon" to (1 to "Texture2D"),
    ),
    "ItemList" to mapOf("set_item_icon" to (1 to "Texture2D")),
    "RichTextLabel" to mapOf("update_image" to (2 to "Texture2D")),
    "PopupMenu" to mapOf("set_item_icon" to (1 to "Texture2D")),
    "TextEdit" to mapOf("set_line_gutter_icon" to (2 to "Texture2D")),
    "EditorPlugin" to mapOf("set_dock_tab_icon" to (1 to "Texture2D")),
    "Theme" to mapOf(
        "set_icon" to (2 to "Texture2D"),
        "set_font" to (2 to "Font"),
        "set_stylebox" to (2 to "StyleBox"),
        "set_sound" to (2 to "AudioStream"),
    ),
    "GraphNode" to mapOf(
        "set_slot_custom_icon_left" to (1 to "Texture2D"),
        "set_slot_custom_icon_right" to (1 to "Texture2D"),
    ),
    "TabBar" to mapOf(
        "set_tab_icon" to (1 to "Texture2D"),
        "set_tab_button_icon" to (1 to "Texture2D"),
    ),
    "TabContainer" to mapOf(
        "set_tab_icon" to (1 to "Texture2D"),
        "set_tab_button_icon" to (1 to "Texture2D"),
    ),
    "AnimatedTexture" to mapOf("set_frame_texture" to (1 to "Texture2D")),
    "SpriteFrames" to mapOf(
        "add_frame" to (1 to "Texture2D"),
        "set_frame" to (2 to "Texture2D"),
    ),
    "TreeItem" to mapOf(
        "set_custom_font" to (1 to "Font"),
        "set_custom_stylebox" to (1 to "StyleBox"),
        "set_icon" to (1 to "Texture2D"),
        "set_icon_overlay" to (1 to "Texture2D"),
    ),
    "AudioStreamRandomizer" to mapOf(
        "add_stream" to (1 to "AudioStream"),
        "set_stream" to (1 to "AudioStream"),
    ),
    "AudioStreamPlaylist" to mapOf("set_list_stream" to (1 to "AudioStream")),
    "AudioStreamSynchronized" to mapOf("set_sync_stream" to (1 to "AudioStream")),
    "TileSet" to mapOf("set_physics_layer_physics_material" to (1 to "PhysicsMaterial")),
    "TileData" to mapOf(
        "set_navigation_polygon" to (1 to "NavigationPolygon"),
        "set_occluder" to (1 to "OccluderPolygon2D"),
        "set_occluder_polygon" to (2 to "OccluderPolygon2D"),
    ),
)

fun generatedMethod(
    receiver: String, declaring: String, method: ApiMethod, kotlinName: String, ownedReturn: Boolean = false,
    clearableObject: Boolean = false,
): GenMethod {
    val parameters = ArrayList<String>()
    val writers = ArrayList<String>()
    if (ownedReturn) parameters.add("owner: godot.scripting.GodotScript")
    method.arguments.forEachIndexed { index, argument ->
        val literal = kotlinDefault(argument.type, argument.default)
        val candidate = camelCase(argument.name).ifEmpty { "arg$index" }
        val name = if (candidate in reservedKotlinNames || parameters.any { it.startsWith("$candidate:") }) "arg$index" else candidate
        // P5-145 — the setter of a property refused only for being reference counted is the one way to write that
        // property, and `null` is how the engine clears it (`sprite.texture = null` in GDScript, C#'s nullable
        // reference). GLTFState::append_gltf_node explicitly documents a null source scene node during imports.
        // EditorData::add_custom_type retains the script and accepts an empty icon reference.
        // The inspector entry points interpret a null target as clearing their current inspection.
        val nullableObject = (clearableObject && argument.type in knownObjectTypes) ||
            (declaring == "GLTFState" && method.name == "append_gltf_node" &&
                index == 1 && argument.name == "godot_scene_node" && argument.type == "Node") ||
            (nullableRefSetters[declaring]?.get(method.name) == (index to argument.type)) ||
            (declaring == "EditorPlugin" && method.name == "add_custom_type" &&
                index == 3 && argument.name == "icon" && argument.type == "Texture2D") ||
            (index == 0 && argument.name == "object" && argument.type == "Object" &&
                ((declaring == "EditorInterface" && method.name == "inspect_object") ||
                    (declaring == "EditorInspector" && method.name == "edit") ||
                    (declaring == "EditorProperty" && method.name == "set_object_and_property"))) ||
            (declaring == "EditorInterface" && method.name == "edit_node" &&
                index == 0 && argument.name == "node" && argument.type == "Node") ||
            (declaring == "EditorProperty" && index == 0 && argument.type == "Control" &&
                ((method.name == "set_bottom_editor" && argument.name == "editor") ||
                    (method.name == "set_label_reference" && argument.name == "control")))
        val nullableCallable = argument.type == "Callable" && (argument.default == "Callable()" ||
            (declaring == "MultiplayerSpawner" && method.name == "set_spawn_function") ||
            (declaring == "SceneMultiplayer" && method.name == "set_auth_callback"))
        // The dump spells these LOD parameters as plain Dictionary. The native engine uses numeric distance keys.
        val meshLods = argument.name == "lods" && argument.type == "Dictionary" &&
            ((declaring == "ArrayMesh" && method.name == "add_surface_from_arrays") ||
                (declaring == "ImporterMesh" && method.name == "add_surface") ||
                (declaring == "RenderingServer" && method.name == "mesh_add_surface_from_arrays"))
        val openTypeDictionary = argument.type == "Dictionary" && writesOpenTypeDictionary(declaring, method.name)
        // Both texture-slot methods accept a native enum backed by int32; a wide Variant value can alias slot zero.
        val checkedTextureSlot = index == 0 && method.name == "set_texture" &&
            ((declaring == "BaseMaterial3D" && argument.type == "enum::BaseMaterial3D.TextureParam") ||
                (declaring == "Decal" && argument.type == "enum::Decal.DecalTexture"))

        val kotlinType = when {
            nullableObject -> "${wrapperName(argument.type)}?"
            meshLods || openTypeDictionary -> "Map<out Any, Any?>"
            nullableCallable -> "godot.scripting.Callable?"
            else -> kotlinParameterType(argument.type, argument.default)
        }
        parameters.add(if (literal != null) "$name: $kotlinType = $literal" else "$name: $kotlinType")
        writers.add(when {
            meshLods -> "godot.binding.meshLodsSArg($name)"
            openTypeDictionary -> "godot.binding.fontOpenTypeSArg($name)"
            checkedTextureSlot ->
                "godot.binding.checkedIntegerSArg($name.value, -2147483648L, 2147483647L, \"$declaring $name\", \"int32\")"

            index == 0 && argument.type == "Variant" &&
                ((declaring == "FileAccess" && method.name == "store_var") ||
                    (declaring in setOf("StreamPeer", "PacketPeer") && method.name == "put_var")) ->
                "godot.binding.serializedVariantSArg($name)"
            else -> checkedIntegerArgument(declaring, argument, name)
                ?: checkedFloatArgument(declaring, argument, name)
                ?: sArgFor(argument.type, name, nullableObject || nullableCallable || argument.default == "null")
        })
    }
    // P5-156 — a vararg bind's extra arguments are Kotlin values written through the Variant path (the same writer a
    // `Variant` parameter uses); the declared count is emitted as `-(fixed + 1)`, which [godot.binding.NodeAccess]'s
    // arity guard reads as "at least `fixed`" for exactly these binds.
    if (method.isVararg) {
        parameters.add("vararg args: Any?")
        writers.add("*args.map { godot.binding.variantSArg(it) }.toTypedArray()")
    }
    return GenMethod(
        receiver, declaring, method.name, method.hash,
        if (method.isVararg) -(method.arguments.size + 1) else method.arguments.size, kotlinName, parameters, writers,
        method.returnType, ownedReturn, method.isStatic,
    )
}

/**
 * Decide every class once: what to emit, and the reason for everything refused.
 *
 * Properties are decided first, and the accessor pair a generated property covers is then *not* emitted as a
 * method — `set_text`/`get_text` become `Label.text` and nothing else. When the property itself is refused (a
 * hand-written name, an unsupported type) both methods stay candidates, so a refusal here never takes the last
 * route to the engine's value away.
 */
/**
 * The dump's own spelling of one method, and the rule both this build and `dev.py verify-coverage` digest.
 *
 * Every field that can decide a skip is in the line — the argument types and defaults, the return type, the
 * compatibility hash, and the flags (`methodShapeBlocker` reads each of them) — so two dumps that differ in
 * anything the generator looks at differ here too. The line is sorted per class and the classes follow
 * [apiClasses], which is what makes the digest reproducible in a second implementation.
 */
fun signatureOf(className: String, method: ApiMethod): String {
    val flags = listOfNotNull(
        "const".takeIf { method.isConst },
        "deprecated".takeIf { method.deprecated.isNotEmpty() },
        "editor".takeIf { method.isEditor },
        "static".takeIf { method.isStatic },
        "vararg".takeIf { method.isVararg },
        "virtual".takeIf { method.isVirtual },
    )
    return "method $className.${method.name}(" +
        method.arguments.joinToString(", ") { argument ->
            val width = argument.meta?.takeIf { argument.type == "int" }
            argument.type + (width?.let { "[$it]" } ?: "") + " " + argument.name +
                (argument.default?.let { " = $it" } ?: "")
        } +
        "): " + (method.returnType ?: "void") + " #" + method.hash +
        (if (flags.isEmpty()) "" else " [" + flags.joinToString(",") + "]")
}

/** The same for one declared property: its type and the accessor pair behind it. */
fun signatureOf(className: String, property: ApiProperty): String =
    "property $className.${property.name}: ${property.type}" +
        " get=${property.getter ?: "-"} set=${property.setter ?: "-"}" +
        (property.index?.let { " index=$it" } ?: "")

/** The Kotlin declaration a generated method really got, spelled with its receiver. */
fun kotlinSignatureOf(member: GenMethod): String {
    val returnType = kotlinResultType(member.returnType ?: "", member.ownedReturn)
    val target = if (member.isStatic && member.declaring == "Node") "${member.receiver}.Companion" else member.receiver
    return "fun $target.${member.kotlinName}(${member.parameters.joinToString(", ")})" +
        (if (returnType == null) "" else ": $returnType")
}

/**
 * The one Kotlin type a property declares for both directions. P5-332 — the answer type and the writer's container
 * type now agree on every row shape (`typedarray::PackedByteArray` is `List<List<Long>>` either way), so the read
 * declaration is the single source and the writer keeps using [containerArgumentType] through [sArgFor].
 */
fun propertyKotlinType(property: GenProperty): String = kotlinResultType(property.engineType, property.ownedRead)!!

/** The Kotlin declaration a generated property really got: `val`/`var` is the dump's own accessor pair. */
fun kotlinSignatureOf(property: GenProperty): String =
    (if (property.setter == null) "val " else "var ") + property.receiver + "." + property.kotlinName +
        ": " + propertyKotlinType(property)

fun buildModel(api: Map<String, ApiClass>, handWrittenMembers: Map<String, Set<String>>): GenerationResult {
    val methods = ArrayList<GenMethod>()
    val properties = ArrayList<GenProperty>()
    val reports = ArrayList<ClassReport>()
    // P5-298 — the engine's own property channel, for an accessor the dump names but never publishes.
    val channelGet = api.getValue("Object").methods.first { it.name == "get" }
    val channelSet = api.getValue("Object").methods.first { it.name == "set" }

    for (className in apiClasses) {
        val engine = api[className] ?: error("the pinned dump has no class $className")
        val receiver = handWrittenWrappers[className] ?: className
        val occupied = occupiedNames(api, handWrittenMembers, className)
        val propertySkips = LinkedHashMap<String, Int>()
        // P5-145 — setters of properties refused for being reference counted (see [generatedMethod]).
        val clearableSetters = HashSet<String>()
        // P5-150 — accessors of a resource-hint property (`typedarray::24/17:X`, X reference counted) whose dump
        // signature is a plain `Array`: the hint is the only place the element class is stated, so those two accessors
        // are generated with `typedarray::X` (owned read, typed write). Accessor name → the typed spelling.
        val hintAccessorTypes = HashMap<String, String>()
        val members = ArrayList<MemberReport>()
        var propertiesGenerated = 0

        for (property in engine.properties.sortedBy { it.name }) {
            val kotlinName = camelCase(property.name)
            val signature = signatureOf(className, property)
            fun skipped(reason: String) {
                propertySkips.merge(reason, 1, Int::plus)
                members.add(MemberReport("property", property.name, signature, "skipped", reason, null))
            }
            // P5-299 — C# takes the property type from the accessor, never from the dump declaration
            // (`bindings_generator.cpp:2732`: `getter ? getter->return_type : setter->arguments.back()->get().type`).
            // The declaration is a hint the engine's own ADD_PROPERTY macro fills in by hand: 697 of the 4270
            // properties in the pinned dump declare a type their bound getter does not answer. Resolve the accessors
            // first, then decide the type, then the blocker: deciding the blocker from the declaration refused
            // properties the engine publishes with another type.
            val rawGetter = property.getter?.let { resolveMethod(api, className, it) }
            val rawSetter = property.setter?.let { resolveMethod(api, className, it) }
            // The declaration is kept where it states *more* than the accessor: the typed Dictionary and GraphEdit
            // hints name element types the accessor's plain `Dictionary`/`typedarray::Dictionary` drops, and a
            // channel read has no published getter to take a type from.
            // P5-29's enum rule is the same rule: an `int` declaration whose getter answers `enum::X` takes the enum,
            // so `event.keycode = Key.A` is compiler-checked.
            val declarationType = property.type
            val accessorType = rawGetter?.second?.returnType
            // P5-301 — a resource-hint declaration names an element class, so the property is an array of it and
            // both accessors are spelled with that element. Normalizing here is what lets the compatibility check
            // below compare like with like: the container blocker used to refuse these before it ever ran.
            val hintElement = hintedArrayElement(api, declarationType, accessorType)
            val hintedType = hintElement?.let { "typedarray::$it" }
            val boundGetter = rawGetter?.let { (owner, method) ->
                owner to (hintedType?.let { withHintedArray(method, it) } ?: method)
            }
            val boundSetter = rawSetter?.let { (owner, method) ->
                owner to (hintedType?.let { withHintedArray(method, it) } ?: method)
            }
            val engineType = hintedType ?: if (
                boundGetter == null || declarationType in typedDictionaryShapes ||
                declarationType == graphConnectionsHint ||
                (declarationType in knownObjectTypes && accessorType != null && isContainerResult(accessorType))
            ) declarationType else accessorType ?: declarationType
            val typed = ApiProperty(property.name, engineType, property.getter, property.setter, property.index)
            val blocker = when {
                property.getter == null -> "no getter"
                kotlinName in reservedKotlinNames -> "reserved Kotlin name"
                kotlinName in occupied -> "already on the hand-written wrapper"
                isValueType(engineType) || engineType in typedDictionaryShapes -> null
                className == "GraphEdit" && property.name == "connections" && engineType == graphConnectionsHint -> null
                engineType in knownObjectTypes && wrapperName(engineType) == null ->
                    "type $engineType has no wrapper yet"
                // The same ownership gap [methodShapeBlocker] states for a return value — and a property read *is* a
                // return value: the getter's Variant is the only reference the engine hands this side. P5-301 closed
                // it for a known reference counted class: the read takes its lease for the ambient owner
                // (`ScriptOwner`), so `collider.shape` owns its answer exactly as `getShape(owner)` does.
                // P5-302 — the two unknown-class answers close the same way: `Object` is decided while the Variant is
                // alive (`EngineCall.ownedObject`: reference counted gets a ticket, anything else is id-only) and
                // `Callable` is copied into a hold for the owner (`EngineCall.heldCallable`), each for the ambient
                // `ScriptOwner` the dispatcher mounted, exactly as the accessor's explicit-owner read does.
                engineType == "Object" || engineType == "Callable" -> null
                engineType in knownObjectTypes -> null
                // P5-144 — an Array / Dictionary / typedarray property: read through the same Variant path a container
                // answer takes (`EngineCall.array`/`dictionary`), written through the P5-137 container writer.
                isContainerResult(engineType) -> containerPropertyBlocker(api, engineType)
                else -> "type $engineType"
            }
            hintElement?.let { element ->
                property.getter?.let { hintAccessorTypes[it] = "typedarray::$element" }
                property.setter?.let { hintAccessorTypes[it] = "typedarray::$element" }
            }
            // Decided by the setter itself: one argument whose type is a reference counted class (the dump spells
            // some such properties as a hint list, `QuadMesh,BoxMesh,…`, so the property type cannot decide it).
            // P5-301 — this is a fact about the engine's own setter, not about whether the property was emitted, so
            // it holds for a generated property too: `set_mesh(null)` clears the slot exactly as `mesh = null` does,
            // and the accessor keeps the nullable argument it had while the property was refused.
            val clearableArgument = boundSetter?.second?.arguments?.singleOrNull()?.type
            if (clearableArgument != null && clearableArgument in knownObjectTypes &&
                isRefCountedClass(api, clearableArgument)
            ) {
                clearableSetters.add(property.setter!!)
            }
            if (blocker != null) {
                skipped(blocker)
                continue
            }
            // P5-298 — an accessor the dump names but the engine never published is not a hole in the surface: the
            // property channel reaches the same MethodBind. Only the missing side is routed, so a bound getter keeps
            // its own signature and its own (possibly enum) return type.
            val channelRead = boundGetter == null
            val getter = boundGetter ?: (className to channelGet)
            if (boundGetter != null && !getterFits(typed, boundGetter.second)) {
                skipped("getter ${property.getter} has an incompatible signature")
                continue
            }
            var setter: Pair<String, ApiMethod>? = null
            var channelWrite = false
            if (property.setter != null) {
                if (boundSetter == null) {
                    setter = className to channelSet
                    channelWrite = true
                } else {
                    // `bindings_generator.cpp:2723-2730` — C# refuses the whole property when the getter's return type
                    // and the setter's last argument disagree. None of the 4162 two-accessor pairs in the pinned dump does.
                    if (!setterFits(typed, boundSetter.second) ||
                        (boundGetter != null && boundGetter.second.returnType != boundSetter.second.arguments.last().type) ||
                        (property.index != null && boundGetter != null &&
                            boundGetter.second.arguments.first().type != boundSetter.second.arguments.first().type)
                    ) {
                        skipped("setter ${property.setter} has an incompatible signature")
                        continue
                    }
                    setter = boundSetter
                }
            }
            val generated = GenProperty(
                receiver, kotlinName, engineType, getter, setter, property.index,
                property.name, channelRead, channelWrite, ownedPropertyRead(api, engineType),
            )
            properties.add(generated)
            // P5-300 — the property does not swallow its accessors. C# registers the pair for every non-INTERNAL
            // property (bindings_generator.cpp:3954-3963) and then only marks a same-class accessor `is_hidden`
            // (:4170-4176), which emits `[EditorBrowsable(EditorBrowsableState.Never)]` on a still-`public` method
            // (:3077-3082) — an IntelliSense hint, not a removal. Kotlin has no equivalent attribute, so both
            // spellings are emitted plainly. Indexed properties still expose individual slots beside the pair.
            propertiesGenerated++
            members.add(
                MemberReport("property", property.name, signature, "generated", null, kotlinSignatureOf(generated)),
            )
        }

        val methodSkips = LinkedHashMap<String, Int>()
        var methodsGenerated = 0
        for (dumpMethod in engine.methods.sortedBy { it.name }) {
            val signature = signatureOf(className, dumpMethod)
            val method = hintAccessorTypes[dumpMethod.name]?.let { typed -> withHintedArray(dumpMethod, typed) } ?: dumpMethod
            val blocker = methodShapeBlocker(api, method)
            val kotlinName = if (className == "Object") when (method.name) {
                "get" -> "getPropertyValue"
                "set" -> "setPropertyValue"
                "to_string" -> "engineString"
                else -> camelCase(method.name)
            } else camelCase(method.name)
            val reason = when {
                blocker != null -> blocker
                className == "EditorResourcePreview" && method.name in setOf("add_preview_generator", "remove_preview_generator") ->
                    "raw worker registration does not pin a Kotlin script incarnation; use the main-thread preview adapter"
                className == "EditorResourcePreviewGenerator" && method.name == "request_draw_and_wait" ->
                    "renderer wait is incompatible with main-thread Kotlin preview callbacks"
                // Node exposes a public companion to host the generated orphan diagnostics.
                method.isStatic && className in handWrittenWrappers && className != "Node" ->
                    "static on a hand-written wrapper"
                kotlinName in reservedKotlinNames -> "reserved Kotlin name"
                kotlinName in occupied -> "already on the hand-written wrapper"
                methods.any { it.receiver == receiver && it.kotlinName == kotlinName && it.parameters.size == method.arguments.size } ->
                    "duplicate Kotlin name $kotlinName"
                else -> null
            }
            if (reason != null) {
                methodSkips[reason] = (methodSkips[reason] ?: 0) + 1
                members.add(MemberReport("method", method.name, signature, "skipped", reason, null))
                continue
            }
            val owned = method.returnType?.let {
                (it in knownObjectTypes && isRefCountedClass(api, it)) || ownedListElement(api, it) != null ||
                    it == "Object" || it == "Callable"
            } == true
            val generated = generatedMethod(receiver, className, method, kotlinName, owned,
                clearableObject = method.name in clearableSetters && method.arguments.size == 1)
            methods.add(generated)
            methodsGenerated++
            members.add(
                MemberReport("method", method.name, signature, "generated", null, kotlinSignatureOf(generated)),
            )
        }

        // Always 0 now that both spellings are emitted; derived from the list so it cannot drift, and [reconcile]
        // stops the build if a member ever lands in this bucket again.
        val coveredByProperty = members.count { it.kind == "method" && it.status == "coveredByProperty" }
        reports.add(
            ClassReport(
                className, receiver,
                if (className in handWrittenWrappers) "extension" else "class",
                engine.inherits, engine.methods.size, methodsGenerated, coveredByProperty, methodSkips,
                engine.properties.size, propertiesGenerated, propertySkips, members,
            ),
        )
    }
    return GenerationResult(methods, properties, reports)
}

// --- the report is a claim about *this* build, so it is checked against it -----------------------------

/**
 * Re-derive every number in the report from the member list, and every generated member from what was emitted.
 *
 * Two independent failure modes are worth a build stop rather than a smaller report:
 *  * a **tally that drifted** from the list it summarises — the counts, the per-reason maps and the grand totals
 *    are all recomputed from [ClassReport.members], and each must equal the field beside it;
 *  * a **report about a different build** — the multiset of `kotlin` spellings the report claims were generated
 *    must equal the multiset the emitter actually produced, name for name. Counting alone cannot show this: two
 *    builds that each generate 171 methods and skip 262 would print the same `API_STATS` line while carrying
 *    different members, which is exactly why the spelling set is compared and not the size.
 *
 * Returns the problems, empty when the report describes this build.
 */
fun reconcile(result: GenerationResult): List<String> {
    val problems = ArrayList<String>()
    val emittedMethods = result.methods.map { kotlinSignatureOf(it) }.sorted()
    val emittedProperties = result.properties.map { kotlinSignatureOf(it) }.sorted()
    val reportedMethods = ArrayList<String>()
    val reportedProperties = ArrayList<String>()
    for (report in result.reports) {
        val methodMembers = report.members.filter { it.kind == "method" }
        val propertyMembers = report.members.filter { it.kind == "property" }
        if (methodMembers.size != report.methodsTotal) {
            problems += "${report.name}: the member list carries ${methodMembers.size} method(s), the summary says " +
                "methodsTotal=${report.methodsTotal}"
        }
        if (propertyMembers.size != report.propertiesTotal) {
            problems += "${report.name}: the member list carries ${propertyMembers.size} propert(y|ies), the " +
                "summary says propertiesTotal=${report.propertiesTotal}"
        }
        val generated = methodMembers.count { it.status == "generated" }
        val covered = methodMembers.count { it.status == "coveredByProperty" }
        val skips = methodMembers.filter { it.status == "skipped" }.groupingBy { it.reason!! }.eachCount()
        if (generated != report.methodsGenerated) {
            problems += "${report.name}: ${generated} generated method(s) listed, summary says ${report.methodsGenerated}"
        }
        if (covered != report.methodsCoveredByProperty) {
            problems += "${report.name}: $covered method(s) listed as covered by a property, summary says " +
                report.methodsCoveredByProperty
        }
        if (covered != 0) {
            problems += "${report.name}: $covered method(s) were swallowed by a property; C# emits both spellings " +
                "(bindings_generator.cpp:4170-4176 only sets is_hidden, :3077-3082 still emits public)"
        }
        if (skips != report.methodsSkipped) {
            problems += "${report.name}: method skip reasons listed $skips, summary says ${report.methodsSkipped}"
        }
        if (report.methodsTotal != generated + covered + skips.values.sum()) {
            problems += "${report.name}: methodsTotal=${report.methodsTotal} is not generated($generated) + " +
                "coveredByProperty($covered) + skipped(${skips.values.sum()})"
        }
        val propertiesGenerated = propertyMembers.count { it.status == "generated" }
        val propertySkips = propertyMembers.filter { it.status == "skipped" }.groupingBy { it.reason!! }.eachCount()
        if (propertiesGenerated != report.propertiesGenerated) {
            problems += "${report.name}: ${propertiesGenerated} generated propert(y|ies) listed, summary says " +
                report.propertiesGenerated
        }
        if (propertySkips != report.propertiesSkipped) {
            problems += "${report.name}: property skip reasons listed $propertySkips, summary says " +
                report.propertiesSkipped
        }
        if (report.propertiesTotal != propertiesGenerated + propertySkips.values.sum()) {
            problems += "${report.name}: propertiesTotal=${report.propertiesTotal} is not " +
                "generated($propertiesGenerated) + skipped(${propertySkips.values.sum()})"
        }
        if (propertyMembers.any { it.status == "coveredByProperty" }) {
            problems += "${report.name}: a property is listed as coveredByProperty, which only a method can be"
        }
        for (member in report.members) {
            when (member.status) {
                "generated" -> {
                    if (member.kotlin == null) {
                        problems += "${report.name}.${member.engineName}: listed as generated with no Kotlin spelling"
                    } else if (member.kind == "method") reportedMethods += member.kotlin else reportedProperties += member.kotlin
                }
                "skipped" -> if (member.reason.isNullOrEmpty()) {
                    problems += "${report.name}.${member.engineName}: skipped with no named reason"
                }
                "coveredByProperty" -> if (member.reason.isNullOrEmpty()) {
                    problems += "${report.name}.${member.engineName}: covered by a property that is not named"
                }
                else -> problems += "${report.name}.${member.engineName}: status `${member.status}` is not one of " +
                    "generated / coveredByProperty / skipped"
            }
        }
    }
    if (reportedMethods.sorted() != emittedMethods) {
        val missing = emittedMethods.filter { it !in reportedMethods }
        val extra = reportedMethods.filter { it !in emittedMethods }
        problems += "the report lists ${reportedMethods.size} generated method(s) but this build emitted " +
            "${emittedMethods.size}" +
            (if (missing.isEmpty()) "" else "; emitted and not listed: " + missing.take(4).joinToString()) +
            (if (extra.isEmpty()) "" else "; listed and not emitted: " + extra.take(4).joinToString())
    }
    if (reportedProperties.sorted() != emittedProperties) {
        val missing = emittedProperties.filter { it !in reportedProperties }
        val extra = reportedProperties.filter { it !in emittedProperties }
        problems += "the report lists ${reportedProperties.size} generated propert(y|ies) but this build emitted " +
            "${emittedProperties.size}" +
            (if (missing.isEmpty()) "" else "; emitted and not listed: " + missing.take(4).joinToString()) +
            (if (extra.isEmpty()) "" else "; listed and not emitted: " + extra.take(4).joinToString())
    }
    return problems
}

/**
 * The input half of the manifest: one canonical line per declared member of every class in [apiClasses], sorted
 * inside its class, classes in [apiClasses] order.
 *
 * `dev.py verify-coverage` rebuilds this text from `extension_api.json` with its own reader and requires the same
 * digest, so "the report was written against a different dump" is a failure rather than a coincidence of totals.
 */
fun inputManifest(api: Map<String, ApiClass>): String = buildString {
    for (className in apiClasses) {
        val engine = api[className] ?: error("the pinned dump has no class $className")
        for (line in (engine.methods.map { signatureOf(className, it) } +
            engine.properties.map { signatureOf(className, it) }).sorted()) {
            append(line).append('\n')
        }
    }
}

fun sha256Hex(bytes: ByteArray): String =
    java.security.MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

/** The generated half: every emitted `.kt` except the stats file, which carries this digest and so cannot be in it. */
fun generatedManifest(outDir: File): String =
    outDir.listFiles { file -> file.name.endsWith(".kt") && file.name != "engine-api-stats.kt" }
        ?.sortedBy { it.name }
        ?.joinToString("") { it.name + "\t" + sha256Hex(it.readBytes()) + "\n" }
        ?: error("$outDir holds no generated sources")

/**
 * The two digests the report, the binary and `dev.py` all have to agree on. [generated] is compiled into
 * `EngineApiStats.MANIFEST`, so a running product states which generated sources it was built from — the four
 * `API_STATS` counts can be equal across two different surfaces, and this cannot.
 */
class ApiManifest(val input: String, val generated: String)

// --- emission -----------------------------------------------------------------------------------------

val generationHeader = "// Generated by :generateEngineApi from godot-api/$apiVersion/extension_api.json. Do not edit.\n" +
    "// Each (class, name, hash) triple is the dump's own; :verifyEngineApi fails the build when the hand-written\n" +
    "// triples in src/nativeMain stop agreeing with it.\n"

/**
 * The call-site prefix every emitted body starts with.
 *
 * [declaredArgs] is the dump's own `arguments.size` for that bind, and it is emitted next to the hash because
 * `EngineCall` needs it to refuse an argument list the bind does not take: the engine's arity check lives inside
 * `#ifdef DEBUG_ENABLED` (core/variant/binder_common.h:177-183, :188-194), so on a release template an
 * under-arity call traps in the engine instead of answering. Stating the count here rather than inferring it from
 * the writers keeps the guard tied to the dump — a wrapper that passed a different number of arguments than the
 * bind declares would be refused by its own literal.
 */
fun triple(receiver: String, declaring: String, name: String, hash: Long, declaredArgs: Int): String =
    "$receiver, \"$declaring\", \"$name\", ${hash}L, $declaredArgs"

/**
 * P5-303 — the properties whose engine Dictionary keys are Arrays rather than text. `Translation.messages` stores
 * every entry under a `[context, msgid]` Array of StringNames (translation.cpp:60-73); the read keeps the engine's
 * own key Variant for the value lookup so the Array key matches exactly. Named, not a widening of every Dictionary:
 * every other Dictionary property keeps the text-key contract.
 */
val arrayKeyDictionaryProperties = setOf("Translation.messages")

/**
 * The reader for one declared return type, refusing anything else the engine might answer.
 *
 * [ownerExpression] is who an owned answer's reference is taken for. A method spells it as its own `owner`
 * parameter; a property has no parameter to spell it with, so P5-301 passes the ambient `ScriptOwner.require()`.
 */
fun callExpression(
    triple: String,
    writers: List<String>,
    returnType: String?,
    ownedReturn: Boolean = false,
    ownerExpression: String = "owner",
    arrayKeySite: Boolean = false,
): String {
    val arguments = if (writers.isEmpty()) triple else "$triple, " + writers.joinToString(", ")
    if (ownedReturn && returnType == "Callable") return "EngineCall.heldCallable($ownerExpression, $arguments)"
    if (ownedReturn && returnType == "Object") {
        return "EngineCall.ownedObject($ownerExpression, $arguments)?.let { (id, ticket) -> if (ticket == null) " +
            "godot.scripting.GodotObject.wrap(id) else godot.scripting.RefCounted().also { value -> " +
            "value.instanceId = id; value.referenceTicket = ticket } }"
    }
    if (ownedReturn && returnType!!.startsWith("typedarray::")) {
        // P5-150 — every element's reference is taken for [ownerExpression] while the answer is alive (all or none).
        val element = returnType.removePrefix("typedarray::")
        val wrapper = wrapperName(element)
        return "EngineCall.ownedRefList($ownerExpression, \"$element\", $arguments).map { taken -> taken?.let { (id, ticket) -> " +
            "$wrapper().also { value -> value.instanceId = id; value.referenceTicket = ticket } } }"
    }
    if (ownedReturn) {
        val wrapper = wrapperName(returnType!!)
        return "EngineCall.ownedRef($ownerExpression, $arguments)?.let { (id, ticket) -> " +
            "$wrapper().also { value -> value.instanceId = id; value.referenceTicket = ticket } }"
    }
    return when (returnType) {
        null -> "EngineCall.void($arguments)"
        "bool" -> "EngineCall.boolean($arguments)"
        "int" -> "EngineCall.long($arguments)"
        "float" -> "EngineCall.double($arguments)"
        "String" -> "EngineCall.string($arguments)"
        "StringName" -> "EngineCall.stringName($arguments)"
        // The editor owns this singleton. Reuse its wrapper only if the bind returned its actual instance.
        "EditorInterface" -> "EngineCall.objectIdOrNull($arguments)?.let { id -> " +
            "check(id == EditorInterface.instanceId) { \"Unexpected EditorInterface instance \$id\" }; EditorInterface }"
        in apiMathTypes -> "EngineCall.math(${mathKindOf(returnType!!)}, $arguments) as godot.scripting.$returnType"
        "NodePath" -> "EngineCall.nodePath($arguments)"
        "Variant" -> "EngineCall.variant($arguments)"
        "Dictionary" -> if (arrayKeySite) "EngineCall.arrayKeyDictionary($arguments)" else "EngineCall.dictionary($arguments)"
        in typedDictionaryShapes -> "EngineCall.typedDictionary<${typedDictionaryShapes.getValue(returnType!!).first}>($arguments)"
        "Array" -> "EngineCall.array($arguments)"
        graphConnectionsHint -> "godot.binding.graphConnections(EngineCall.array($arguments))"
        in TypedArrayResults -> {
            // P5-332 — the element type decides the reader: a value element is checked one by one, a packed row is
            // checked row by row, an untyped Array row only has to be a list. The kinds with no answer element keep
            // the plain read, so their declaration and their reader still agree.
            val kind = returnType!!.removePrefix("typedarray::")
            when (val element = typedArrayAnswerElement(kind)) {
                null -> "EngineCall.array($arguments)"
                else -> when {
                    kind == "Array" -> "EngineCall.typedArrayAnyRows($arguments)"
                    kind in apiPackedTypes -> "EngineCall.typedArrayRows<${packedElementType(kind)}>($arguments)"
                    else -> "EngineCall.typedArray<$element>($arguments)"
                }
            }
        }
        "RID" -> "EngineCall.rid($arguments)"
        in apiPackedTypes -> {
            val (kotlin, reader) = apiPackedTypes.getValue(returnType!!)
            if (reader.startsWith("packed")) "EngineCall.$reader($arguments)"
            else "EngineCall.packedMath(${mathKindOf(reader)}, $arguments).map { it as godot.scripting.$reader }"
        }
        else -> if (isEnumLike(returnType)) {
            enumKotlinType(returnType)?.let { "$it(EngineCall.long($arguments))" } ?: "EngineCall.long($arguments)"
        } else objectReturn(arguments, returnType)
    }
}

/** The object-returning call site: a borrowed wrapper over the answered id, or null for NIL. */
fun objectReturn(arguments: String, returnType: String): String =
    "EngineCall.objectIdOrNull($arguments)?.let { ${wrapperName(returnType)}().also { value -> value.instanceId = it } }"

/** Opt-in typed reads keep source compatibility with the established textual animation lists. */
val typedAnimationNameMethods = mapOf(
    "AnimationLibrary.get_animation_list" to "getAnimationNames",
    "AnimationMixer.get_animation_library_list" to "getAnimationLibraryNames",
    "AnimationPlayer.get_queue" to "getQueuedAnimationNames",
)

/** Mesh surface reads can preserve packed kinds without changing existing List<Any?> callers. */
val packedMeshSurfaceMethods = mapOf(
    "Mesh.surface_get_arrays" to "surfaceGetPackedArrays",
    "SurfaceTool.commit_to_arrays" to "commitToPackedArrays",
    "ImporterMesh.get_surface_arrays" to "getSurfacePackedArrays",
    "ImporterMesh.get_surface_blend_shape_arrays" to "getSurfacePackedBlendShapeArrays",
)

val packedMeshBlendShapeMethods = mapOf(
    "Mesh.surface_get_blend_shape_arrays" to "surfaceGetPackedBlendShapeArrays",
    "RenderingServer.mesh_surface_get_blend_shape_arrays" to "meshSurfaceGetPackedBlendShapeArrays",
)

data class GltfIndexDictionary(val name: String, val valueType: String, val builtin: String)

val gltfIndexDictionaries = mapOf(
    "GLTFSkin.joint_i_to_bone_i" to GltfIndexDictionary("JointBoneIndices", "Long", "INT"),
    "GLTFSkin.joint_i_to_name" to GltfIndexDictionary("JointNamesByIndex", "String", "STRING"),
    "GLTFSkeleton.godot_bone_node" to GltfIndexDictionary("GltfNodesByBone", "Long", "INT"),
)

fun renderMethod(member: GenMethod, extension: Boolean): String {
    val indent = if (extension) "" else "    "
    val target = when {
        extension && member.isStatic -> "${member.receiver}.Companion."
        extension -> "${member.receiver}."
        else -> ""
    }
    val returnType = kotlinResultType(member.returnType ?: "", member.ownedReturn)
    val signature = "fun $target${member.kotlinName}(${member.parameters.joinToString(", ")})" +
        (if (returnType == null) "" else ": $returnType")
    val body = callExpression(
        triple(if (member.isStatic) "0L" else "instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs),
        member.writers,
        member.returnType,
        member.ownedReturn,
    )
    return buildString {
        append(indent).append("/** `").append(member.declaring).append('.').append(member.engineName).append('`')
        if (returnType != null) append(" answers ").append(returnType)
        append(" — generated from the pinned ").append(apiVersion).append(" dump. */\n")
        append(indent).append(signature).append(" =\n")
        append(indent).append("    ").append(body).append("\n")
        if (member.declaring == "OggPacketSequence") {
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            val pages = "List<List<godot.scripting.PackedByteArray>>"
            when (member.engineName) {
                "get_packet_data" -> {
                    check(member.returnType == "typedarray::Array" && member.declaredArgs == 0)
                    append(indent).append("/** Detached packed-byte packet pages in engine order. */\n")
                    append(indent).append("fun ${target}getPacketPages(): $pages =\n")
                    append(indent).append("    EngineCall.packedBytePages($arguments)\n")
                }
                "set_packet_data" -> {
                    check(member.declaredArgs == 1)
                    append(indent).append("/** Set packed-byte packet pages. Set timing on the sequence separately. */\n")
                    append(indent).append("fun ${target}setPacketPages(pages: $pages) =\n")
                    append(indent).append("    EngineCall.void($arguments, godot.binding.packedBytePagesSArg(pages))\n")
                }
            }
        }
        if (member.declaring == "Font" && member.engineName == "find_variation") {
            check(member.parameters[0].startsWith("variationCoordinates: Map<") &&
                member.returnType == "RID" && !member.isStatic)
            val parameters = member.parameters.toMutableList().apply {
                this[0] = "variationCoordinates: godot.scripting.FontVariationCoordinates"
            }
            val writers = member.writers.toMutableList().apply {
                this[0] = "godot.binding.fontVariationLookupSArg(variationCoordinates)"
            }
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            append(indent).append("/** Find or create a font-owned variation cache. The returned RID is borrowed. */\n")
            append(indent).append("fun ${target}findVariationWithCoordinates(${parameters.joinToString(", ")}): $returnType =\n")
            append(indent).append("    ")
                .append(callExpression(arguments, writers, member.returnType, member.ownedReturn)).append('\n')
        }
        if (member.declaring == "TextServer" && member.engineName in setOf(
                "shaped_text_add_string", "shaped_set_span_update_font",
            )) {
            check(member.parameters[2].startsWith("fonts: List<godot.scripting.RID>") &&
                member.parameters[4].startsWith("opentypeFeatures: Map<") && !member.isStatic)
            val parameters = member.parameters.toMutableList().apply {
                this[4] = "opentypeFeatures: godot.scripting.FontFeatureOverrides"
            }
            val writers = member.writers.toMutableList().apply {
                this[2] = "godot.binding.fontSpanRidsSArg(fonts)"
                this[4] = "godot.binding.fontSpanFeaturesSArg(opentypeFeatures)"
            }
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            append(indent).append("/** Shape with native OpenType tags or names. Explicit RIDs retain their existing ownership. */\n")
            append(indent).append("fun $target${member.kotlinName}WithFeatures(${parameters.joinToString(", ")})")
            if (returnType != null) append(": $returnType")
            append(" =\n").append(indent).append("    ")
                .append(callExpression(arguments, writers, member.returnType, member.ownedReturn)).append('\n')
        }
        val accessor = member.engineName.removePrefix("get_").removePrefix("set_")
        gltfIndexDictionaries["${member.declaring}.$accessor"]?.let { shape ->
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            val dictionary = "Map<Long, ${shape.valueType}>"
            if (member.engineName.startsWith("get_")) {
                check(member.returnType == "Dictionary" && member.declaredArgs == 0 && !member.isStatic)
                append(indent).append("/** Detached snapshot of the native glTF index dictionary. */\n")
                append(indent).append("fun ${target}get${shape.name}(): $dictionary =\n")
                append(indent).append("    EngineCall.typedDictionary($arguments)\n")
            } else {
                check(member.engineName.startsWith("set_") && member.returnType == null &&
                    member.declaredArgs == 1 && !member.isStatic)
                val writer = "godot.binding.gltfIndexDictionarySArg(values, godot.gdext.GDEXTENSION_VARIANT_TYPE_${shape.builtin})"
                append(indent).append("/** Replace the native map after validating every signed 32-bit index. */\n")
                append(indent).append("fun ${target}set${shape.name}(values: $dictionary) =\n")
                append(indent).append("    EngineCall.void($arguments, $writer)\n")
            }
        }
        if (member.declaring == "GraphNode" && member.engineName in setOf(
                "get_slot_metadata_left", "get_slot_metadata_right",
            )) {
            check(member.returnType == "Variant" && member.declaredArgs == 1 && !member.isStatic)
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            val name = "getOwned" + member.kotlinName.removePrefix("get")
            append(indent).append("/** Snapshot of runtime port metadata, with references owned by the caller. */\n")
            append(indent).append("fun $target$name(owner: godot.scripting.GodotScript, ")
                .append(member.parameters.single()).append("): Any? =\n")
            append(indent).append("    EngineCall.ownedVariant(owner, $arguments, ${member.writers.single()}, ")
                .append("preservePacked = true)\n")
        }
        if (member.declaring in setOf("PhysicsServer2D", "PhysicsServer3D") && member.engineName == "shape_get_data") {
            check(member.returnType == "Variant" && member.declaredArgs == 1 && !member.isStatic)
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            append(indent).append("/** Detached shape data with its native packed Variant kinds. */\n")
            append(indent).append("fun ${target}shapeGetPackedData(${member.parameters.single()}): Any? =\n")
            append(indent).append("    EngineCall.packedVariant($arguments, ${member.writers.single()})\n")
        }
        packedMeshSurfaceMethods["${member.declaring}.${member.engineName}"]?.let { name ->
            check(member.returnType == "Array" && !member.isStatic)
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            val args = if (member.writers.isEmpty()) arguments else "$arguments, ${member.writers.joinToString()}"
            append(indent).append("/** Detached mesh rows with the engine's original packed Variant kinds. */\n")
            append(indent).append("fun $target$name(${member.parameters.joinToString()}): List<godot.scripting.PackedArray?> =\n")
            append(indent).append("    EngineCall.packedMeshSurface($args)\n")
        }
        packedMeshBlendShapeMethods["${member.declaring}.${member.engineName}"]?.let { name ->
            check(member.returnType == "typedarray::Array" && !member.isStatic && member.writers.isNotEmpty())
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            append(indent).append("/** Snapshot of the native blend shapes, keeping each packed mesh slot. */\n")
            append(indent).append("fun $target$name(${member.parameters.joinToString()}): List<List<godot.scripting.PackedArray?>> =\n")
            append(indent).append("    EngineCall.packedMeshBlendShapes($arguments, ${member.writers.joinToString()})\n")
        }
        if (member.declaring == "SurfaceTool" && member.engineName == "create_from_arrays") {
            check(member.parameters.size == 2 && member.parameters[0] == "arrays: List<Any?>" &&
                member.returnType == null && !member.isStatic)
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            append(indent).append("/** Set a 3D surface after checking its packed slots, before clearing existing geometry. */\n")
            append(indent).append("fun ${target}createFromPackedArrays(arrays: List<godot.scripting.PackedArray?>, ")
                .append(member.parameters[1]).append(") =\n")
            append(indent).append("    EngineCall.void($arguments, godot.binding.surfaceToolArraysSArg(arrays, ")
                .append("primitiveType), ").append(member.writers[1]).append(")\n")
        }
        val typedName = typedAnimationNameMethods["${member.declaring}.${member.engineName}"]
        if (typedName != null) {
            check(member.returnType == "typedarray::StringName" && member.declaredArgs == 0 && !member.isStatic)
            val arguments = triple("instanceId", member.declaring, member.engineName, member.hash, member.declaredArgs)
            append(indent).append("/** Detached snapshot of the engine’s actual Array[StringName]. */\n")
            append(indent).append("fun $target$typedName(): List<godot.scripting.StringName> =\n")
            append(indent).append("    EngineCall.stringNameArray($arguments)\n")
        }
    }
}

/** The Kotlin element type of one Packed array, from the same reader [callExpression] reads a whole array with. */
fun packedElementType(type: String): String = when (val reader = apiPackedTypes.getValue(type).second) {
    "packedLongs" -> "Long"
    "packedDoubles" -> "Double"
    "packedStrings" -> "String"
    else -> "godot.scripting.$reader"
}

fun renderProperty(property: GenProperty, extension: Boolean): String {
    val indent = if (extension) "" else "    "
    val target = if (extension) "${property.receiver}." else ""
    val type = propertyKotlinType(property)
    val getter = property.getter
    val setter = property.setter
    val indexArgument = property.index?.let { "SArg.Number(${it}L)" }
    // P5-298 — the channel takes the property name and the engine supplies the index itself (object.cpp:364, :410).
    val nameArgument = "SArg.Name(\"" + property.engineName + "\")"
    val read = callExpression(
        triple("instanceId", getter.first, getter.second.name, getter.second.hash, getter.second.arguments.size),
        if (property.channelRead) listOf(nameArgument) else listOfNotNull(indexArgument),
        property.engineType,
        // P5-301 — property syntax has no owner parameter, so the read takes the ambient one the dispatcher mounted.
        property.ownedRead,
        "godot.binding.ScriptOwner.require()",
        // P5-303 — only the named Array-key properties read through the key-preserving Dictionary reader.
        "${property.receiver}.${property.engineName}" in arrayKeyDictionaryProperties,
    )
    val written = setter?.let { accessor ->
        // Every object property is declared nullable here, so its setter writes the NIL form the engine's own
        // `set_owner(null)` spelling reaches.
        val writer = when (property.engineType) {
            "Dictionary" -> if (writesOpenTypeDictionary(accessor.first, accessor.second.name))
                "godot.binding.fontOpenTypeSArg(value)" else sArgFor("Dictionary", "value", true)
            graphConnectionsHint -> "godot.binding.graphConnectionsSArg(value)"
            "int" -> accessor.second.arguments.lastOrNull()?.let { checkedIntegerArgument(accessor.first, it, "value") }
                ?: sArgFor("int", "value", false)
            "float" -> accessor.second.arguments.lastOrNull()?.let { checkedFloatArgument(accessor.first, it, "value") }
                ?: sArgFor("float", "value", false)
            in typedDictionaryShapes -> typedDictionaryWriter(property.engineType, "value")
            else -> sArgFor(property.engineType, "value", !isValueType(property.engineType))
        }
        val values = if (property.channelWrite) listOf(nameArgument, writer) else listOfNotNull(indexArgument, writer)
        val arguments =
            triple("instanceId", accessor.first, accessor.second.name, accessor.second.hash, accessor.second.arguments.size) +
                ", " + values.joinToString(", ")
        "\n$indent    set(value) { EngineCall.void($arguments) }"
    } ?: ""
    return buildString {
        append(indent).append("/** `").append(property.engineType).append("`, ")
        append(
            if (property.channelRead) "read through `Object.get(\"" + property.engineName + "\")`"
            else "read by `" + getter.second.name + "`",
        )
        append(
            when {
                setter == null -> ", with no setter in the dump"
                property.channelWrite -> ", written through `Object.set(\"" + property.engineName + "\")`"
                else -> ", written by `" + setter.second.name + "`"
            },
        )
        property.index?.let { append(", index ").append(it) }
        append(" — generated from the pinned ").append(apiVersion).append(" dump. */\n")
        append(indent).append(if (setter == null) "val " else "var ")
        append(target).append(property.kotlinName).append(": ").append(type).append('\n')
        append(indent).append("    get() = ").append(read).append(written).append('\n')
    }
}

fun emit(result: GenerationResult, api: Map<String, ApiClass>, outDir: File, enums: ApiEnums? = null): ApiManifest {
    outDir.deleteRecursively()
    outDir.mkdirs()
    val imports = "package godot.api\n\n" +
        "import godot.binding.EngineCall\nimport godot.binding.NodeAccess\nimport godot.binding.SArg\n" +
        "import godot.scripting.Callable\nimport godot.scripting.GodotObject\nimport godot.scripting.Node\n" +
        "import godot.scripting.Node2D\nimport godot.scripting.RefCounted\nimport godot.scripting.StringName\n\n"
    for (className in apiClasses) {
        val receiver = handWrittenWrappers[className] ?: className
        val extension = className in handWrittenWrappers
        val classMethods = result.methods.filter { it.receiver == receiver }
            .sortedWith(compareBy({ it.kotlinName }, { it.parameters.size }, { it.engineName }))
        val classProperties = result.properties.filter { it.receiver == receiver }.sortedBy { it.kotlinName }
        val text = buildString {
            append(generationHeader)
            append(imports)
            if (className in apiSingletons) {
                append("/** The engine singleton `$className`, from the pinned $apiVersion dump (P2-9). */\n")
                append("object $receiver : ${nearestWrappedAncestor(api, className)}() {\n")
                if (className in editorApiClasses) {
                    // P5-164 — absent outside the editor: id 0, and every call is refused by the editor-class rule.
                    append("    init { instanceId = NodeAccess.singletonIdOrZero(\"$className\") }\n\n")
                } else {
                    append("    init { instanceId = NodeAccess.singletonId(\"$className\") }\n\n")
                }
            } else if (!extension) {
                append("/**\n")
                append(" * The generated wrapper for the engine's `$className`, from the pinned $apiVersion dump.\n")
                append(" *\n")
                append(" * Like every wrapper in this binding it is a **borrow**: it holds an id, re-validates it at the call\n")
                append(" * boundary, and owns nothing. `wrap(id)` and the `as").append(receiver).append("OrNull()` downcast are how one is\n")
                append(" * obtained, and a member the dump answers with a `$className` gives back a wrapper for the object the engine\n")
                append(" * really returned.\n")
                append(" */\n")
                append("open class $receiver : ${nearestWrappedAncestor(api, className)}() {\n")
            }
            // P2-14 — the class's enums: nested in a generated class or singleton, top-level `ClassEnum` otherwise.
            for (enum in enums?.byClass?.get(className).orEmpty()) {
                if (extension) append(renderEnum(enum, className + enum.name.replace(".", ""), ""))
                else append(renderEnum(enum, enum.name.replace(".", ""), "    "))
                append('\n')
            }
            for (property in classProperties) append(renderProperty(property, extension)).append('\n')
            for (member in classMethods.filter { !it.isStatic }) append(renderMethod(member, extension)).append('\n')
            if (className in apiSingletons) {
                // A singleton's statics (rare) are ordinary members of the object.
                for (member in classMethods.filter { it.isStatic }) append(renderMethod(member, false)).append('\n')
                append("}\n")
            } else if (!extension) {
                append("    companion object {\n")
                append("        /** A borrowed wrapper for [id]. No class test: the caller says what it holds. */\n")
                append("        fun wrap(id: Long): $receiver = $receiver().also { it.instanceId = id }\n")
                // P2-8 — the dump's static binds, called on the class: `Resource.generateSceneUniqueId()`.
                for (member in classMethods.filter { it.isStatic }) {
                    append('\n').append(renderMethod(member, false).prependIndent("    "))
                }
                append("    }\n")
                append("}\n")
            } else {
                for (member in classMethods.filter { it.isStatic }) append(renderMethod(member, true)).append('\n')
            }
        }
        File(outDir, "engine-${className.lowercase()}.kt").writeText(text)
    }
    // Matrix 1.12 — the enums of classes outside the surface that generated members name, typed like the rest.
    if (enums != null) {
        File(outDir, "engine-foreign-enums.kt").writeText(buildString {
            append(generationHeader)
            append("package godot.api\n\n")
            for ((owner, dotted) in foreignEnums) {
                val enum = enums.byClass[owner]?.firstOrNull { "$owner.${it.name}" == dotted } ?: continue
                append(renderEnum(enum, owner + enum.name.replace(".", ""), "")).append('\n')
            }
            // P5-136 — an enum of a class the bulk batch brought into the surface is nested in its class now
            // (`TextServer.AutowrapMode`); the flat name it had while the class was outside (`TextServerAutowrapMode`)
            // stays as an alias, so a script written against the earlier surface keeps compiling.
            val taken = HashSet(generatedWrappers + apiSingletons)
            for (owner in bulkCoreClasses) {
                for (enum in enums.byClass[owner].orEmpty()) {
                    val flat = owner + enum.name.replace(".", "")
                    if (flat in taken || !taken.add(flat)) continue
                    append("typealias $flat = $owner.${enum.name}\n")
                }
            }
        })
    }
    // P2-14 — the global enums.
    if (enums != null) {
        File(outDir, "engine-global-enums.kt").writeText(buildString {
            append(generationHeader)
            append("package godot.api\n\n")
            // `Error` would shadow Kotlin's own `kotlin.Error` in every file that imports `godot.api.*`, so a script's
            // `throw Error("…")` would stop compiling; it is the one global enum named after a Kotlin default import.
            val renamed = mapOf("Error" to "GodotError")
            for (enum in enums.global) {
                val name = renamed[enum.name] ?: enum.name.replace(".", "")
                append(renderEnum(enum, name, "")).append('\n')
            }
        })
    }
        // P2-8 — the static set the dispatcher checks before sending a null receiver.
    File(outDir, "engine-statics.kt").writeText(buildString {
        append(generationHeader)
        append("package godot.api\n\n")
        append("/** P2-8 — every `(class, method)` the dump marks static and this table generated. */\n")
        append("internal val generatedStaticCalls: Set<String> = setOf(\n")
        for (member in result.methods.filter { it.isStatic }.sortedBy { it.declaring + "." + it.engineName }) {
            append("    \"").append(member.declaring).append('.').append(member.engineName).append("\",\n")
        }
        append(")\n\n")
        append("/** P5-164 — the generated editor-only classes: registered by the engine in the editor only. */\n")
        append("internal val generatedEditorClasses: Set<String> = setOf(\n")
        for (name in editorApiClasses) append("    \"").append(name).append("\",\n")
        append(")\n")
    })
    // The member files are all on disk now, so their digest is the one the stats file gets compiled with: a
    // member added, removed or re-spelled moves `EngineApiStats.MANIFEST`, and the running product prints it.
    val manifest = ApiManifest(sha256Hex(inputManifest(api).toByteArray()), sha256Hex(generatedManifest(outDir).toByteArray()))
    File(outDir, "engine-api-stats.kt").writeText(renderStats(result.reports, manifest))
    return manifest
}

fun nearestWrappedAncestor(api: Map<String, ApiClass>, engineClass: String): String {
    var current = api[engineClass]?.inherits
    while (current != null) {
        handWrittenWrappers[current]?.let { return it }
        if (current in generatedWrappers) return current
        current = api[current]?.inherits
    }
    error("$engineClass has no wrapped ancestor to inherit from")
}

fun renderStats(reports: List<ClassReport>, manifest: ApiManifest): String {
    val totals = reports.fold(intArrayOf(0, 0, 0, 0)) { sum, report ->
        intArrayOf(
            sum[0] + report.methodsGenerated, sum[1] + report.methodsSkipped.values.sum(),
            sum[2] + report.propertiesGenerated, sum[3] + report.propertiesSkipped.values.sum(),
        )
    }
    return buildString {
        append(generationHeader)
        append("package godot.api\n\n")
        append("import godot.binding.NodeAccess\nimport godot.scripting.GodotObject\n\n")
        append("/**\n")
        append(" * What this build generated, as the running binary states it.\n")
        append(" *\n")
        append(" * `logs/development/api-coverage.json` is the long form, written by the same pass that emitted these numbers.\n")
        append(" * `desktop:api_probe` prints [engineApiStatsLine] and `dev.py` compares it with that report, so a binary that\n")
        append(" * claims a different surface than the build recorded is caught by the regression rather than by reading.\n")
        append(" *\n")
        append(" * [MANIFEST] is why the four counts are not the whole claim: two surfaces can each generate 171 methods and\n")
        append(" * skip 262 and still carry different members, so the binary also states the digest of the generated sources it\n")
        append(" * was built from, and `dev.py` requires the report, the sources on disk and this constant to name one build.\n")
        append(" */\n")
        append("object EngineApiStats {\n")
        append("    const val API_VERSION: String = \"").append(apiVersion).append("\"\n")
        append("    const val CLASSES: Int = ").append(reports.size).append('\n')
        append("    const val METHODS_GENERATED: Int = ").append(totals[0]).append('\n')
        append("    const val METHODS_SKIPPED: Int = ").append(totals[1]).append('\n')
        append("    const val PROPERTIES_GENERATED: Int = ").append(totals[2]).append('\n')
        append("    const val PROPERTIES_SKIPPED: Int = ").append(totals[3]).append('\n')
        append("    /** SHA-256 over every generated `.kt` but this one, as `:generateEngineApi` wrote them. */\n")
        append("    const val MANIFEST: String = \"").append(manifest.generated).append("\"\n")
        append("}\n\n")
        append("/** The one line `desktop:api_probe` prints, and `dev.py` compares with the coverage report. */\n")
        append("fun engineApiStatsLine(): String =\n")
        append("    \"classes=\" + EngineApiStats.CLASSES +\n")
        append("    \" methods=\" + EngineApiStats.METHODS_GENERATED +\n")
        append("    \" properties=\" + EngineApiStats.PROPERTIES_GENERATED +\n")
        append("    \" skipped=\" + (EngineApiStats.METHODS_SKIPPED + EngineApiStats.PROPERTIES_SKIPPED) +\n")
        append("    \" manifest=\" + EngineApiStats.MANIFEST.take(16)\n\n")
        for (name in generatedWrappers.filter { it !in apiSingletons }) {
            append("/** The runtime downcast for a generated wrapper: the engine's own class test, not a declared type. */\n")
            append("fun GodotObject.as").append(name).append("OrNull(): ").append(name).append("? =\n")
            append("    if (NodeAccess.isClassOf(instanceId, \"").append(name).append("\")) ").append(name).append(".wrap(instanceId) else null\n\n")
            append("fun GodotObject.as").append(name).append("(): ").append(name).append(" =\n")
            append("    as").append(name).append("OrNull() ?: error(\"Godot object \$instanceId is not a ").append(name).append("\")\n\n")
        }
    }
}

// --- the report ---------------------------------------------------------------------------------------

fun renderCoverageJson(reports: List<ClassReport>, claims: Int, manifest: ApiManifest): String = buildString {
    append("{\n")
    append("  \"dump\": \"godot-api/$apiVersion/extension_api.json\",\n")
    append("  \"apiVersion\": \"$apiVersion\",\n")
    append("  \"handWrittenHashesChecked\": $claims,\n")
    append("  \"manifest\": {\n")
    append("    \"input\": ").append(jsonString(manifest.input)).append(",\n")
    append("    \"generated\": ").append(jsonString(manifest.generated)).append(",\n")
    val rule = "input = SHA-256 over one canonical line per declared member of every class in apiClasses " +
        "(sorted inside its class, classes in apiClasses order); generated = SHA-256 over one line per emitted " +
        ".kt except engine-api-stats.kt, which carries the digest and so cannot be inside it, each line naming " +
        "the file and the SHA-256 of its bytes. dev.py verify-coverage rebuilds both from the dump and from the " +
        "sources on disk with its own reader, and EngineApiStats.MANIFEST compiles the second one into the " +
        "binary, so api_probe's manifest= field is the product stating which sources it was built from."
    append("    \"rule\": ").append(jsonString(rule)).append("\n")
    append("  },\n")
    append("  \"classes\": [\n")
    reports.forEachIndexed { index, report ->
        append("    {\n")
        append("      \"name\": ").append(jsonString(report.name)).append(",\n")
        append("      \"wrapper\": ").append(jsonString(report.wrapper)).append(",\n")
        append("      \"wrapperKind\": ").append(jsonString(report.wrapperKind)).append(",\n")
        append("      \"inherits\": ").append(report.inherits?.let { jsonString(it) } ?: "null").append(",\n")
        append("      \"methods\": { \"total\": ").append(report.methodsTotal)
        append(", \"generated\": ").append(report.methodsGenerated)
        append(", \"coveredByProperty\": ").append(report.methodsCoveredByProperty)
        append(", \"skipped\": ").append(jsonCounts(report.methodsSkipped)).append(" },\n")
        append("      \"properties\": { \"total\": ").append(report.propertiesTotal)
        append(", \"generated\": ").append(report.propertiesGenerated)
        append(", \"skipped\": ").append(jsonCounts(report.propertiesSkipped)).append(" },\n")
        append("      \"members\": [\n")
        report.members.forEachIndexed { memberIndex, member ->
            append("        { \"kind\": ").append(jsonString(member.kind))
            append(", \"name\": ").append(jsonString(member.engineName))
            append(", \"status\": ").append(jsonString(member.status))
            append(", \"signature\": ").append(jsonString(member.signature))
            append(", \"reason\": ").append(member.reason?.let { jsonString(it) } ?: "null")
            append(", \"kotlin\": ").append(member.kotlin?.let { jsonString(it) } ?: "null")
            append(" }").append(if (memberIndex == report.members.lastIndex) "" else ",").append('\n')
        }
        append("      ]\n")
        append("    }").append(if (index == reports.lastIndex) "" else ",").append('\n')
    }
    append("  ],\n")
    val totals = reports.fold(intArrayOf(0, 0, 0, 0, 0, 0, 0)) { sum, report ->
        intArrayOf(
            sum[0] + report.methodsTotal, sum[1] + report.methodsGenerated,
            sum[2] + report.methodsCoveredByProperty, sum[3] + report.methodsSkipped.values.sum(),
            sum[4] + report.propertiesTotal, sum[5] + report.propertiesGenerated,
            sum[6] + report.propertiesSkipped.values.sum(),
        )
    }
    append("  \"totals\": {\n")
    append("    \"classes\": ").append(reports.size).append(",\n")
    append("    \"membersListed\": ").append(reports.sumOf { it.members.size }).append(",\n")
    append("    \"methodsTotal\": ").append(totals[0]).append(", \"methodsGenerated\": ").append(totals[1])
    append(", \"methodsCoveredByProperty\": ").append(totals[2]).append(", \"methodsSkipped\": ").append(totals[3]).append(",\n")
    append("    \"propertiesTotal\": ").append(totals[4]).append(", \"propertiesGenerated\": ").append(totals[5])
    append(", \"propertiesSkipped\": ").append(totals[6]).append('\n')
    append("  }\n")
    append("}\n")
}

/**
 * One JSON string. The report carries engine type names, refusal reasons and emitted Kotlin declarations — the
 * last of which contain `"` (a transcribed default like `"hero"`) — so escaping is not optional. This build has
 * no JSON writer on its classpath (`--offline`, no repository), hence the hand-rolled one.
 */
fun jsonString(value: String): String =
    "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"")
        .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t") + "\""

/**
 * Reason → count. A reason names the offending engine type, so it is escaped here rather than pulled from a
 * library: this build has no JSON writer, and the only characters that can reach this are those of a type name.
 */
fun jsonCounts(counts: Map<String, Int>): String =
    if (counts.isEmpty()) "{}" else counts.entries.sortedBy { it.key }.joinToString(", ", "{ ", " }") {
        "\"" + it.key.replace("\\", "\\\\").replace("\"", "\\\"") + "\": " + it.value
    }

// --- the tasks ----------------------------------------------------------------------------------------

tasks.register("verifyEngineApi") {
    group = "godot-kotlin"
    description = "Fails the build when a hand-written method hash in the binding disagrees with the pinned extension_api.json"
    val sourceRoot = file("src/nativeMain/kotlin")
    inputs.file(apiDump)
    inputs.dir(sourceRoot)
    doLast {
        val api = parseEngineApi(apiDump)
        val claims = mirroredHashes(sourceRoot)
        val problems = ArrayList<String>()
        for (claim in claims) {
            val engine = api[claim.className]?.methods?.firstOrNull { it.name == claim.methodName }
            when {
                engine == null -> problems += "${claim.site}: ${claim.className}.${claim.methodName} is not a method of $apiVersion"
                engine.hash != claim.hash -> problems +=
                    "${claim.site}: ${claim.className}.${claim.methodName} says ${claim.hash}, the dump says ${engine.hash}"
            }
        }
        if (problems.isNotEmpty()) {
            throw org.gradle.api.GradleException(
                "extension_api.json and the binding disagree:\n" +
                    problems.joinToString("\n") { "  - $it" } +
                    "\n${claims.size} hand-written hashes checked against ${api.size} classes.",
            )
        }
        logger.lifecycle("verifyEngineApi: ${claims.size} hand-written method hashes match the pinned $apiVersion dump")
    }
}

tasks.register("generateEngineApi") {
    group = "godot-kotlin"
    description = "Generates godot.api from the pinned extension_api.json and writes logs/development/api-coverage.json"
    dependsOn("verifyEngineApi")
    val scriptingDir = file("src/nativeMain/kotlin/godot/scripting")
    inputs.file(apiDump)
    inputs.dir(scriptingDir)
    outputs.dir(generatedApiDir)
    outputs.file(coverageReport)
    doLast {
        val api = parseEngineApi(apiDump)
        val result = buildModel(api, handWrittenMemberNames(scriptingDir))
        val manifest = emit(result, api, generatedApiDir, parseEngineEnums(apiDump))
        val problems = reconcile(result)
        if (problems.isNotEmpty()) {
            throw org.gradle.api.GradleException(
                "the coverage report does not describe this build:\n" +
                    problems.joinToString("\n") { "  - $it" },
            )
        }
        val claims = mirroredHashes(file("src/nativeMain/kotlin"))
        coverageReport.parentFile.mkdirs()
        coverageReport.writeText(renderCoverageJson(result.reports, claims.size, manifest))
        val totals = result.reports.fold(intArrayOf(0, 0, 0, 0)) { sum, report ->
            intArrayOf(
                sum[0] + report.methodsGenerated, sum[1] + report.methodsSkipped.values.sum(),
                sum[2] + report.propertiesGenerated, sum[3] + report.propertiesSkipped.values.sum(),
            )
        }
        logger.lifecycle(
            "generateEngineApi: ${result.reports.size} classes, ${result.methods.size} methods and " +
                "${result.properties.size} properties emitted; ${totals[1]} methods and ${totals[3]} properties " +
                "skipped with reasons in ${coverageReport.name}",
        )
        logger.lifecycle(
            "generateEngineApi: ${result.reports.sumOf { it.members.size }} member(s) listed one by one " +
                "(input ${manifest.input.take(16)}, generated ${manifest.generated.take(16)}); the report's counts " +
                "were re-derived from that list and from the emitted sources",
        )
    }
}
