using Godot;
using Godot.Collections;

public partial class GltfIndexDictionariesReference : Node
{
    public bool remap(GltfSkeleton skeleton)
    {
        var original = skeleton.GetGodotBoneNode();
        if (original.Count != 2 || !original.TryGetValue(0, out var root) ||
            !original.TryGetValue(1, out var tip) || root.AsInt64() == tip.AsInt64())
            return false;
        var next = new Dictionary { [0] = tip, [1] = root };
        skeleton.SetGodotBoneNode(next);
        next.Clear();
        var updated = skeleton.GetGodotBoneNode();
        return updated.Count == 2 && updated[0].AsInt64() == tip.AsInt64() &&
            updated[1].AsInt64() == root.AsInt64() && original[0].AsInt64() == root.AsInt64();
    }

    public bool inspect_skin(GltfSkin skin)
    {
        var bones = skin.GetJointIToBoneI();
        var names = skin.GetJointIToName();
        return bones.Count == 2 && bones[0].AsInt64() == 0 && bones[1].AsInt64() == 1 &&
            names.Count == 2 && names[0].AsString() == "RootBone" && names[1].AsString() == "TipBone";
    }

    public bool replace(GltfSkeleton skeleton, GltfSkin skin)
    {
        var nodes = new Dictionary { [int.MinValue] = int.MinValue, [int.MaxValue] = int.MaxValue };
        var bones = new Dictionary { [int.MinValue] = int.MaxValue, [int.MaxValue] = int.MinValue };
        var names = new Dictionary { [int.MinValue] = "底部🎮", [int.MaxValue] = "" };
        skeleton.SetGodotBoneNode(nodes);
        skin.SetJointIToBoneI(bones);
        skin.SetJointIToName(names);
        nodes.Clear();
        bones.Clear();
        names.Clear();
        return saved(skeleton, skin);
    }

    public bool saved(GltfSkeleton skeleton, GltfSkin skin)
    {
        var nodes = skeleton.GetGodotBoneNode();
        var bones = skin.GetJointIToBoneI();
        var names = skin.GetJointIToName();
        return nodes.Count == 2 && nodes[int.MinValue].AsInt64() == int.MinValue &&
            nodes[int.MaxValue].AsInt64() == int.MaxValue &&
            bones.Count == 2 && bones[int.MinValue].AsInt64() == int.MaxValue &&
            bones[int.MaxValue].AsInt64() == int.MinValue &&
            names.Count == 2 && names[int.MinValue].AsString() == "底部🎮" && names[int.MaxValue].AsString() == "";
    }

    public bool clear(GltfSkeleton skeleton, GltfSkin skin)
    {
        skeleton.SetGodotBoneNode(new Dictionary());
        skin.SetJointIToBoneI(new Dictionary());
        skin.SetJointIToName(new Dictionary());
        return skeleton.GetGodotBoneNode().Count == 0 &&
            skin.GetJointIToBoneI().Count == 0 && skin.GetJointIToName().Count == 0;
    }
}
