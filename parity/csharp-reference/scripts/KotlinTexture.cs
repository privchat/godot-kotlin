// C# counterpart of binding/src/scripts/kotlin/kotlin_texture.kt (P5-139): a Texture2D written in C#. The class keeps
// the Kotlin script's name so the shared driver's assertions (`script=KotlinTexture …`) read the same.
using Godot;

public partial class KotlinTexture : Texture2D
{
    private long sizeQueries, opaqueQueries, draws, localSetups;
    private string lastRect = "";
    private double lastAlpha = -1.0;
    private bool canvasSeen;

    public override int _GetWidth()
    {
        sizeQueries++;
        return 24;
    }

    public override int _GetHeight()
    {
        sizeQueries++;
        return 16;
    }

    public override bool _HasAlpha() => true;

    public override bool _IsPixelOpaque(int x, int y)
    {
        opaqueQueries++;
        return x < 12 && y >= 0;
    }

    public override void _DrawRect(Rid toCanvasItem, Rect2 rect, bool tile, Color modulate, bool transpose)
    {
        draws++;
        lastRect = $"{(long)rect.Size.X}x{(long)rect.Size.Y}";
        lastAlpha = modulate.A;
        canvasSeen = toCanvasItem.Id != 0;
    }

    public override void _SetupLocalToScene() => localSetups++;

    public string kotlin_state() =>
        $"script=KotlinTexture sized={KFormat.B(sizeQueries > 0)} opaque={KFormat.B(opaqueQueries > 0)} draws={KFormat.B(draws > 0)} " +
        $"rect={lastRect} alpha={KFormat.D(lastAlpha)} canvas={KFormat.B(canvasSeen)} local={localSetups}";
}
