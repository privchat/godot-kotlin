using System;
using System.Collections.Generic;
using System.Linq;
using Godot;

public partial class ComputeReadbackReference : Node
{
    private string payloadResult = "";
    private RenderingDevice localDevice;

    private readonly Queue<byte[]> queueSnapshots = new();

    private Rid pendingTexture;
    private int pendingReads;
    private bool pendingMatched;

    public bool begin_exit_read(RDTextureFormat format, RDTextureView view, byte[] bytes)
    {
        if (localDevice == null || pendingTexture.IsValid || queueSnapshots.Count != 0)
            return false;
        var texture = localDevice.TextureCreate(format, view, new Godot.Collections.Array<byte[]> { bytes });
        if (!texture.IsValid)
            return false;
        pendingReads = 0;
        pendingMatched = false;
        var callback = Callable.From<byte[]>(data =>
        {
            pendingReads++;
            pendingMatched = data.SequenceEqual(bytes);
        });
        if (localDevice.TextureGetDataAsync(texture, 0, callback) != Error.Ok)
        {
            localDevice.FreeRid(texture);
            return false;
        }
        pendingTexture = texture;
        localDevice.Submit();
        return pendingReads == 0;
    }

    public override void _ExitTree()
    {
        if (localDevice == null)
            return;
        var texture = pendingTexture;
        bool closed;
        try
        {
            if (texture.IsValid)
            {
                try { localDevice.Sync(); }
                finally { localDevice.FreeRid(texture); }
            }
        }
        finally
        {
            pendingTexture = default;
            queueSnapshots.Clear();
            closed = close_device();
        }
        if (texture.IsValid)
            GD.Print($"EXIT_READ count={pendingReads} matched={pendingMatched.ToString().ToLowerInvariant()} closed={closed.ToString().ToLowerInvariant()}");
    }

    public bool capture_texture(Rid texture)
    {
        if (localDevice == null || pendingTexture.IsValid || queueSnapshots.Count >= 2 ||
            !texture.IsValid || !localDevice.TextureIsValid(texture))
            return false;
        var before = queueSnapshots.Count;
        var callback = Callable.From<byte[]>(queueSnapshots.Enqueue);
        if (localDevice.TextureGetDataAsync(texture, 0, callback) != Error.Ok)
            return false;
        var deferred = queueSnapshots.Count == before;
        localDevice.Submit();
        localDevice.Sync();
        return deferred && queueSnapshots.Count == before + 1;
    }

    public byte[] take_texture_snapshot()
    {
        return localDevice == null && queueSnapshots.Count > 0 ? queueSnapshots.Dequeue() : Array.Empty<byte>();
    }

    public RenderingDevice create_device()
    {
        if (localDevice != null || queueSnapshots.Count != 0)
            throw new InvalidOperationException("A local device is already open.");
        localDevice = RenderingServer.CreateLocalRenderingDevice();
        return localDevice;
    }

    public bool close_device()
    {
        if (localDevice == null || pendingTexture.IsValid)
            return false;
        var device = localDevice;
        localDevice = null;
        var id = device.GetInstanceId();
        device.Free();
        return !IsInstanceIdValid(id);
    }

    public string readback(
        RenderingDevice device, RDShaderSource source, RDUniform uniform,
        byte[] input, byte[] expected, uint groups)
    {
        using var shaderSource = source;
        using var bufferUniform = uniform;
        using var spirv = device.ShaderCompileSpirVFromSource(shaderSource, false);
        if (spirv == null)
            return "compile-null";
        var error = spirv.GetStageCompileError(RenderingDevice.ShaderStage.Compute);
        if (error.Length != 0)
            return $"compile: {error}";
        var shader = device.ShaderCreateFromSpirV(spirv);
        if (!shader.IsValid)
            return "shader";

        Rid pipeline = default, buffer = default, uniformSet = default;
        var snapshots = new List<byte[]>();
        try
        {
            pipeline = device.ComputePipelineCreate(shader);
            buffer = device.StorageBufferCreate((uint)input.Length, input);
            if (!pipeline.IsValid || !buffer.IsValid)
                return "allocation";
            bufferUniform.UniformType = RenderingDevice.UniformType.StorageBuffer;
            bufferUniform.Binding = 0;
            bufferUniform.AddId(buffer);
            uniformSet = device.UniformSetCreate(new Godot.Collections.Array<RDUniform> { bufferUniform }, shader, 0);
            if (!uniformSet.IsValid)
                return "uniform-set";

            var list = device.ComputeListBegin();
            device.ComputeListBindComputePipeline(list, pipeline);
            device.ComputeListBindUniformSet(list, uniformSet, 0);
            device.ComputeListDispatch(list, groups, 1, 1);
            device.ComputeListEnd();

            var capture = Callable.From<byte[]>(snapshots.Add);
            int negativeOffset = -1;
            var rejected = false;
            try
            {
                device.BufferGetDataAsync(buffer, capture, checked((uint)negativeOffset), 4);
            }
            catch (OverflowException)
            {
                rejected = true;
            }
            const int partialLength = 12;
            var asyncFull = device.BufferGetDataAsync(buffer, capture);
            var asyncPart = device.BufferGetDataAsync(buffer, capture, 4, partialLength);
            if (asyncFull != Error.Ok || asyncPart != Error.Ok)
                return "readback-queue";
            device.Submit();
            device.Sync();

            var synchronous = device.BufferGetData(buffer);
            if (snapshots.Count != 2 || !snapshots[0].AsSpan().SequenceEqual(expected) ||
                !snapshots[1].AsSpan().SequenceEqual(expected.AsSpan(4, partialLength)))
                return $"async: sizes={string.Join(", ", snapshots.Select(snapshot => snapshot.Length))}";
            if (!synchronous.AsSpan().SequenceEqual(expected))
                return "sync";
            if (!rejected)
                return "unsigned-offset";
        }
        finally
        {
            if (uniformSet.IsValid)
                device.FreeRid(uniformSet);
            if (buffer.IsValid)
                device.FreeRid(buffer);
            if (pipeline.IsValid)
                device.FreeRid(pipeline);
            device.FreeRid(shader);
        }

        return !device.UniformSetIsValid(uniformSet) && !device.ComputePipelineIsValid(pipeline)
            ? "complete"
            : "cleanup";
    }

    public Callable byte_payload_probe() => Callable.From<Variant>(value =>
    {
        payloadResult = value.VariantType == Variant.Type.PackedByteArray
            ? value.AsByteArray().Length == 0 ? "empty" : "nonempty"
            : "rejected";
    });

    public string payload_result() => payloadResult;
}
