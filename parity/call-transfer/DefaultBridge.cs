using Godot;
using KotlinMigration;
using Args = Godot.Collections.Array;

public partial class DefaultBridge : RefCounted
{
    public Variant expand(string method, Args args)
    {
        if (ExplicitArguments.TryExpand(typeof(ArityStore), method, args, out var result))
            return Variant.From(result);
        return default;
    }

    public bool ambiguous(Args args) =>
        !ExplicitArguments.TryExpand(typeof(OrderProbe), "integer_first", args, out _) &&
        !ExplicitArguments.TryExpand(typeof(OrderProbe), "text_first", args, out _);
}
