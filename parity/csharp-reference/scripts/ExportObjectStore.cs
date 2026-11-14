// C# counterpart of binding/src/scripts/kotlin/export_object_store.kt (P5-314, matrix 3.3). A Resource-derived export
// publishes the same type OBJECT / hint ResourceType / hint_string = class_name = the class, a Node-derived export
// hint NodeType, and Default|ScriptVariable usage as Kotlin and the GDScript twin (ScriptPropertiesGenerator.cs:789-810
// sets the hint and hintString from the class, :632-636 sets className for Object variants, :697 the usage). The shared
// driver records two runtime facts as data, never as a shared pass/fail. A wrong-class write keeps the prior value on
// both sides (the printed fingerprint matches), but here the marshalled setter throws InvalidCastException so the engine
// prints one ERROR line, where Kotlin refuses silently (prop_set_fail, no ERROR line). The RefCounted reference count
// differs in the OWNERSHIP line: Kotlin takes one explicit lease released on null (refs_after_null drops to 1), C# relies
// on GC (refs_after_null stays 2). The readers are ordinary field reads formatted to match Kotlin's fingerprint.
using Godot;

public partial class ExportObjectStore : Node2D
{
    [Export] public Texture2D icon;
    [Export] public Node2D body;
    [Export] public LabelSettings settings;

    public string kotlin_state() => "script=ExportObjectStore";
    public string kotlin_icon() => icon == null ? "none" : $"{icon.GetWidth()}x{icon.GetHeight()}";
    public string kotlin_body() => body == null ? "none" : body.Name.ToString();
    public string kotlin_settings() => settings == null ? "none" : settings.FontSize.ToString();
}