using Godot;

public partial class WindowMinimum : Window
{
    private Vector2 _minimum = new(80, 60);
    private long _asks;
    public override Vector2 _GetContentsMinimumSize() { _asks++; return _minimum; }
    public void kotlin_configure(Vector2 value) { _minimum = value; }
    public long kotlin_asks() => _asks;
    public string kotlin_state() => "script=KotlinWindowMinimum";
}
