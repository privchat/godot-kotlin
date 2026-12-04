using System.Collections.Generic;
using Godot;

public partial class FontMetricsTextServerReference : TextServerExtension
{
    private Rid _offered;
    private bool _active;
    private string _fontName = "";
    private double _ascent;
    private readonly Dictionary<long, Vector2> _advances = new();
    private readonly Dictionary<Vector2I, Vector2> _kerning = new();

    private readonly Dictionary<string, bool> _languageOverrides = new();
    private readonly Dictionary<string, bool> _scriptOverrides = new();
    private Godot.Collections.Dictionary _featureOverrides = new();
    private Godot.Collections.Dictionary _variationCoordinates = new();

    public string kotlin_state() => "script=KotlinFontMetricsTextServer";

    public void kotlin_offer_font(Rid font)
    {
        if (!_active)
            _offered = font;
    }

    public Godot.Collections.Array kotlin_plain_pairs() => new() { new Vector2I(65, 86) };

    public override string _GetName() => "Kotlin font metrics provider probe";
    public override string _GetShortName() => "kotlin-font-metrics-probe";

    public override Rid _CreateFont()
    {
        if (_active || !_offered.IsValid)
            return default;
        _active = true;
        return _offered;
    }

    public override bool _Has(Rid font) => _active && font == _offered;

    public override void _FreeRid(Rid font)
    {
        if (!_Has(font))
            return;
        _active = false;
        _offered = default;
        _fontName = "";
        _ascent = 0;
        _advances.Clear();
        _kerning.Clear();
        _languageOverrides.Clear();
        _scriptOverrides.Clear();
        _featureOverrides.Clear();
        _variationCoordinates.Clear();
    }

    public override void _FontSetName(Rid font, string name)
    {
        if (_Has(font))
            _fontName = name;
    }

    public override string _FontGetName(Rid font) => _Has(font) ? _fontName : "";

    public override void _FontSetLanguageSupportOverride(Rid font, string language, bool supported)
    {
        if (_Has(font) && language.Length > 0)
            _languageOverrides[language] = supported;
    }

    public override bool _FontGetLanguageSupportOverride(Rid font, string language) =>
        _Has(font) && _languageOverrides.TryGetValue(language, out var supported) && supported;

    public override void _FontRemoveLanguageSupportOverride(Rid font, string language)
    {
        if (_Has(font))
            _languageOverrides.Remove(language);
    }

    public override string[] _FontGetLanguageSupportOverrides(Rid font) =>
        _Has(font) ? new List<string>(_languageOverrides.Keys).ToArray() : System.Array.Empty<string>();

    public override void _FontSetScriptSupportOverride(Rid font, string script, bool supported)
    {
        if (_Has(font) && script.Length > 0)
            _scriptOverrides[script] = supported;
    }

    public override bool _FontGetScriptSupportOverride(Rid font, string script) =>
        _Has(font) && _scriptOverrides.TryGetValue(script, out var supported) && supported;

    public override void _FontRemoveScriptSupportOverride(Rid font, string script)
    {
        if (_Has(font))
            _scriptOverrides.Remove(script);
    }

    public override string[] _FontGetScriptSupportOverrides(Rid font) =>
        _Has(font) ? new List<string>(_scriptOverrides.Keys).ToArray() : System.Array.Empty<string>();

    public bool kotlin_font_coordinate_calls(TextServer primary, Rid font)
    {
        const int weight = 0x77676874;
        primary.FontSetVariationCoordinates(font, new Godot.Collections.Dictionary { { "slant", -8 } });
        using var named = primary.FontGetVariationCoordinates(font);
        primary.FontSetVariationCoordinates(font, new Godot.Collections.Dictionary { { weight, 615.5 }, { "slant", -8 } });
        using var mixed = primary.FontGetVariationCoordinates(font);
        using var axes = FontSupportedVariationList(font);
        return named.Count == 1 && named["slant"].VariantType == Variant.Type.Int && named["slant"].AsInt64() == -8
            && mixed.Count == 2 && mixed[weight].VariantType == Variant.Type.Float && mixed[weight].AsDouble() == 615.5
            && mixed["slant"].VariantType == Variant.Type.Int && mixed["slant"].AsInt64() == -8
            && axes[weight].AsVector3I() == new Vector3I(100, 900, 400)
            && axes[0x736c6e74].AsVector3I() == new Vector3I(-12, 0, 0);
    }

