using Godot;

[Tool]
public partial class ShaderDefaultTextureClearReference : EditorPlugin
{
    private static readonly StringName Sampler = "layers";

    public void bind_defaults(Shader shader, Texture first, Texture second)
    {
        shader.SetDefaultTextureParameter(Sampler, first);
        shader.SetDefaultTextureParameter(Sampler, second, 1);
        // The GDScript driver owns these resources and measures their native lifetimes.
        shader.Dispose();
        first.Dispose();
        second.Dispose();
    }

    public void clear_default(Shader shader, int index)
    {
        shader.SetDefaultTextureParameter(Sampler, null, index);
        shader.Dispose();
    }

    public void bind_default(Shader shader, Texture value)
    {
        shader.SetDefaultTextureParameter(Sampler, value);
        shader.Dispose();
        value.Dispose();
    }
}
