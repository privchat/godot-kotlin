using Godot;
using Godot.Collections;

[Tool]
public partial class EditorWorkspaceStateReference : EditorPlugin
{
    private readonly System.Collections.Generic.Dictionary<string, Dictionary> _states = new();
    private long _arrived;
    private long _accepted;
    private string _last = "";

    public override string _GetPluginName() => "TypedWorkspace145";

    public override void _EnterTree() => Engine.Singleton.SetMeta("typed_workspace_145_plugin", GetInstanceId());

    private static Dictionary Table(params (string Key, Variant Value)[] entries)
    {
        var table = new Dictionary<StringName, Variant>();
        foreach (var (key, value) in entries)
            table.Add(new StringName(key), value);
        return (Dictionary)table;
    }

    private static bool Valid(Variant value, int depth, ref int remaining)
    {
        if (depth > 6 || remaining-- <= 0)
            return false;
        switch (value.VariantType)
        {
            case Variant.Type.Nil:
            case Variant.Type.Int:
            case Variant.Type.Bool:
                return true;
            case Variant.Type.Float:
                return double.IsFinite(value.AsDouble());
            case Variant.Type.String:
            case Variant.Type.StringName:
            case Variant.Type.NodePath:
                return value.ToString().Length <= 4096 && !value.ToString().Contains('\0');
            case Variant.Type.Vector2I:
            case Variant.Type.Vector3I:
            case Variant.Type.Vector4I:
            case Variant.Type.Rect2I:
                return true;
            case Variant.Type.Vector2:
                return value.AsVector2().IsFinite();
            case Variant.Type.Vector3:
                return value.AsVector3().IsFinite();
            case Variant.Type.Vector4:
                return value.AsVector4().IsFinite();
            case Variant.Type.Rect2:
                return value.AsRect2().IsFinite();
            case Variant.Type.Quaternion:
                return value.AsQuaternion().IsFinite();
            case Variant.Type.Plane:
                return value.AsPlane().IsFinite();
            case Variant.Type.Aabb:
                return value.AsAabb().IsFinite();
            case Variant.Type.Basis:
                return value.AsBasis().IsFinite();
            case Variant.Type.Transform2D:
                return value.AsTransform2D().IsFinite();
            case Variant.Type.Transform3D:
                return value.AsTransform3D().IsFinite();
            case Variant.Type.Color:
                var color = value.AsColor();
                return float.IsFinite(color.R) && float.IsFinite(color.G) &&
                    float.IsFinite(color.B) && float.IsFinite(color.A);
            case Variant.Type.Projection:
                var projection = value.AsProjection();
                return projection.X.IsFinite() && projection.Y.IsFinite() &&
                    projection.Z.IsFinite() && projection.W.IsFinite();
            case Variant.Type.Array:
                var seq = value.AsGodotArray();
                if (seq.Count > 256)
                    return false;
                foreach (var item in seq)
                    if (!Valid(item, depth + 1, ref remaining))
                        return false;
                return true;
            case Variant.Type.Dictionary:
                var table = value.AsGodotDictionary();
                if (table.Count > 256)
                    return false;
                foreach (var (key, item) in table)
                    if (key.VariantType != Variant.Type.StringName || key.ToString().Length is < 1 or > 256 ||
                        key.ToString().Contains('\0') || !Valid(item, depth + 1, ref remaining))
                        return false;
                return true;
            default:
                return false;
        }
    }

    private static bool Checked(Variant value)
    {
        var remaining = 1024;
        return Valid(value, 0, ref remaining);
    }

    private static string ScenePath() => EditorInterface.Singleton.GetEditedSceneRoot()?.SceneFilePath;

    public override Dictionary _GetState() =>
        ScenePath() is string path && _states.TryGetValue(path, out var state) ? state : Table();

    public override void _SetState(Dictionary state)
    {
        if (!Checked(state))
            return;
        _arrived++;
        var path = ScenePath();
        var value = Marker(state);
        if (path == null || value.Length == 0)
            return;
        _states[path] = state.Duplicate(true);
        _accepted++;
        _last = value;
    }

