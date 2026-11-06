// Formatting helpers so the C# reference scripts print the same state strings the shared GDScript drivers assert on.
// The drivers were written against Kotlin's `toString`: booleans are `true`/`false`, a Double always has a fraction
// (`30.0`), lists print as `[a, b]`. This file only spells values; it computes nothing.
using System.Collections.Generic;
using System.Globalization;
using Godot;

public static class KFormat
{
    public static string D(double value)
    {
        var text = value.ToString("R", CultureInfo.InvariantCulture);
        if (text.IndexOf('.') < 0 && text.IndexOf('E') < 0 && !double.IsNaN(value) && !double.IsInfinity(value)) text += ".0";
        return text;
    }

    public static string B(bool value) => value ? "true" : "false";

    public static string List(IEnumerable<string> items) => "[" + string.Join(", ", items) + "]";

    // Kotlin's data-class form of godot.scripting.Color, the form the game probe's form check spells.
    public static string Color(Color c) => $"Color(r={D(c.R)}, g={D(c.G)}, b={D(c.B)}, a={D(c.A)})";
}
