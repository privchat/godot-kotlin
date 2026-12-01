using Godot;
using FileAccess = Godot.FileAccess;
using Godot.Collections;

public partial class KotlinFileDictionaryIdentity : Node
{
    public string verify_values(string path, Node unrelated)
    {
        using var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null)
            return "open_failed";

        var checks = LookupValues(input, unrelated, out ulong nodeId, out ulong assetId);
        var released = nodeId != 0 && assetId != 0 &&
            !GodotObject.IsInstanceIdValid(nodeId) && !GodotObject.IsInstanceIdValid(assetId);
        return $"{checks} released={Flag(released)}";
    }

    private static string LookupValues(FileAccess input, Node unrelated, out ulong nodeId, out ulong assetId)
    {
        nodeId = 0;
        assetId = 0;
        using var nodeRecord = input.GetVar(true);
        using var assetRecord = input.GetVar(true);
        using var nodes = nodeRecord.AsGodotDictionary();
        using var assets = assetRecord.AsGodotDictionary();
        using var nodeValue = nodes["saved"];
        using var assetValue = assets["saved"];
        var node = nodeValue.AsGodotObject() as Node;
        using var asset = assetValue.AsGodotObject() as Resource;
        if (node == null || asset == null)
        {
            node?.Free();
            return "objects_failed";
        }

        nodeId = node.GetInstanceId();
        assetId = asset.GetInstanceId();
        var nodeAlias = GodotObject.InstanceFromId(nodeId);
        var assetAlias = GodotObject.InstanceFromId(assetId);
        using var nodeAliasValue = Variant.From(nodeAlias);
        using var assetAliasValue = Variant.From(assetAlias);
        using var unrelatedValue = Variant.From(unrelated);
        using var otherAsset = new Resource();
        using var otherAssetValue = Variant.From(otherAsset);
        using var nodeValues = (Array)nodes.Values;
        using var assetValues = (Array)assets.Values;
        var borrowed = nodeValues.Contains(nodeAliasValue);
        var retained = assetValues.Contains(assetAliasValue);
        var distinct = !nodeValues.Contains(unrelatedValue) && !assetValues.Contains(otherAssetValue);
        var nil = nodeValues.Contains(default) && !assetValues.Contains(default);
        var owned = GodotObject.IsInstanceValid(assetAlias);
        node.Free();
        return $"borrowed={Flag(borrowed)} retained={Flag(retained)} distinct={Flag(distinct)} nil={Flag(nil)} owned={Flag(owned)}";
    }

    public string verify_numeric_values(string path)
    {
        using var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null)
            return "open_failed";
        using var scalarRecord = input.GetVar();
        using var mathRecord = input.GetVar();
        using var packedRecord = input.GetVar();
        using var packed = packedRecord.AsGodotDictionary();
        using var packedValues = (Array)packed.Values;
        using var scalar = scalarRecord.AsGodotDictionary();
        using var math = mathRecord.AsGodotDictionary();
        using var scalarValues = (Array)scalar.Values;
        using var mathValues = (Array)math.Values;
        var zeros = Contains(scalarValues, Variant.From(-0.0));
        var nan = Contains(scalarValues, Variant.From(System.BitConverter.Int64BitsToDouble(0x7ff8000000000001L))) &&
            Contains(mathValues, Variant.From(new Vector2(float.NaN, -0.0f)));
        var width = Contains(scalarValues, Variant.From(0.1)) &&
            !Contains(scalarValues, Variant.From((double)0.1f));
        // The engine's typed Array accepts numeric coercion; an untyped copy preserves each Variant tag.
        using var untyped = new Array { scalar["zero"], scalar["nan"], scalar["decimal"] };
        width = width && !Contains(untyped, Variant.From(0L));
        var matches = Contains(mathValues, Variant.From(new Vector2(0.1f, 0.0f))) &&
            Contains(mathValues, Variant.From(new Color(0.1f, 0.2f, 0.3f, 1.0f)));
        using var list = new Array { 0.1, 0.0 };
        var distinct = !Contains(mathValues, Variant.From(new Vector2(0.1001f, 0.0f))) &&
            !Contains(mathValues, Variant.From(new Color(0.1f, 0.2f, 0.31f, 1.0f))) &&
            !Contains(mathValues, Variant.From(list)) && !mathValues.Contains(default);
        var packedWidth = Contains(packedValues, Variant.From(new float[] { -0.0f, float.NaN, 0.1f })) &&
            Contains(packedValues, Variant.From(new double[] { -0.0, double.NaN, 0.1 })) &&
            !Contains(packedValues, Variant.From(new double[] { 0.0, double.NaN, (double)0.1f }));
        using var intList = new Array { 10L };
        var packedTypes = Contains(packedValues, Variant.From(new int[] { 10 })) &&
            !Contains(packedValues, Variant.From(new long[] { 10 })) &&
            !Contains(packedValues, Variant.From(intList)) &&
            !Contains(packedValues, Variant.From(new int[] { 11 }));
        var packedVectors = Contains(packedValues, Variant.From(new Vector2[] { new Vector2(0.1f, 0.0f) })) &&
            !Contains(packedValues, Variant.From(new Vector2[] { new Vector2(0.1001f, 0.0f) }));
        using var wideName = new StringName("石🧪");
        using var emptyName = new StringName("");
        using var absentName = new StringName("missing");
        using var wrongVariant = new NodePath("wire");
        using var nameKey = new StringName("name");
        using var nameKeyVariant = Variant.From(nameKey);
        var stringLike = Contains(packedValues, Variant.From(wideName)) &&
            Contains(packedValues, Variant.From("wire")) && Contains(packedValues, Variant.From(emptyName)) &&
            !Contains(packedValues, Variant.From(absentName)) && !Contains(packedValues, Variant.From(wrongVariant));
        // Key lookup has an independent rule; verify strict tags on the decoded key itself.
        using var nameKeyOnDisk = Variant.From("name");
        stringLike = stringLike && nameKeyVariant.VariantType != nameKeyOnDisk.VariantType;
        using var nestedExact = new Array { -0.0, new Vector2(0.1f, 0.0f), Variant.From(new int[] { 11 }) };
        using var nestedWrongPacked = new Array { -0.0, new Vector2(0.1f, 0.0f), Variant.From(new long[] { 11 }) };
        using var nestedOrdinaryInner = new Array { 11L };
        using var nestedOrdinary = new Array { -0.0, new Vector2(0.1f, 0.0f), Variant.From(nestedOrdinaryInner) };
        using var exactGroup = new Array { Variant.From(nestedExact) };
        using var wrongPackedGroup = new Array { Variant.From(nestedWrongPacked) };
        using var ordinaryGroup = new Array { Variant.From(nestedOrdinary) };
        using var strictName = new StringName("strict");
        using var strictNames = new Array { Variant.From(strictName) };
        using var looseText = new Array { "strict" };
        using var scalarNan = new Array { double.NaN };
        var nestedArray = Contains(packedValues, Variant.From(exactGroup)) &&
            !Contains(packedValues, Variant.From(wrongPackedGroup)) && !Contains(packedValues, Variant.From(ordinaryGroup)) &&
            Contains(packedValues, Variant.From(strictNames)) && !Contains(packedValues, Variant.From(looseText)) &&
            !Contains(packedValues, Variant.From(scalarNan));
        return $"nested_array={Flag(nestedArray)} string_like={Flag(stringLike)} packed_width={Flag(packedWidth)} packed_types={Flag(packedTypes)} packed_vectors={Flag(packedVectors)} zeros={Flag(zeros)} nan={Flag(nan)} width={Flag(width)} math={Flag(matches)} distinct={Flag(distinct)}";
    }

    public string verify_mixed_values(string path)
    {
        using var input = FileAccess.Open(path, FileAccess.ModeFlags.Read);
        if (input == null)
            return "open_failed";
        using var record = input.GetVar();
        using var snapshot = record.AsGodotDictionary();
        using var values = (Array)snapshot.Values;
        using var namedKey = new StringName("named");
        using var tag = new StringName("tag");
        using var parts = new Array { new Vector2(0.1f, 0.0f), Variant.From(new int[] { 11 }) };
        using var wrongParts = new Array { new Vector2(0.1f, 0.0f), Variant.From(new long[] { 11 }) };
        using var exact = new Dictionary { {"number", 0.0}, {"named", tag}, {"parts", parts} };
        using var reversed = new Dictionary { {"parts", parts}, {namedKey, tag}, {"number", 0.0} };
        using var wrappedArray = new Array { exact };
        using var wrappedDictionary = new Dictionary { {"child", exact} };
        using var wrongName = new Dictionary { {"number", 0.0}, {"named", "tag"}, {"parts", parts} };
        using var wrongNumber = new Dictionary { {"number", 0L}, {"named", tag}, {"parts", parts} };
        using var wrongPacked = new Dictionary { {"number", 0.0}, {"named", tag}, {"parts", wrongParts} };
        using var nanDictionary = new Dictionary { {"float", double.NaN} };
        using var missingKey = new Dictionary { {"number", 0.0}, {"parts", parts} };
        using var wrongKey = new Dictionary { {"other", exact} };
        var direct = Contains(values, Variant.From(exact));
        var order = Contains(values, Variant.From(reversed));
        var array = Contains(values, Variant.From(wrappedArray));
        var nested = Contains(values, Variant.From(wrappedDictionary));
        var strict = !Contains(values, Variant.From(wrongName)) && !Contains(values, Variant.From(wrongNumber)) &&
            !Contains(values, Variant.From(wrongPacked));
        var nan = !Contains(values, Variant.From(nanDictionary));
        var missing = !Contains(values, Variant.From(missingKey)) && !Contains(values, Variant.From(wrongKey));
        return $"direct={Flag(direct)} order={Flag(order)} array={Flag(array)} nested={Flag(nested)} strict={Flag(strict)} nan={Flag(nan)} missing={Flag(missing)}";
    }

    private static bool Contains(Array values, Variant candidate)
    {
        using var owned = candidate;
        return values.Contains(owned);
    }

    private static string Flag(bool value) => value ? "true" : "false";
}