    public bool stage(string value)
    {
        var path = ScenePath();
        if (path == null)
            return false;
        var items = new Array { default(Variant), true, 9007199254740993L, 2.25, "备注🧭" };
        var nested = Table(("selected", new NodePath("Anchor")), ("scroll", new Vector2(1.25f, -2.5f)), ("fields", items),
            ("math", MathState()));
        var draft = Table(("revision", new StringName(value)), ("layout", nested));
        if (!Checked(draft))
            return false;
        _states[path] = draft.Duplicate(true);
        items.Clear();
        nested.Clear();
        draft.Clear();
        return Marker(_states[path]) == value;
    }

    public bool reject_drafts()
    {
        var loop = new Array();
        loop.Add(loop);
        var cyclic = !Checked(Table(("layout", loop)));
        loop.Clear();
        var large = new Array();
        large.Resize(257);
        return cyclic && !Checked(Table(("layout", large))) && !Checked(Table(("layout", double.NaN))) &&
            !Checked(Table(("layout", new Array { new Plane(1, 0, 0, float.PositiveInfinity) })));
    }

    public long received_count() => _arrived;
    public long restored_count() => _accepted;
    public string last_restored() => _last;

    private static Dictionary MathState() => Table(
        ("bounds", new Rect2(0.25f, -0.5f, 4, 2)),
        ("weights", new Vector4(-0.5f, 0.25f, 1, -2)),
        ("grid", new Vector4I(int.MinValue, -3, 2, int.MaxValue)),
        ("rotation", new Quaternion(0, 0, 0, 1)),
        ("clip_plane", new Plane(1, 0, 0, -2.5f)),
        ("volume", new Aabb(new Vector3(1, 2, 3), new Vector3(4, 5, 6))),
        ("canvas", new Transform2D(new Vector2(1, 0), new Vector2(0, 2), new Vector2(3, -4))),
        ("axes", new Basis(new Vector3(1, 0.25f, 0), new Vector3(0, 2, 0.5f), new Vector3(0.5f, 0, 3))),
        ("pose", new Transform3D(new Vector3(1, 0.25f, 0), new Vector3(0, 2, 0.5f), new Vector3(0.5f, 0, 3), new Vector3(2, -4, 6.25f))),
        ("frustum", new Projection(new Vector4(1, 0, 0.25f, 0), new Vector4(0, 2, 0, 0), new Vector4(0, 0, 3, -1), new Vector4(0, 0, -2, 1))),
        ("offset", new Vector2(0.25f, -0.5f)),
        ("extent", new Vector2I(2, 3)),
        ("direction", new Vector3(-1, 0.5f, 0.25f)),
        ("anchor", new Vector3I(int.MinValue, 0, int.MaxValue)),
        ("region", new Rect2I(1, 2, 3, 4)),
        ("tint", new Color(1, 0, 0, 1))
    );

    private static string Marker(Dictionary state)
    {
        if (!state.TryGetValue(new StringName("revision"), out var name) || name.VariantType != Variant.Type.StringName ||
            !state.TryGetValue(new StringName("layout"), out var layout) || layout.VariantType != Variant.Type.Dictionary)
            return "";
        var record = layout.AsGodotDictionary();
        var selected = record[new StringName("selected")];
        var scroll = record[new StringName("scroll")];
        if (selected.VariantType != Variant.Type.NodePath || selected.AsNodePath().ToString() != "Anchor" ||
            scroll.VariantType != Variant.Type.Vector2 || scroll.AsVector2() != new Vector2(1.25f, -2.5f))
            return "";
        var mathValue = record[new StringName("math")];
        if (mathValue.VariantType != Variant.Type.Dictionary)
            return "";
        var math = mathValue.AsGodotDictionary();
        var expected = MathState();
        if (math.Count != expected.Count)
            return "";
        foreach (var (key, value) in expected)
            if (!math.TryGetValue(key, out var actual) || actual.VariantType != value.VariantType ||
                actual.AsString() != value.AsString())
                return "";
        var items = record[new StringName("fields")].AsGodotArray();
        return items.Count == 5 && items[0].VariantType == Variant.Type.Nil &&
            items[1].VariantType == Variant.Type.Bool && items[1].AsBool() &&
            items[2].VariantType == Variant.Type.Int && items[2].AsInt64() == 9007199254740993L &&
            items[3].VariantType == Variant.Type.Float && items[3].AsDouble() == 2.25 &&
            items[4].VariantType == Variant.Type.String && items[4].AsString() == "备注🧭"
            ? name.AsStringName().ToString() : "";
    }
}
