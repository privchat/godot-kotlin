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
            var caller = OS.GetThreadCallerId();
            var callback = Callable.From<byte[]>(dataBytes =>
            {
                var current = OS.GetThreadCallerId();
                if (current != caller)
                {
                    GD.Print($"MIP_CALLBACK foreign={current} caller={caller}");
                    return;
                }
                snapshots.Add(dataBytes);
            });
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

            GD.Print($"MIP_CALLBACK caller={caller} bytes={initial.Length} owned={snapshots.Count}");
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

    public bool cube_round(RDTextureFormat format, RDTextureView view, byte[] seed)
    {
        using var formatRef = format;
        using var viewRef = view;
        int faces = checked((int)format.ArrayLayers);
        if (faces != 6 && faces != 12)
            return false;
        var device = RenderingServer.CreateLocalRenderingDevice();
        if (device == null)
            return false;
        var id = device.GetInstanceId();
        bool released;
        try
        {
            var data = new Godot.Collections.Array<byte[]>();
            for (int face = 0; face < faces; face++)
                data.Add(seed.Select(value => unchecked((byte)(value + face))).ToArray());
            var texture = device.TextureCreate(format, view, data);
            if (!texture.IsValid)
                return false;
            try
            {
                var snapshots = new List<byte[]>();
                for (int face = 0; face < faces; face++)
                    snapshots.Add(device.TextureGetData(texture, (uint)face));
                var replacement = seed.Select(value => unchecked((byte)(value + 128))).ToArray();
                int changed = faces - 6;
                if (device.TextureUpdate(texture, (uint)changed, replacement) != Error.Ok)
                    return false;
                for (int face = 0; face < faces; face++)
                {
                    var expected = face == changed ? replacement : data[face];
                    if (!device.TextureGetData(texture, (uint)face).AsSpan().SequenceEqual(expected) ||
                        !snapshots[face].AsSpan().SequenceEqual(data[face]))
                        return false;
                }
            }
            finally
            {
                device.FreeRid(texture);
            }
            released = !device.TextureIsValid(texture);
        }
        finally
        {
            device.Free();
        }
        return released && !GodotObject.IsInstanceIdValid(id);
    }

    public string tail_pair(RDTextureFormat control, RDTextureFormat target, RDTextureView view,
        byte[] previous, byte[] wanted)
    {
        using var controlRef = control;
        using var targetRef = target;
        using var viewRef = view;
        var rd = RenderingServer.CreateLocalRenderingDevice();
        if (rd == null) return "device-unavailable";
        var id = rd.GetInstanceId();
        Rid first = default, second = default;
        string result;
        try
        {
            byte[] seed = Enumerable.Repeat((byte)37, previous.Length).ToArray();
            var data = new Godot.Collections.Array<byte[]> { seed };
            first = rd.TextureCreate(control, view, data);
            second = rd.TextureCreate(target, view, data);
            bool Match(byte[] a, byte[] b) => rd.TextureGetData(first, 0).SequenceEqual(a)
                && rd.TextureGetData(second, 0).SequenceEqual(b);
            var rows = new List<byte[]>();
            var callback = Callable.From<byte[]>(rows.Add);
            if (!first.IsValid || !second.IsValid || !Match(seed, seed)
                || rd.TextureUpdate(first, 0, previous) != Error.Ok
                || rd.TextureUpdate(second, 0, wanted) != Error.Ok || !Match(previous, wanted)
                || rd.TextureGetDataAsync(first, 0, callback) != Error.Ok
                || rd.TextureGetDataAsync(second, 0, callback) != Error.Ok) return "queue-failed";
            rd.Submit();
            rd.Sync();
            if (!Match(previous, wanted) || rows.Count != 2 || !rows[0].SequenceEqual(previous)
                || rows[1].Length != 176304 || !rows[1].AsSpan()[..^4].SequenceEqual(wanted.AsSpan()[..^4]))
                return "read-failed";
            result = $"correct={Flag(rows[1].SequenceEqual(wanted))} prior={Flag(rows[1].AsSpan()[^4..].SequenceEqual(previous.AsSpan()[^4..]))}";
        }
        finally
        {
            if (second.IsValid) rd.FreeRid(second);
            if (first.IsValid) rd.FreeRid(first);
            rd.Free();
        }
        return $"{result} closed={Flag(!GodotObject.IsInstanceIdValid(id))}";
    }

    public string reuse_pair(RDTextureFormat control, RDTextureFormat target, RDTextureView view,
        byte[] previous, byte[] wanted)
    {
        using var controlRef = control;
        using var targetRef = target;
        using var viewRef = view;
        var rd = RenderingServer.CreateLocalRenderingDevice();
        if (rd == null) return "device-unavailable";
        var id = rd.GetInstanceId();
        Rid first = default, second = default;
        var rows = new List<byte[]>();
        var expected = new List<byte[]>();
        try
        {
            var seed = new Godot.Collections.Array<byte[]> { new byte[176304] };
            first = rd.TextureCreate(control, view, seed);
            second = rd.TextureCreate(target, view, seed);
            var callback = Callable.From<byte[]>(rows.Add);
            for (int i = 0; i < 6; i++)
            {
                var a = previous.ToArray();
                var b = wanted.ToArray();
                a[0] = (byte)(10 + i);
                a[^1] = (byte)(30 + i);
                b[0] = (byte)(50 + i);
                b[^1] = (byte)(70 + i);
                bool forward = i % 2 == 0;
                expected.Add(forward ? a : b);
                expected.Add(forward ? b : a);
                if (rd.TextureUpdate(first, 0, a) != Error.Ok || rd.TextureUpdate(second, 0, b) != Error.Ok
                    || rd.TextureGetDataAsync(forward ? first : second, 0, callback) != Error.Ok
                    || rd.TextureGetDataAsync(forward ? second : first, 0, callback) != Error.Ok)
                    return "queue-failed";
                rd.Submit();
                rd.Sync();
                if (rows.Count != expected.Count || !rd.TextureGetData(first, 0).SequenceEqual(a)
                    || !rd.TextureGetData(second, 0).SequenceEqual(b)) return "read-failed";
            }
        }
        finally
        {
            if (second.IsValid) rd.FreeRid(second);
            if (first.IsValid) rd.FreeRid(first);
            rd.Free();
        }
        int correct = rows.Where((bytes, i) => bytes.SequenceEqual(expected[i])).Count();
        return $"callbacks={rows.Count} correct={correct} closed={Flag(!GodotObject.IsInstanceIdValid(id))}";
    }
}
