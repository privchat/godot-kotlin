using Godot;

public partial class MaterialPropertiesReference : Material
{
    private bool _pass;
    private bool _priority;
    private bool _textureBlit = true;
    private int _modeQueries;
    private int _shaderQueries;

    public void kotlin_material_options(bool nextPass, bool renderPriority)
    {
        _pass = nextPass;
        _priority = renderPriority;
        NotifyPropertyListChanged();
    }

    public override bool _CanDoNextPass() => _pass;
    public override bool _CanUseRenderPriority() => _priority;

    public void kotlin_shader_mode(bool textureBlit) => _textureBlit = textureBlit;

    public string kotlin_shader_queries() => $"{_modeQueries}:{_shaderQueries}";

    public override Shader.Mode _GetShaderMode()
    {
        _modeQueries++;
        return _textureBlit ? Shader.Mode.TextureBlit : Shader.Mode.CanvasItem;
    }

    public override Rid _GetShaderRid()
    {
        _shaderQueries++;
        return default;
    }
}
