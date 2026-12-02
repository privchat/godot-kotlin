using Godot;
using Godot.Collections;

[Tool]
public partial class ScriptCodeMenuReference : EditorContextMenuPlugin
{
    private sealed record Selection(ulong Editor, long Version, int FromLine, int FromColumn, int ToLine, int ToColumn, string Text);

    private Selection _listedSelection;
    private string _label = "";
    private long _activations;
    private long _replacements;

    public override void _GetMenuOptions(Dictionary<StringName, Variant> data)
    {
        var edit = Active(data, out string path);
        var selection = Snapshot(edit);
        if (selection == null) return;
        _listedSelection = selection;
        _label = $"{path}:{selection.FromLine}:{selection.FromColumn}:{selection.ToColumn}:{selection.Text}";
        ulong ownerId = GetInstanceId();
        AddContextMenuItem("Transform selected token", Callable.From<Dictionary<StringName, Variant>>(context =>
        {
            if (IsInstanceIdValid(ownerId) && InstanceFromId(ownerId) is ScriptCodeMenuReference owner)
                owner.Activate(context);
        }));
    }

    private void Activate(Dictionary<StringName, Variant> data)
    {
        var edit = Active(data, out _);
        if (edit == null) return;
        _activations++;
        if (!edit.Editable || _listedSelection == null || Snapshot(edit) != _listedSelection) return;
        var replacement = _listedSelection.Text.ToUpperInvariant();
        if (replacement != _listedSelection.Text) edit.InsertTextAtCaret(replacement, 0);
        _replacements++;
    }

    private static CodeEdit Active(Dictionary<StringName, Variant> data, out string path)
    {
        path = "";
        if (data.Count != 2 || !data.TryGetValue(new StringName("code_edit"), out var code) ||
            !data.TryGetValue(new StringName("file_path"), out var file) || file.VariantType != Variant.Type.String ||
            code.AsGodotObject() is not CodeEdit edit || !IsInstanceValid(edit)) return null;
        path = file.AsString();
        var scripts = EditorInterface.Singleton.GetScriptEditor();
        return scripts.GetCurrentEditor()?.GetBaseEditor() == edit && scripts.GetCurrentScript()?.ResourcePath == path ? edit : null;
    }

    private static Selection Snapshot(CodeEdit edit) => edit != null && edit.GetCaretCount() == 1 && edit.HasSelection(0)
        ? new Selection(edit.GetInstanceId(), edit.GetVersion(), edit.GetSelectionFromLine(0), edit.GetSelectionFromColumn(0),
            edit.GetSelectionToLine(0), edit.GetSelectionToColumn(0), edit.GetSelectedText(0)) : null;

    public string listed_selection() => _label;
    public long activation_count() => _activations;
    public long replacement_count() => _replacements;
}
