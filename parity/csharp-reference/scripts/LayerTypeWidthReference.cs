using Godot;

public partial class LayerTypeWidthReference : TextureLayered
{
    private uint _kind;

    public void kotlin_reply(uint kind) => _kind = kind;

    public override uint _GetLayeredType() => _kind;
}
