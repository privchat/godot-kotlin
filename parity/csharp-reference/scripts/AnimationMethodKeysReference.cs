using Godot;
using Godot.Collections;

public partial class AnimationMethodKeysReference : Node
{
    public bool insert_key(Animation animation, long track, Gradient gradient)
    {
        using var key = MakeKey("initial_key", gradient, 9007199254740993L, "first");
        return animation.TrackInsertKey((int)track, 0.25, key, 0.75f) == 0;
    }

    public bool replace_key(Animation animation, long track, Gradient gradient)
    {
        using var key = MakeKey("replacement_key", gradient, 9007199254740995L, "second");
        animation.TrackSetKeyValue((int)track, 0, key);
        return true;
    }

    private static Variant MakeKey(string method, Gradient gradient, long exact, string labelText)
    {
        using var methodName = new StringName(method);
        using var labelName = new StringName(labelText);
        using var payloadName = new StringName("payload");
        using var resource = Variant.From(gradient);
        using var label = Variant.From(labelName);
        using var payload = Variant.From(payloadName);
        using var metadata = new Dictionary { { "offset", new Vector2(3, 4) }, { "name", payload } };
        using var metadataValue = Variant.From(metadata);
        using var nested = new Array { default(Variant), metadataValue };
        using var nestedValue = Variant.From(nested);
        using var args = new Array { resource, exact, label, nestedValue };
        using var name = Variant.From(methodName);
        using var arguments = Variant.From(args);
        using var dictionary = new Dictionary { { "method", name }, { "args", arguments } };
        return Variant.From(dictionary);
    }

    public void clear_key(Animation animation, long track) => animation.TrackRemoveKey((int)track, 0);

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
