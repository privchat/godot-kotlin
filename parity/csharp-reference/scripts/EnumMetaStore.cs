// P5-319 — the C# side of the matrix 1.12 enum parity cell. The shared driver enum_meta_probe.gd loads this class
// in the official .NET reference project exactly where the Kotlin project loads EnumMetaStore.kt. Every enum crosses
// the method boundary as its ordinal INT: the source generator maps MarshalType.Enum to VariantType.Int(2)
// (MarshalUtils.cs:61, recognized at :124-125) and hardcodes hint=PropertyHint.None(0)/hint_string="" for every method
// arg/return (ScriptMethodsGenerator.cs:361-375), the same boundary shape Kotlin publishes for a script `enum class`.
// The trampoline reinterprets the incoming INT as the enum (VariantUtils.ConvertTo<Posture>, VariantUtils.generic.cs:
// 402-415) and the returned enum as its underlying int (CreateFrom<Posture>, :201-232), so the in-range ordinal values
// match Kotlin. What differs (recorded as data by the driver): propUsage stays PropertyUsageFlags.Default(6) and
// className stays null for a non-Object type (ScriptMethodsGenerator.cs:363, :369-371), where Kotlin sets
// CLASS_IS_ENUM(65542) and class_name="EnumMetaStore.Posture"; and an out-of-range ordinal is accepted here (no range
// validation in ConvertTo<T>) where Kotlin's enumArg refuses it — a source-level difference, not called in-range here.
using Godot;

public partial class EnumMetaStore : Node2D
{
    public enum Posture { Idle, Guard, Charge }

    [Export] public string label = "enummeta";

    public string kotlin_state() => "script=EnumMetaStore label=" + label;

    public long kotlin_rank(Posture stance) => (long)stance;

    public Posture kotlin_next(Posture stance) => stance switch
    {
        Posture.Idle => Posture.Guard,
        Posture.Guard => Posture.Charge,
        _ => Posture.Idle,
    };

    public enum SparsePosture : long { Idle = -7, Guard = 42, Charge = 4294967297 }

    public SparsePosture next_sparse(SparsePosture stance) => stance switch
    {
        SparsePosture.Idle => SparsePosture.Guard,
        SparsePosture.Guard => SparsePosture.Charge,
        SparsePosture.Charge => SparsePosture.Idle,
        _ => throw new System.ArgumentOutOfRangeException(nameof(stance)),
    };

    public long kotlin_plain(long x) => x * 2;
}