#nullable enable
using System;
using System.Linq;
using System.Reflection;
using Godot;
using Args = Godot.Collections.Array;

namespace KotlinMigration;

// Source-side migration only. Never invoke the method or infer defaults from Variant zero values.
public static class ExplicitArguments
{
    private static Variant.Type Kind(Type t) =>
        t == typeof(long) ? Variant.Type.Int :
        t == typeof(double) ? Variant.Type.Float :
        t == typeof(bool) ? Variant.Type.Bool :
        t == typeof(string) ? Variant.Type.String : Variant.Type.Nil;

    public static bool TryExpand(Type script, string name, Args supplied, out Args? expanded)
    {
        expanded = null;
        var methods = script.GetMethods(BindingFlags.Public | BindingFlags.Instance)
            .Where(m => m.Name == name).ToArray();
        ParameterInfo[]? selected = null;
        foreach (var method in methods)
        {
            var parameters = method.GetParameters();
            if (method.DeclaringType != script || method.IsSpecialName || method.IsGenericMethod ||
                parameters.Any(p => p.IsDefined(typeof(ParamArrayAttribute), false)))
                return false;
            if (parameters.Length < supplied.Count ||
                parameters.Skip(supplied.Count).Any(p => !p.IsOptional || !p.HasDefaultValue))
                continue;
            // Godot dispatches by name and count. A hidden overload cannot be selected by type.
            if (selected != null || methods.Count(m => m.GetParameters().Length == parameters.Length) != 1)
                return false;
            selected = parameters;
        }
        if (selected == null)
            return false;

        var values = new Variant[selected.Length];
        for (int i = 0; i < selected.Length; ++i)
        {
            var kind = Kind(selected[i].ParameterType);
            if (kind == Variant.Type.Nil)
                return false;
            values[i] = i < supplied.Count ? supplied[i] : selected[i].RawDefaultValue switch
            {
                long n => Variant.From(n),
                double d => Variant.From(d),
                string text => Variant.From(text),
                bool b => Variant.From(b),
                _ => default
            };
            if (values[i].VariantType != kind)
                return false;
        }
        expanded = new Args(values);
        return true;
    }
}
