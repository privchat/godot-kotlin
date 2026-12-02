using Godot;

public partial class FontRasterizationPolicyReference : TextServerExtension
{
    private Rid _font;
    private TextServer.FontAntialiasing _antialiasing;
    private TextServer.Hinting _hinting;
    private TextServer.SubpixelPositioning _subpixel;
    private TextServer.FixedSizeScaleMode _scale;
    private bool _keepRounding = true;
    private double _embolden;
    private double _oversampling = -1;

    public void kotlin_offer_font(Rid rid)
    {
        if (!_font.IsValid)
            _font = rid;
    }

    public override string _GetName() => "Parity Rasterization Policy";
    public override string _GetShortName() => "parity-rasterization";
    public override bool _Has(Rid rid) => _font.IsValid && rid == _font;

    public override void _FreeRid(Rid rid)
    {
        if (!_Has(rid))
            return;
        _font = default;
        _antialiasing = default;
        _hinting = default;
        _subpixel = default;
        _scale = default;
        _keepRounding = true;
        _embolden = 0;
        _oversampling = -1;
    }

    public override void _FontSetAntialiasing(Rid rid, TextServer.FontAntialiasing value)
    {
        if (_Has(rid)) _antialiasing = value;
    }

    public override TextServer.FontAntialiasing _FontGetAntialiasing(Rid rid) => _Has(rid) ? _antialiasing : default;

    public override void _FontSetHinting(Rid rid, TextServer.Hinting value)
    {
        if (_Has(rid)) _hinting = value;
    }

    public override TextServer.Hinting _FontGetHinting(Rid rid) => _Has(rid) ? _hinting : default;

    public override void _FontSetSubpixelPositioning(Rid rid, TextServer.SubpixelPositioning value)
    {
        if (_Has(rid)) _subpixel = value;
    }

    public override TextServer.SubpixelPositioning _FontGetSubpixelPositioning(Rid rid) => _Has(rid) ? _subpixel : default;

    public override void _FontSetFixedSizeScaleMode(Rid rid, TextServer.FixedSizeScaleMode value)
    {
        if (_Has(rid)) _scale = value;
    }

    public override TextServer.FixedSizeScaleMode _FontGetFixedSizeScaleMode(Rid rid) => _Has(rid) ? _scale : default;

    public override void _FontSetKeepRoundingRemainders(Rid rid, bool value)
    {
        if (_Has(rid)) _keepRounding = value;
    }

    public override bool _FontGetKeepRoundingRemainders(Rid rid) => !_Has(rid) || _keepRounding;

    public override void _FontSetEmbolden(Rid rid, double value)
    {
        if (_Has(rid) && double.IsFinite(value)) _embolden = value;
    }

    public override double _FontGetEmbolden(Rid rid) => _Has(rid) ? _embolden : 0;

    public override void _FontSetOversampling(Rid rid, double value)
    {
        if (_Has(rid) && double.IsFinite(value)) _oversampling = value;
    }

    public override double _FontGetOversampling(Rid rid) => _Has(rid) ? _oversampling : -1;
}
