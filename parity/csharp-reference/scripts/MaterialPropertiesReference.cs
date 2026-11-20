using Godot;

public partial class MaterialPropertiesReference : Material
{
    private bool _pass;
    private bool _priority;

    public void kotlin_material_options(bool nextPass, bool renderPriority)
    {
        _pass = nextPass;
        _priority = renderPriority;
        NotifyPropertyListChanged();
    }

    public override bool _CanDoNextPass() => _pass;
    public override bool _CanUseRenderPriority() => _priority;
}
