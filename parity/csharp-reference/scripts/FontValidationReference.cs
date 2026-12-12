using Godot;
using Godot.Collections;

[Tool]
public partial class FontValidationReference : TextServerExtension
{
    private TextServer native;
    private Rid offered;
    private bool allow;
    private long validations;
    private bool callbackVerified;

    public void configure_font_validation(TextServer original, Rid font, bool accepted)
    {
        native = original;
        offered = font;
        allow = accepted;
        validations = 0;
        callbackVerified = false;
    }

    public long font_validation_calls() => validations;
    public bool font_validation_verified() => callbackVerified;
    public override string _GetName() => "Font validation probe";
    public override string _GetShortName() => "font-validation-probe";
    public override bool _HasFeature(Feature feature) => native.HasFeature(feature);
    public override bool _Has(Rid rid) => native.Has(rid);
    public override void _FreeRid(Rid rid) => native.FreeRid(rid);
    public override Rid _CreateFont() => offered;
    public override void _FontSetFixedSize(Rid rid, long size) => native.FontSetFixedSize(rid, size);
    public override void _FontSetFixedSizeScaleMode(Rid rid, FixedSizeScaleMode mode) =>
        native.FontSetFixedSizeScaleMode(rid, mode);

    public override Rid _CreateShapedText(Direction direction, Orientation orientation) =>
        native.CreateShapedText(direction, orientation);

    public override void _ShapedTextClear(Rid rid) => native.ShapedTextClear(rid);

    public override bool _ShapedTextAddString(Rid rid, string text, Array<Rid> fonts, long size,
        Dictionary features, string language, Variant meta) =>
        native.ShapedTextAddString(rid, text, fonts, size, features, language, meta);

    public override bool _FontValidate(Rid rid)
    {
        validations++;
        callbackVerified = GodotThread.IsMainThread() && rid == offered && native.Has(rid) && native.FontHasChar(rid, 65);
        TextServerManager.SetPrimaryInterface(native);
        return callbackVerified && allow;
    }
}