    public bool kotlin_font_resource_calls(FontVariation variation, FontFile file, TextServer primary, Rid font)
    {
        using var coordinates = new Godot.Collections.Dictionary { { 0x77676874, 625.5 }, { "slant", -6 } };
        using var features = new Godot.Collections.Dictionary { { 0x6c696761, 0 }, { "kerning", 1 } };
        variation.SetVariationOpentype(coordinates);
        variation.SetOpentypeFeatures(features);
        if (!kotlin_font_resource_matches(variation))
            return false;
        using var empty = new Godot.Collections.Dictionary();
        variation.VariationOpentype = empty;
        variation.OpentypeFeatures = empty;
        using var emptyCoordinates = variation.GetVariationOpentype();
        using var emptyFeatures = variation.GetOpentypeFeatures();
        if (emptyCoordinates.Count != 0 || emptyFeatures.Count != 0)
            return false;
        variation.VariationOpentype = coordinates;
        variation.OpentypeFeatures = features;
        file.SetVariationCoordinates(0, coordinates);
        primary.FontSetOpentypeFeatureOverrides(font, features);
        using var cached = file.GetVariationCoordinates(0);
        using var overrides = primary.FontGetOpentypeFeatureOverrides(font);
        return kotlin_font_resource_matches(variation) && MatchesCoordinates(cached) && MatchesFeatures(overrides);
    }

    public bool kotlin_variable_font_axes(TextServer primary, Font file, Font variation, Rid fontRid)
    {
        using var baseAxes = file.GetSupportedVariationList();
        using var variedAxes = variation.GetSupportedVariationList();
        using var serverAxes = primary.FontSupportedVariationList(fontRid);
        return IsExpectedWeightAxis(baseAxes) && IsExpectedWeightAxis(variedAxes) && IsExpectedWeightAxis(serverAxes);
    }

    public Rid kotlin_find_font_variation(Font font, double weight, long spacing)
    {
        using var values = new Godot.Collections.Dictionary { [0x77676874L] = weight };
        return font.FindVariation(values, spacingTop: checked((int)spacing));
    }

    public Rid kotlin_find_font_variation_name(Font font, string name, double weight)
    {
        using var values = new Godot.Collections.Dictionary { [name] = weight };
        return font.FindVariation(values);
    }

    private static bool IsExpectedWeightAxis(Godot.Collections.Dictionary axes) =>
        axes.Count == 1 && axes.TryGetValue(0x77676874L, out var weight)
        && weight.VariantType == Variant.Type.Vector3I && weight.AsVector3I() == new Vector3I(100, 900, 400);

    public bool kotlin_font_resource_matches(FontVariation variation)
    {
        using var coordinates = variation.VariationOpentype;
        using var features = variation.OpentypeFeatures;
        return MatchesCoordinates(coordinates) && MatchesFeatures(features);
    }

    private static bool MatchesCoordinates(Godot.Collections.Dictionary values) =>
        values.Count == 2 && values.TryGetValue(0x77676874, out var weight)
        && weight.VariantType == Variant.Type.Float && weight.AsDouble() == 625.5
        && values.TryGetValue("slant", out var slant) && slant.VariantType == Variant.Type.Int && slant.AsInt64() == -6;

    private static bool MatchesFeatures(Godot.Collections.Dictionary values) =>
        values.Count == 2 && values.TryGetValue(0x6c696761, out var ligature)
        && ligature.VariantType == Variant.Type.Int && ligature.AsInt64() == 0
        && values.TryGetValue("kerning", out var kerning) && kerning.VariantType == Variant.Type.Int && kerning.AsInt64() == 1;

    public override void _FontSetVariationCoordinates(Rid font, Godot.Collections.Dictionary coordinates)
    {
        if (!_Has(font))
            return;
        foreach (var entry in coordinates)
        {
            if (entry.Key.VariantType is not (Variant.Type.Int or Variant.Type.String)
                || entry.Value.VariantType is not (Variant.Type.Int or Variant.Type.Float))
                return;
        }
        _variationCoordinates = coordinates.Duplicate();
    }

    public override Godot.Collections.Dictionary _FontGetVariationCoordinates(Rid font) =>
        _Has(font) ? _variationCoordinates.Duplicate() : new();

