using Godot;

public partial class LocaleTextServerReference : TextServerExtension
{
    private Rid _offered;

    public void kotlin_offer_shaped(Rid shaped) => _offered = shaped;

    private static readonly StringName InlineName = new("雪-icon");
    private static readonly NodePath InlinePath = new("HUD/Inline");
    private const long InlineNumber = 9007199254740993L;

    public override Godot.Collections.Array _ShapedTextGetObjects(Rid shaped) =>
        _offered.IsValid && shaped == _offered ? new() { "badge", InlineName, InlinePath, InlineNumber } : new();

    public override bool _ShapedTextHasObject(Rid shaped, Variant key) =>
        _offered.IsValid && shaped == _offered && key.VariantType switch
        {
            Variant.Type.String => key.AsString() == "badge",
            Variant.Type.StringName => key.AsStringName() == InlineName,
            Variant.Type.NodePath => key.AsNodePath() == InlinePath,
            Variant.Type.Int => key.AsInt64() == InlineNumber,
            _ => false,
        };

    public bool kotlin_shaped_objects_match(TextServer primary, Rid builtIn, Rid custom)
    {
        using var listed = ShapedTextGetObjects(custom);
        using var stock = primary.ShapedTextGetObjects(builtIn);
        if (listed.Count != 4 || stock.Count != 2)
            return false;
        foreach (var key in listed)
            if (!ShapedTextHasObject(custom, key))
                return false;
        foreach (var key in stock)
            if (!primary.ShapedTextHasObject(builtIn, key))
                return false;
        return true;
    }

    public override Vector2[] _ShapedTextGetSelection(Rid shaped, long start, long end) =>
        _offered.IsValid && shaped == _offered && start == 1 && end == 4
            ? new[] { new Vector2(-2, 1.25f), new Vector2(4, 9.5f) } : System.Array.Empty<Vector2>();

    public override int[] _ShapedTextGetLineBreaksAdv(Rid shaped, float[] widths, long start, bool once, TextServer.LineBreakFlag flags) =>
        _offered.IsValid && shaped == _offered && widths.Length == 2 && widths[0] == 8.5f && widths[1] == 16.25f &&
        start == 1 && once && (long)flags == 3 ? new[] { 1, 3, 3, 6 } : System.Array.Empty<int>();

    public override int[] _ShapedTextGetCharacterBreaks(Rid shaped) =>
        _offered.IsValid && shaped == _offered ? new[] { 1, 2, 4, 5, 6 } : System.Array.Empty<int>();

    public string kotlin_state() => "script=KotlinLocaleTextServer";

    public override string _GetName() => "Kotlin locale provider probe";
    public override string _GetShortName() => "kotlin-locale-probe";

    public override bool _IsLocaleRightToLeft(string locale) => locale == "ar";

    public override string _FormatNumber(string number, string language) =>
        language == "ar" && number == "12.5" ? "١٢٫٥" : number;

    public override string _ParseNumber(string number, string language) =>
        language == "ar" && number == "١٢٫٥" ? "12.5" : number;

    public override string _PercentSign(string language) => language == "ar" ? "٪" : "%";

    public override string _StringToUpper(string value, string language) =>
        language == "tr" && value == "istanbul" ? "İSTANBUL" : value;

    public override string _StringToLower(string value, string language) =>
        language == "tr" && value == "İSTANBUL" ? "istanbul" : value;

    public override int[] _StringGetWordBreaks(string value, string language, long charsPerLine) =>
        value == "雪a b雪" && language == "ja" && charsPerLine == 2 ? new[] { 0, 2, 3, 5 } : System.Array.Empty<int>();
}
