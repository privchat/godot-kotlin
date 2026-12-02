using Godot;

[Tool]
public partial class ConverterOwnershipReference : EditorResourceConversionPlugin
{
    public override string _ConvertsTo() => "SphereShape3D";

    public override bool _Handles(Resource resource)
    {
        Note("outside_refused", true);
        return resource is BoxShape3D;
    }

    public override Resource _Convert(Resource resource)
    {
        if (resource is not BoxShape3D box)
            return null;

        using var discard = new SphereShape3D();
        Note("discard_id", discard.GetInstanceId());
        using var spare = new SphereShape3D();
        Note("spare_id", spare.GetInstanceId());

        if ((bool)Engine.Singleton.GetMeta("converter_ownership_decline"))
        {
            Note("selected_id", 0L);
            return null;
        }

        var selected = new SphereShape3D { Radius = box.Size.X / 2 };
        Note("selected_id", selected.GetInstanceId());
        Callable.From(selected.Dispose).CallDeferred();
        return selected;
    }

    private static void Note(string name, Variant value) => Engine.Singleton.SetMeta("converter_ownership_" + name, value);
}
