using Godot;

public partial class ShaderDefaultTextureRenderReference : Node
{
    private static readonly StringName Sampler = "layers";

    public void set_default(Shader shader, int index, Texture texture)
    {
        shader.SetDefaultTextureParameter(Sampler, texture, index);
        shader.Dispose();
        texture?.Dispose();
    }
}
