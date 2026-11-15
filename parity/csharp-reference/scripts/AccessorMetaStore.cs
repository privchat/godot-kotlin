// C# counterpart of binding/src/scripts/kotlin/accessor_meta_store.kt (P5-322, matrix 2.9). The accessor-backed
// exports run the author's getter on every engine read and the author's setter on every engine write, exactly as
// Kotlin's do: the trampolines spell `((AccessorMetaStore)godotObject).@hp` (ScriptPropertiesGenerator.cs:374-419),
// so they go through the property, not a field. A C# property initializer writes the backing store directly, which
// is why `hpWrites` is 0 at mount on both sides.
//
// Three spellings differ from Kotlin by language rule, and the shared driver records them as data lines:
//   1. `doubled` carries NO [Export] here. A get-only [Export] property is a compile error
//      (ScriptPropertyDefValGenerator.cs:168-176 ExportedMemberIsReadOnlyRule; ScriptPropertiesGenerator.cs:512-521
//      quits early for the same shape), so the engine-readable computed property is a plain script variable instead.
//   2. `hpWrites`, `derived`, `_hp` and `_title` are all Godot properties here: C# registers every compatible
//      property and field regardless of [Export] or accessibility (ScriptPropertiesGenerator.cs:120-130,
//      ExtensionMethods.cs:365-396) and gives the non-exported ones ScriptVariable-only usage (:665-669). Kotlin
//      puts only @Export properties in the list (script-tables.gradle.kts:6949-6966).
//   3. No `_property_can_revert`/`_property_get_revert` override is generated, so property_can_revert answers false
//      and property_get_revert answers null (core/object/object.cpp:652-687 has no fallback to the script's
//      default-value table). GetGodotPropertyDefaultValues below the TOOLS guard feeds the editor, not this channel.
using System;
using Godot;

public partial class AccessorMetaStore : Node2D
{
    private const long DoubledSeed = 4;

    [Export] public string label = "accessormeta";

    public long hpWrites = 0;

    private long _hp = 10;
    private string _title = "Knight";

    [Export]
    public long hp
    {
        get => _hp;
        set
        {
            hpWrites += 1;
            _hp = Math.Clamp(value, 0, 100);
        }
    }

    [Export]
    public string title
    {
        get => _title.ToUpperInvariant();
        set => _title = value.Trim().Replace('-', '_');
    }

    public long doubled => DoubledSeed * 2;

    public long derived => hp * 2;

    public string kotlin_state() => $"script=AccessorMetaStore label={label}";
    public string kotlin_accessors() => $"hp={hp} writes={hpWrites} title={title} doubled={doubled}";
    public string kotlin_hp() => hp.ToString();
    public string kotlin_title() => title;
    public string kotlin_writes() => hpWrites.ToString();
    public string kotlin_doubled() => doubled.ToString();
    public string kotlin_derived() => derived.ToString();
    public long kotlin_plain(long x) => x * 2;
}