using System;
using System.Linq;
using Godot;

public partial class RdTextureBridgeReference : Node
{
    public void allocate(
        RDTextureFormat flatFormat, RDTextureFormat arrayFormat, RDTextureFormat volumeFormat,
        RDTextureView view, byte[] first, byte[] second, byte[] red, byte[] green, Callable done)
    {
        var device = RenderingServer.GetRenderingDevice();
        var flat = device.TextureCreate(flatFormat, view, new Godot.Collections.Array<byte[]> { first });
        var replacement = device.TextureCreate(flatFormat, view, new Godot.Collections.Array<byte[]> { second });
        var layers = device.TextureCreate(arrayFormat, view, new Godot.Collections.Array<byte[]> { red, green });
        var volume = device.TextureCreate(volumeFormat, view, new Godot.Collections.Array<byte[]> { red.Concat(green).ToArray() });
        done.CallDeferred(flat, replacement, layers, volume, OS.GetThreadCallerId());
    }

    public void attach(
        Texture2Drd flat, TextureLayeredRD layers, Texture3Drd volume,
        Rid flatId, Rid arrayId, Rid volumeId)
    {
        flat.TextureRdRid = flatId;
        layers.TextureRdRid = arrayId;
        volume.TextureRdRid = volumeId;
    }

    public void attach_layered(TextureLayeredRD texture, Rid id) => texture.TextureRdRid = id;

    public void bind_material(ShaderMaterial material, Texture texture) => material.SetShaderParameter("pixels", texture);

    public bool cleared(Texture2Drd flat, TextureLayeredRD layers, Texture3Drd volume) =>
        !flat.TextureRdRid.IsValid && !layers.TextureRdRid.IsValid && !volume.TextureRdRid.IsValid;

    public void dispatch(Rid texture, RDShaderSource source, RDUniform uniform, Callable done)
    {
        var device = RenderingServer.GetRenderingDevice();
        using var spirv = device.ShaderCompileSpirVFromSource(source, false);
        if (spirv.GetStageCompileError(RenderingDevice.ShaderStage.Compute).Length != 0)
            throw new InvalidOperationException("Could not compile the storage texture shader.");
        var shader = device.ShaderCreateFromSpirV(spirv);
        Rid pipeline = default, uniformSet = default;
        try
        {
            if (!shader.IsValid)
                throw new InvalidOperationException("Could not create the storage texture shader.");
            pipeline = device.ComputePipelineCreate(shader);
            uniform.UniformType = RenderingDevice.UniformType.Image;
            uniform.Binding = 0;
            uniform.AddId(texture);
            uniformSet = device.UniformSetCreate(new Godot.Collections.Array<RDUniform> { uniform }, shader, 0);
            if (!pipeline.IsValid || !uniformSet.IsValid)
                throw new InvalidOperationException("Could not create the storage texture pipeline.");
            var list = device.ComputeListBegin();
            device.ComputeListBindComputePipeline(list, pipeline);
            device.ComputeListBindUniformSet(list, uniformSet, 0);
            device.ComputeListDispatch(list, 1, 1, 1);
            device.ComputeListEnd();
        }
        finally
        {
            if (uniformSet.IsValid) device.FreeRid(uniformSet);
            if (pipeline.IsValid) device.FreeRid(pipeline);
            if (shader.IsValid) device.FreeRid(shader);
        }
        done.CallDeferred(OS.GetThreadCallerId());
    }

    public void dispose(Rid flat, Rid replacement, Rid layers, Rid volume, Callable done)
    {
        var device = RenderingServer.GetRenderingDevice();
        Rid[] textures = [flat, replacement, layers, volume];
        var borrowedSourcesLive = textures.All(device.TextureIsValid);
        foreach (var id in textures.Where(device.TextureIsValid))
            device.FreeRid(id);
        done.CallDeferred(borrowedSourcesLive, !textures.Any(device.TextureIsValid),
            IsInstanceValid(device), OS.GetThreadCallerId());
    }
}
