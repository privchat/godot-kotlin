using Godot;

[Tool]
public partial class ContainerFlags : Container
{
    private bool _alternate;
    private long _horizontalAsks;
    private long _verticalAsks;

    public override int[] _GetAllowedSizeFlagsHorizontal()
    {
        _horizontalAsks++;
        return _alternate ? [8, 2] : [4, 1, 4, 123];
    }

    public override int[] _GetAllowedSizeFlagsVertical()
    {
        _verticalAsks++;
        return _alternate ? [16, 1] : [];
    }

    public void kotlin_configure() => _alternate = true;
    public long kotlin_horizontal_asks() => _horizontalAsks;
    public long kotlin_vertical_asks() => _verticalAsks;
}
