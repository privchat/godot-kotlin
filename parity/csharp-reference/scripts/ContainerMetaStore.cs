// P5-318 — the C# side of the matrix 1.10 container-API parity cell. The shared driver container_meta_probe.gd loads
// this class in the official .NET reference project exactly where the Kotlin project loads ContainerMetaStore.kt.
// Every method crosses a container boundary through Godot.Collections.Array<T>/Dictionary<K,V>: the source generator
// maps those to Variant ARRAY(28)/DICTIONARY(27) and hardcodes hint=PropertyHint.None(0)/hint_string="" for every
// method arg/return (ScriptMethodsGenerator.cs:359-376, MarshalUtils.cs:81-84), the same shape Kotlin publishes for
// List<T>/Map<K,V>. The trampoline bare-wraps an incoming untyped GDScript array (VariantUtils.ConvertToArray<T>,
// Array.cs:1188-1193) and coerces each element on access (_to_int), so the round-trip values match Kotlin. A List<T>
// parameter is NOT accepted here — ConvertManagedTypeToMarshalType has no List case and HasGodotCompatibleSignature
// silently drops the whole method (MarshalUtils.cs:88-249, ExtensionMethods.cs:338-344); that direct-List capability
// is Kotlin-only, recorded as the language difference.
using Godot;
using Godot.Collections;

public partial class ContainerMetaStore : Node2D
{
    [Export] public string label = "containermeta";

    public string kotlin_state() => "script=ContainerMetaStore label=" + label;

    public long kotlin_sum(Array<long> items)
    {
        long total = 0;
        foreach (long item in items) total += item;
        return total;
    }

    public Array<long> kotlin_scale(Array<long> items, long factor)
    {
        var result = new Array<long>();
        foreach (long item in items) result.Add(item * factor);
        return result;
    }

    public long kotlin_total(Dictionary<string, long> values)
    {
        long total = 0;
        foreach (var entry in values) total += entry.Value;
        return total;
    }

    public Dictionary<string, long> kotlin_tally(Array<string> items)
    {
        var result = new Dictionary<string, long>();
        foreach (string item in items)
            result[item] = result.TryGetValue(item, out long previous) ? previous + 1 : 1;
        return result;
    }

    public Dictionary<int, Array<long>> kotlin_int32_dictionary_keys(Dictionary<int, Array<long>> rows)
    {
        var copy = new Dictionary<int, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                row.Add(entry.Value[index]);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    public Dictionary<uint, Array<long>> kotlin_uint32_dictionary_keys(Dictionary<uint, Array<long>> rows)
    {
        var copy = new Dictionary<uint, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                row.Add(entry.Value[index]);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    public Array<Array<double>> kotlin_double_array_rows(Array<Array<double>> rows)
    {
        var copy = new Array<Array<double>>();
        foreach (var source in rows)
        {
            var row = new Array<double>();
            for (int index = source.Count - 1; index >= 0; index--)
                row.Add(source[index]);
            copy.Add(row);
        }
        return copy;
    }

    public Dictionary<sbyte, Array<long>> kotlin_int8_dictionary_keys(Dictionary<sbyte, Array<long>> rows)
    {
        var copy = new Dictionary<sbyte, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                row.Add(entry.Value[index]);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    public Dictionary<byte, Array<long>> kotlin_uint8_dictionary_keys(Dictionary<byte, Array<long>> rows)
    {
        var copy = new Dictionary<byte, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                row.Add(entry.Value[index]);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    public Dictionary<short, Array<long>> kotlin_int16_dictionary_keys(Dictionary<short, Array<long>> rows)
    {
        var copy = new Dictionary<short, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                row.Add(entry.Value[index]);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    public Dictionary<ushort, Array<long>> kotlin_uint16_dictionary_keys(Dictionary<ushort, Array<long>> rows)
    {
        var copy = new Dictionary<ushort, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                row.Add(entry.Value[index]);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    public Dictionary<Godot.Error, Array<long>> kotlin_enum_key_rows(Dictionary<Godot.Error, Array<long>> rows)
    {
        var copy = new Dictionary<Godot.Error, Array<long>>();
        foreach (var entry in rows)
        {
            var row = new Array<long>();
            foreach (long item in entry.Value) row.Add(item);
            copy.Add(entry.Key, row);
        }
        return copy;
    }

    [Export]
    public Dictionary<Godot.Error, Array<double>> enumDoubleRows = new()
    {
        { Godot.Error.Unavailable, new Array<double> { 0.125 } },
    };

    public Dictionary<Godot.Error, Array<double>> kotlin_enum_key_double_rows(Dictionary<Godot.Error, Array<double>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<double>>();
        foreach (var entry in rows)
        {
            var copy = new Array<double>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<string>> kotlin_enum_key_text_rows(Dictionary<Godot.Error, Array<string>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<string>>();
        foreach (var entry in rows)
        {
            var copy = new Array<string>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<int>> kotlin_enum_key_int32_rows(Dictionary<Godot.Error, Array<int>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<int>>();
        foreach (var entry in rows)
        {
            var copy = new Array<int>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<uint>> kotlin_enum_key_uint32_rows(Dictionary<Godot.Error, Array<uint>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<uint>>();
        foreach (var entry in rows)
        {
            var copy = new Array<uint>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<short>> kotlin_enum_key_int16_rows(Dictionary<Godot.Error, Array<short>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<short>>();
        foreach (var entry in rows)
        {
            var copy = new Array<short>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<ushort>> kotlin_enum_key_uint16_rows(Dictionary<Godot.Error, Array<ushort>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<ushort>>();
        foreach (var entry in rows)
        {
            var copy = new Array<ushort>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<sbyte>> kotlin_enum_key_int8_rows(Dictionary<Godot.Error, Array<sbyte>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<sbyte>>();
        foreach (var entry in rows)
        {
            var copy = new Array<sbyte>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }

    public Dictionary<Godot.Error, Array<byte>> kotlin_enum_key_uint8_rows(Dictionary<Godot.Error, Array<byte>> rows)
    {
        var result = new Dictionary<Godot.Error, Array<byte>>();
        foreach (var entry in rows)
        {
            var copy = new Array<byte>();
            for (int index = entry.Value.Count - 1; index >= 0; index--)
                copy.Add(entry.Value[index]);
            result.Add(entry.Key, copy);
        }
        return result;
    }
}
