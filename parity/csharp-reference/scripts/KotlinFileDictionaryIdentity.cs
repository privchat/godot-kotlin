using Godot;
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

    private static string Flag(bool value) => value ? "true" : "false";
}
