using System;
using System.Linq;
using Godot;

public partial class NativeIntegerWidthsReference : Resource
{
    public bool native_floating_widths(AudioEffectAmplify gain, Animation animation)
    {
        gain.VolumeDb = (float)1.0000000894069672;
        var rounded = gain.VolumeDb == 1.0000001192092896f;
        gain.VolumeDb = -0.0f;
        var signedZero = BitConverter.SingleToInt32Bits(gain.VolumeDb) == int.MinValue;
        gain.VolumeDb = float.PositiveInfinity;
        var infinity = float.IsPositiveInfinity(gain.VolumeDb);
        gain.VolumeDb = float.NaN;
        var nan = float.IsNaN(gain.VolumeDb);
        gain.VolumeDb = float.MaxValue;
        var maximum = gain.VolumeDb == float.MaxValue;
        gain.VolumeDb = 0.125f;

        animation.Length = 1.0000000000000002;
        var firstDouble = animation.Length == 1.0000000000000002;
        animation.Length = 2.0000000000000004;
        var secondDouble = animation.Length == 2.0000000000000004;
        return rounded && signedZero && infinity && nan && maximum && firstDouble && secondDouble;
    }

    public bool native_integer_widths(StreamPeerBuffer buffer, Node node, InputEventKey key)
    {
        var wide = 1L << 32;
        var codePoint = 0x1f680U;
        node.ProcessPriority = -3;
        key.Unicode = codePoint;
        buffer.Put8(sbyte.MinValue);
        buffer.PutU8(byte.MaxValue);
        buffer.Put16(short.MinValue);
        buffer.PutU16(ushort.MaxValue);
        buffer.Put32(int.MinValue);
        buffer.PutU32(uint.MaxValue);
        buffer.Put64(long.MinValue);
        buffer.PutU64(ulong.MaxValue);

        var size = buffer.GetSize();
        var end = buffer.GetPosition();
        var bytes = buffer.DataArray;
        var signedRefused = RefusesOverflow(() => buffer.Put8(checked((sbyte)(wide + 1))));
        var unsignedRefused = RefusesOverflow(() => buffer.PutU16(checked((ushort)wide)));
        var priorityRefused = RefusesOverflow(() => node.ProcessPriority = checked((int)(wide + 3)));
        var codePointRefused = RefusesOverflow(() => key.Unicode = checked((uint)(wide + codePoint)));
        var unchanged = size == 30 && end == size && buffer.GetSize() == size &&
            buffer.GetPosition() == end && bytes.SequenceEqual(buffer.DataArray) &&
            node.ProcessPriority == -3 && key.Unicode == codePoint;

        buffer.Seek(0);
        var readback = buffer.Get8() == sbyte.MinValue && buffer.GetU8() == byte.MaxValue &&
            buffer.Get16() == short.MinValue && buffer.GetU16() == ushort.MaxValue &&
            buffer.Get32() == int.MinValue && buffer.GetU32() == uint.MaxValue &&
            buffer.Get64() == long.MinValue && buffer.GetU64() == ulong.MaxValue;
        return signedRefused && unsignedRefused && priorityRefused && codePointRefused && unchanged && readback;
    }

    private static bool RefusesOverflow(Action operation)
    {
        try
        {
            operation();
            return false;
        }
        catch (OverflowException)
        {
            return true;
        }
    }
}
