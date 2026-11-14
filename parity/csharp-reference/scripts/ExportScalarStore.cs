// C# counterpart of binding/src/scripts/kotlin/export_scalar_store.kt (P5-313, matrix 3.2 + 3.5). Plain scalars
// publish the same hint NONE / hint_string "" / class_name "" and Default|ScriptVariable usage as Kotlin and the
// GDScript twin. The enum is where the languages diverge: C# emits the names-only hint "IDLE,GUARD,CHARGE" for a
// default-valued enum (ScriptPropertiesGenerator.cs:778-784), no class_name (className is only set for Object
// variants, :632-636) and no CLASS_IS_ENUM usage bit (:697). The shared driver records those as data lines, never
// as a shared pass/fail. C# int truncates an out-of-range INT to 32 bits where Kotlin refuses it; the readers below
// are ordinary field reads, formatted to match Kotlin's toString (KFormat for the Double and the Boolean).
using System.Globalization;
using Godot;

public enum ScalarStance { IDLE, GUARD, CHARGE }

public partial class ExportScalarStore : Node2D
{
    [Export] public string label = "scalarstore";
    [Export] public long count = 4;
    [Export] public double ratio = 0.5;
    [Export] public bool armed = true;
    [Export] public int lives = 3;
    [Export] public float pace = 1.5f;
    [Export] public StringName tag = "idle";
    [Export(PropertyHint.Range, "0,100,1")] public int speed = 10;
    [Export] public ScalarStance stance = ScalarStance.GUARD;

    public string kotlin_state() => "script=ExportScalarStore";
    public string kotlin_label() => label;
    public string kotlin_count() => count.ToString();
    public string kotlin_ratio() => KFormat.D(ratio);
    public string kotlin_armed() => KFormat.B(armed);
    public string kotlin_lives() => lives.ToString();
    public string kotlin_pace() => pace.ToString(CultureInfo.InvariantCulture);
    public string kotlin_tag() => tag.ToString();
    public string kotlin_speed() => speed.ToString();
    public string kotlin_stance() => stance.ToString();
}