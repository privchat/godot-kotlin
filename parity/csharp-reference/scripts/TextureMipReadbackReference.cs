using System;
using System.Collections.Generic;
using System.Linq;
using Godot;

public partial class TextureMipReadbackReference : Node
{
    public string texture_round(RDTextureFormat format, RDTextureView view, byte[] initial,
        byte[] second, byte[] updated)
    {
        using var formatRef = format;
        using var viewRef = view;
        var device = RenderingServer.CreateLocalRenderingDevice();
        if (device == null)
            return "device-unavailable";
        var id = device.GetInstanceId();
        string result;
        try
        {
            result = RunRound(device, formatRef, viewRef, initial, second, updated);
        }
        finally
        {
            device.Free();
        }
        return $"{result} device_closed={Flag(!GodotObject.IsInstanceIdValid(id))}";
    }

    private static string RunRound(RenderingDevice device, RDTextureFormat format, RDTextureView view,
        byte[] initial, byte[] second, byte[] updated)
    {
        bool hasSecondLayer = format.ArrayLayers == 2;
        var lastLayer = format.ArrayLayers - 1;
        var last = hasSecondLayer ? second : initial;
        var data = new Godot.Collections.Array<byte[]> { initial };
        if (hasSecondLayer)
            data.Add(second);
        var texture = device.TextureCreate(format, view, data);
        if (!texture.IsValid)
            return "texture-unavailable";

        var snapshots = new List<byte[]>();
        string result;
        try
        {
            var callback = Callable.From<byte[]>(snapshots.Add);
            bool rejected = false;
            int negativeLayer = -1;
            try
            {
                device.TextureGetDataAsync(texture, checked((uint)negativeLayer), callback);
            }
            catch (OverflowException)
            {
                rejected = true;
            }
            var lastQueued = device.TextureGetDataAsync(texture, lastLayer, callback);
            var firstQueued = device.TextureGetDataAsync(texture, 0, callback);
            device.Submit();
            device.Sync();
            if (lastQueued != Error.Ok || firstQueued != Error.Ok || snapshots.Count != 2)
                return $"initial-requests failed callbacks={snapshots.Count}";

            var beforeUpdate = snapshots.Select(snapshot => (byte[])snapshot.Clone()).ToArray();
            bool sync = device.TextureGetData(texture, lastLayer).AsSpan().SequenceEqual(last) &&
                device.TextureGetData(texture, 0).AsSpan().SequenceEqual(initial);
            bool async = snapshots[0].AsSpan().SequenceEqual(last) && snapshots[1].AsSpan().SequenceEqual(initial);
            var update = device.TextureUpdate(texture, lastLayer, updated);
            var updatedQueued = device.TextureGetDataAsync(texture, lastLayer, callback);
            device.Submit();
            device.Sync();
            if (update != Error.Ok || updatedQueued != Error.Ok || snapshots.Count != 3)
                return $"update-request failed callbacks={snapshots.Count}";

            bool unchanged = !hasSecondLayer || device.TextureGetData(texture, 0).AsSpan().SequenceEqual(initial);
            bool updatedSync = device.TextureGetData(texture, lastLayer).AsSpan().SequenceEqual(updated) && unchanged;
            bool updatedAsync = snapshots[2].AsSpan().SequenceEqual(updated);
            bool stable = snapshots[0].AsSpan().SequenceEqual(beforeUpdate[0]) &&
                snapshots[1].AsSpan().SequenceEqual(beforeUpdate[1]);
            result = $"bytes={initial.Length} sync={Flag(sync)} async={Flag(async)} updated_sync={Flag(updatedSync)} " +
                $"updated_async={Flag(updatedAsync)} snapshots={Flag(stable)} uint_refused={Flag(rejected)}";
        }
        finally
        {
            device.FreeRid(texture);
        }
        return $"{result} rid_freed={Flag(!device.TextureIsValid(texture))}";
    }

    private static string Flag(bool value) => value ? "true" : "false";
}
