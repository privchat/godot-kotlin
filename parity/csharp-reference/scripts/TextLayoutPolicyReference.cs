using Godot;

public partial class TextLayoutPolicyReference : TextServerExtension
{
    private Rid _shaped;
    private TextServer.Direction _direction;
    private TextServer.Orientation _orientation;

    public void kotlin_offer_layout(Rid rid)
    {
        if (!_shaped.IsValid)
            _shaped = rid;
    }

    public override string _GetName() => "Parity Text Layout Policy";
    public override string _GetShortName() => "parity-text-layout";

    public override bool _Has(Rid rid) => _shaped.IsValid && rid == _shaped;

    public override void _FreeRid(Rid rid)
    {
        if (!_Has(rid))
            return;
        _shaped = default;
        _direction = default;
        _orientation = default;
    }

    public override void _ShapedTextSetDirection(Rid rid, TextServer.Direction value)
    {
        if (_Has(rid))
            _direction = value;
    }

    public override TextServer.Direction _ShapedTextGetDirection(Rid rid) => _Has(rid) ? _direction : default;

    public override TextServer.Direction _ShapedTextGetInferredDirection(Rid rid) =>
        _Has(rid) ? TextServer.Direction.Rtl : TextServer.Direction.Ltr;

    public override void _ShapedTextSetOrientation(Rid rid, TextServer.Orientation value)
    {
        if (_Has(rid))
            _orientation = value;
    }

    public override TextServer.Orientation _ShapedTextGetOrientation(Rid rid) => _Has(rid) ? _orientation : default;

    public override long _ShapedTextGetDominantDirectionInRange(Rid rid, long start, long end)
    {
        if (!_Has(rid))
            return (long)TextServer.Direction.Auto;
        return (start, end) switch
        {
            (0, 2) => (long)TextServer.Direction.Rtl,
            (2, 5) => (long)TextServer.Direction.Ltr,
            _ => (long)TextServer.Direction.Auto,
        };
    }
}
