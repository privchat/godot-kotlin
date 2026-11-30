using System;
using Godot;

public partial class RenderingIntegerWidthsReference : Resource
{
    public bool rendering_integer_widths(
        CanvasItem canvas, Camera3D camera, VisualInstance3D visual, Light2D light2, Light3D light3, Viewport viewport)
    {
        var overflow = 1L << 32;
        var canvasRid = canvas.GetCanvasItem();
        var visualRid = visual.GetInstance();
        var viewportRid = viewport.GetViewportRid();

        bool Preserved() =>
            canvas.VisibilityLayer == uint.MaxValue && canvas.ZIndex == -3 && camera.CullMask == uint.MaxValue &&
            visual.Layers == uint.MaxValue && light2.GetItemCullMask() == int.MinValue &&
            light3.GetCullMask() == uint.MaxValue && light3.ShadowCasterMask == uint.MaxValue &&
            viewport.CanvasCullMask == uint.MaxValue;

        canvas.VisibilityLayer = uint.MaxValue;
        canvas.ZIndex = -3;
        camera.CullMask = uint.MaxValue;
        visual.Layers = uint.MaxValue;
        light2.SetItemCullMask(int.MinValue);
        light3.SetCullMask(uint.MaxValue);
        light3.ShadowCasterMask = uint.MaxValue;
        viewport.CanvasCullMask = uint.MaxValue;
        RenderingServer.CanvasItemSetZIndex(canvasRid, -3);
        RenderingServer.InstanceSetLayerMask(visualRid, uint.MaxValue);
        RenderingServer.ViewportSetCanvasCullMask(viewportRid, uint.MaxValue);
        var valid = Preserved();

        var signedRefused = RefusesOverflow(() => RenderingServer.CanvasItemSetZIndex(canvasRid, checked((int)overflow)));
        var unsignedRefused = RefusesOverflow(() => camera.CullMask = checked((uint)(overflow + 1)));
        return valid && signedRefused && unsignedRefused && Preserved();
    }

    private static bool RefusesOverflow(Action operation)
    {
        try
        {
            operation();
            return false;
        }
        catch (OverflowException)
        {
            return true;
        }
    }
}
