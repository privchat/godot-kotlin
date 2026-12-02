using Godot;
using System.Collections.Generic;

[Tool]
public partial class InspectorUndoRedoHookReference : EditorPlugin
{
    private static readonly StringName OffsetKey = new("offset");
    private static readonly StringName PositionKey = new("position");
    private static readonly StringName ColorKey = new("modulate");
    private Callable _hook;
    private bool _registered;
    private bool _dispatching;
    private bool _poison;
    private bool _refusedClose;
    private long _ready;
    private long _rejected;
    private Draft _last;

    public override void _EnterTree()
    {
        _hook = Callable.From<EditorUndoRedoManager, GodotObject, string, Variant>(OnEdit);
        AddUndoRedoInspectorHookCallback(_hook);
        _registered = true;
        Engine.Singleton.SetMeta("r151_hook_owner", (long)GetInstanceId());
    }

    public override void _ExitTree() => Engine.Singleton.SetMeta("r151_hook_closed", Close() && !Close());

    private bool Close()
    {
        if (_dispatching || !_registered)
            return false;
        RemoveUndoRedoInspectorHookCallback(_hook);
        _registered = false;
        _hook = default;
        return true;
    }

    private void OnEdit(EditorUndoRedoManager history, GodotObject target, string field, Variant next)
    {
        if (field != OffsetKey.ToString() || (long)target.GetInstanceId() != Engine.Singleton.GetMeta("r151_hook_target", 0L).AsInt64() ||
            history.GetObjectHistoryId(target) <= 0 || history.GetObjectHistoryId(history) != history.GetObjectHistoryId(target) ||
            history.IsCommittingAction() || next.VariantType != Variant.Type.Vector2)
            return;
        var value = next.AsVector2();
        _last = new Draft(target);
        _dispatching = true;
        List<(StringName Key, Variant Prior, Variant Next)> writes;
        try
        {
            _refusedClose = !Close();
            if (_last.Stage(PositionKey, 4 * value))
            {
                if (_poison)
                {
                    if (!_last.Stage(ColorKey, new StringName("wrong")))
                        _rejected++;
                }
                else if (_last.Stage(ColorKey, new Color(0.25f, 0.5f, 0.75f, 1)))
                {
                    _ready++;
                }
            }
        }
        finally
        {
            _dispatching = false;
            writes = _last.Finish();
        }
        foreach (var entry in writes)
        {
            history.AddDoProperty(target, entry.Key, entry.Next);
            history.AddUndoProperty(target, entry.Key, entry.Prior);
        }
    }

    public void allow_poison(bool value) => _poison = value;
    public long staged_count() => _ready;
    public long rejected_count() => _rejected;
    public bool guarded_close() => _refusedClose;
    public bool expired_draft() => _last?.Stage(PositionKey, new Vector2(99, 99)) == false;

    private sealed class Draft(GodotObject target)
    {
        private bool _closed;
        private bool _refused;
        private readonly Dictionary<StringName, (Variant Prior, Variant Next)> _values = new();

        public bool Stage(StringName key, Variant value)
        {
            if (_closed || _refused)
                return false;
            var old = target.Get(key);
            if (key == OffsetKey || _values.ContainsKey(key) || value.VariantType != old.VariantType)
            {
                _refused = true;
                _values.Clear();
                return false;
            }
            _values.Add(key, (old, value));
            return true;
        }

        public List<(StringName Key, Variant Prior, Variant Next)> Finish()
        {
            _closed = true;
            List<(StringName, Variant, Variant)> result = new();
            foreach (var (key, pair) in _values)
                result.Add((key, pair.Prior, pair.Next));
            _values.Clear();
            return result;
        }
    }
}