    public bool kotlin_custom_font_coordinates_match(Rid font)
    {
        FontSetVariationCoordinates(font, new() { { 0x77676874L, 650.25 }, { "slant", -7L },
            { 0x63617365L, 9007199254740993L } });
        var value = FontGetVariationCoordinates(font);
        return value.Count == 3 && value[0x77676874L].VariantType == Variant.Type.Float
            && value[0x77676874L].AsDouble() == 650.25 && value["slant"].AsInt64() == -7L
            && value[0x63617365L].AsInt64() == 9007199254740993L;
    }

    public override Godot.Collections.Dictionary _FontSupportedFeatureList(Rid font) =>
        _Has(font) ? new() {
            { 0x6c696761L, new Godot.Collections.Dictionary { { "type", (long)Variant.Type.Bool }, { "hidden", false }, { "label", "合字 🧪" } } },
            { 4294967295L, new Godot.Collections.Dictionary { { "type", (long)Variant.Type.Int }, { "hidden", true } } },
        } : new();

    public bool kotlin_font_supported_features_match(TextServer primary, Font font, Rid stockRid, Rid customRid)
    {
        var generated = FontSupportedFeatureList(customRid);
        var stock = font.GetSupportedFeatureList();
        var stockServer = primary.FontSupportedFeatureList(stockRid);
        if (generated.Count != 2 || generated[0x6c696761L].AsGodotDictionary()["label"].AsString() != "合字 🧪"
            || stock.Count == 0 || stock.Count != stockServer.Count)
            return false;
        foreach (var key in stock.Keys)
        {
            if (key.VariantType != Variant.Type.Int || !stockServer.ContainsKey(key))
                return false;
            var a = stock[key].AsGodotDictionary();
            var b = stockServer[key].AsGodotDictionary();
            if (a.Count != b.Count)
                return false;
            foreach (var field in a.Keys)
            {
                if (!b.TryGetValue(field, out var value) || !a[field].Equals(value))
                    return false;
            }
        }
        return true;
    }

    public override Godot.Collections.Dictionary _FontGetOtNameStrings(Rid font) =>
        _Has(font) ? new() {
            { "en", new Godot.Collections.Dictionary { { "family_name", "Fixture" }, { "sample_text", "Aa 🧪" } } },
            { "ja", new Godot.Collections.Dictionary { { "family_name", "字形" } } },
        } : new();

    public bool kotlin_font_names_matches(Rid font)
    {
        var names = FontGetOtNameStrings(font);
        return names.Count == 2 && names["en"].AsGodotDictionary()["sample_text"].AsString() == "Aa 🧪"
            && names["ja"].AsGodotDictionary()["family_name"].AsString() == "字形";
    }

    public override Godot.Collections.Dictionary _FontSupportedVariationList(Rid font) =>
        _Has(font) ? new() { { 0x77676874, new Vector3I(100, 900, 400) }, { 0x736c6e74, new Vector3I(-12, 0, 0) } } : new();

    public override void _FontSetOpentypeFeatureOverrides(Rid font, Godot.Collections.Dictionary overrides)
    {
        if (!_Has(font))
            return;
        foreach (var entry in overrides)
            if ((entry.Key.VariantType != Variant.Type.Int && entry.Key.VariantType != Variant.Type.String)
                || entry.Value.VariantType != Variant.Type.Int)
                return;
        _featureOverrides.Dispose();
        _featureOverrides = overrides.Duplicate();
    }

    public override Godot.Collections.Dictionary _FontGetOpentypeFeatureOverrides(Rid font) =>
        _Has(font) ? _featureOverrides.Duplicate() : new();

    public override void _FontSetAscent(Rid font, long size, double value)
    {
        if (_Has(font) && size == 16 && double.IsFinite(value))
            _ascent = value;
    }

    public override double _FontGetAscent(Rid font, long size) => _Has(font) && size == 16 ? _ascent : 0;

    public override void _FontSetGlyphAdvance(Rid font, long size, long glyph, Vector2 advance)
    {
        if (_Has(font) && size == 16 && glyph >= 0)
            _advances[glyph] = advance;
    }

    public override Vector2 _FontGetGlyphAdvance(Rid font, long size, long glyph) =>
        _Has(font) && size == 16 && _advances.TryGetValue(glyph, out var value) ? value : Vector2.Zero;

    public override Godot.Collections.Array<Vector2I> _FontGetSizeCacheList(Rid font) =>
        _Has(font) && _advances.Count > 0 ? new() { new(16, 0) } : new();

