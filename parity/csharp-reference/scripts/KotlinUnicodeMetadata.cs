using Godot;

public partial class KotlinUnicodeMetadata : Node
{
    [Export]
    public long 得点 { get; set; } = 7;

    [Signal]
    public delegate void 更新EventHandler(long 値);

    public long 倍量(long 値) => 値 * 2;

    public void kotlin_emit_unicode(long value) => EmitSignal(SignalName.更新, value);

    public Signal kotlin_roundtrip_signal(Signal value) => value;
}
