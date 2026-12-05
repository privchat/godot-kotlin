using Godot;

[Tool]
public partial class EditorDockLayoutReference : EditorDock
{
    private const string StateKey = "workspace_state";
    private static readonly StringName Revision = new("revision");
    private static readonly StringName PositionKey = new("position");
    private static readonly Vector2 ExpectedPosition = new(1.25f, -2.5f);
    private static readonly StringName Accent = new("accent");
    private static readonly StringName Transform = new("transform");
    private static readonly Color ExpectedAccent = new(1.5f, 0.25f, 0.5f);
    private static readonly Transform2D ExpectedTransform = new(new Vector2(0, 1), new Vector2(-1, 0), new Vector2(2.5f, -4));
    private string _marker = "";
    private bool _bad;
    private long _saves;
    private long _loads;
    private Draft _lastDraft;
    private string _lastRestored = "";
    private string _lastSection = "";

    public void stage(string value, bool malformed) => (_marker, _bad) = (value, malformed);
    public long saved_count() => _saves;
    public long loaded_count() => _loads;
    public string restored() => _lastRestored;
    public string observed_section() => _lastSection;
    public bool closed_draft() => _lastDraft?.Stage("late") == false;

    public override void _SaveLayoutToConfig(ConfigFile config, string section)
    {
        if (_marker.Length == 0)
            return;
        _lastSection = section;
        _lastDraft = new Draft();
        _lastDraft.Stage(_marker);
        if (_bad)
            _lastDraft.Stage(_marker, double.NaN);
        var values = _lastDraft.Finish();
        if (values != null)
            config.SetValue(section, StateKey, values);
        _saves++;
    }

    public override void _LoadLayoutFromConfig(ConfigFile config, string section)
    {
        if (!config.HasSectionKey(section, StateKey))
        {
            _loads++;
            _lastSection = section;
            return;
        }
        var value = config.GetValue(section, StateKey);
        if (value.VariantType != Variant.Type.Dictionary)
            return;
        var values = value.AsGodotDictionary();
        if (!values.TryGetValue(Revision, out var name) || name.VariantType != Variant.Type.StringName ||
            !values.TryGetValue(PositionKey, out var point) || point.VariantType != Variant.Type.Vector2 ||
            point.AsVector2() != ExpectedPosition ||
            !values.TryGetValue(Accent, out var accent) || accent.VariantType != Variant.Type.Color || accent.AsColor() != ExpectedAccent ||
            !values.TryGetValue(Transform, out var transform) || transform.VariantType != Variant.Type.Transform2D ||
            transform.AsTransform2D() != ExpectedTransform)
            return;
        _loads++;
        _lastSection = section;
        _lastRestored = name.AsStringName().ToString();
    }

    private sealed class Draft
    {
        private bool _closed;
        private bool _refused;
        private Godot.Collections.Dictionary _pending;

        public bool Stage(string marker, double finite = 0)
        {
            if (_closed || _refused)
                return false;
            _refused = !double.IsFinite(finite);
            _pending = _refused ? null : (Godot.Collections.Dictionary)new Godot.Collections.Dictionary<StringName, Variant>
            {
                [Revision] = new StringName(marker),
                [PositionKey] = ExpectedPosition,
                [Accent] = ExpectedAccent,
                [Transform] = ExpectedTransform,
            };
            return !_refused;
        }

        public Godot.Collections.Dictionary Finish()
        {
            _closed = true;
            var values = _pending;
            _pending = null;
            return values;
        }
    }
}