    public override int[] _FontGetGlyphList(Rid font, Vector2I size)
    {
        if (!_Has(font) || size != new Vector2I(16, 0))
            return System.Array.Empty<int>();
        var glyphs = new int[_advances.Count];
        var position = 0;
        foreach (var glyph in _advances.Keys)
            glyphs[position++] = (int)glyph;
        return glyphs;
    }

    public override int[] _FontGetSupportedGlyphs(Rid font) =>
        _Has(font) ? new[] { 65, 79, 0x1F3AE } : System.Array.Empty<int>();

    public override int[] _FontGetTextureOffsets(Rid font, Vector2I size, long textureIndex) =>
        _Has(font) && size == new Vector2I(16, 0) && textureIndex == 0 ? new[] { 0, 16, 32 } : System.Array.Empty<int>();

    public override Color[] _FontGetPaletteColors(Rid font, long index) =>
        _Has(font) && index == 1 ? new[] { new Color(2, 0.25f, 0.5f, 0.125f), new Color(0, 0.75f, 1, 1) } : System.Array.Empty<Color>();

    public override Godot.Collections.Dictionary _FontGetGlyphContours(Rid font, long size, long index)
    {
        if (_Has(font) && size == 16)
        {
            if (index == 65)
                return new Godot.Collections.Dictionary
                {
                    ["points"] = new Vector3[] { new(0, 0, 1), new(8, 0, 1), new(0, 6, 1) },
                    ["contours"] = new int[] { 2 },
                    ["orientation"] = true,
                };
            if (index == 79)
                return new Godot.Collections.Dictionary
                {
                    ["points"] = new Vector3[]
                    {
                        new(0, 2, 0), new(0, 0, 1), new(4, 0, 1), new(4, 2, 0),
                        new(6, 0, 1), new(8, 0, 2), new(8, 4, 2), new(6, 4, 1),
                    },
                    ["contours"] = new int[] { 3, 7 },
                    ["orientation"] = false,
                };
        }
        return new Godot.Collections.Dictionary
        {
            ["points"] = System.Array.Empty<Vector3>(),
            ["contours"] = System.Array.Empty<int>(),
            ["orientation"] = false,
        };
    }

    public override Godot.Collections.Array<Godot.Collections.Dictionary> _FontGetSizeCacheInfo(Rid font)
    {
        var entries = new Godot.Collections.Array<Godot.Collections.Dictionary>();
        if (_Has(font) && _advances.Count > 0)
        {
            entries.Add(new Godot.Collections.Dictionary
            {
                ["size_px"] = new Vector2I(16, 0),
                ["glyphs"] = _advances.Count,
                ["textures"] = 1,
                ["textures_size"] = 65536,
            });
            entries.Add(new Godot.Collections.Dictionary
            {
                ["size_px"] = new Vector2I(16, 0),
                ["glyphs"] = _advances.Count,
                ["textures"] = 2,
                ["textures_size"] = 131072,
                ["viewport_oversampling"] = 1.5,
            });
        }
        return entries;
    }

    public override void _FontRemoveSizeCache(Rid font, Vector2I size)
    {
        if (_Has(font) && size == new Vector2I(16, 0))
            _advances.Clear();
    }

    public override void _FontClearSizeCache(Rid font)
    {
        if (_Has(font))
            _advances.Clear();
    }

    public override void _FontSetKerning(Rid font, long size, Vector2I pair, Vector2 offset)
    {
        if (_Has(font) && size == 16)
            _kerning[pair] = offset;
    }

    public override Vector2 _FontGetKerning(Rid font, long size, Vector2I pair) =>
        _Has(font) && size == 16 && _kerning.TryGetValue(pair, out var value) ? value : Vector2.Zero;

    public override Godot.Collections.Array<Vector2I> _FontGetKerningList(Rid font, long size)
    {
        var pairs = new Godot.Collections.Array<Vector2I>();
        if (_Has(font) && size == 16)
            foreach (var pair in _kerning.Keys)
                pairs.Add(pair);
        return pairs;
    }

    public override void _FontRemoveKerning(Rid font, long size, Vector2I pair)
    {
        if (_Has(font) && size == 16)
            _kerning.Remove(pair);
    }

    public override void _FontClearKerningMap(Rid font, long size)
    {
        if (_Has(font) && size == 16)
            _kerning.Clear();
    }
}
