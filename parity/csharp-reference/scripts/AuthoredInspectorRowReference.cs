using Godot;

[Tool]
public partial class AuthoredInspectorRowReference : EditorProperty
{
    private SpinBox spin;

    public override void _Ready()
    {
        spin = new SpinBox { Name = "AuthoredValue", MinValue = 0, MaxValue = 100, Step = 1, Editable = !IsReadOnly() };
        AddChild(spin);
        AddFocusable(spin);
        spin.ValueChanged += HandleValue;
        _UpdateProperty();
    }

    public override void _UpdateProperty()
    {
        if (spin != null && GetEditedObject() is { } target)
            spin.SetValueNoSignal(target.Get(GetEditedProperty()).AsInt64());
    }

    public override void _SetReadOnly(bool readOnly)
    {
        if (spin != null)
            spin.Editable = !readOnly;
    }

    private void HandleValue(double value)
    {
        if (IsReadOnly())
            _UpdateProperty();
        else
            EmitChanged(GetEditedProperty(), (long)value);
    }
}
