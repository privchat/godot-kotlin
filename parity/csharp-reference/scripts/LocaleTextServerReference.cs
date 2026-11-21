using Godot;

public partial class LocaleTextServerReference : TextServerExtension
{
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
