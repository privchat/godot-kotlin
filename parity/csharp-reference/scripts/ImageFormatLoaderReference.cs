using Godot;

public partial class ImageFormatLoaderReference : ImageFormatLoaderExtension
{
    private bool installed;
    private bool recognized;
    private int loaded;
    private int rejected;
    private Error loadReply;

    public void configure_load_reply(long value) => loadReply = (Error)value;

    public string kotlin_state() =>
        $"script=KotlinImageFormatLoader installed={Bits(installed)} recognized={Bits(recognized)} loaded={loaded} rejected={rejected}";

    private static string Bits(bool flag) => flag ? "true" : "false";

    public void install()
    {
        if (installed)
            return;
        AddFormatLoader();
        installed = true;
    }

    public void uninstall()
    {
        if (!installed)
            return;
        RemoveFormatLoader();
        installed = false;
    }

    // The driver owns these objects on the Godot side. Drop only our wrappers
    // after the engine callback and loader registration have finished.
    public void release_image_wrapper(Image image) => image.Dispose();

    public void release_loader_wrapper() => Dispose();

    public bool kotlin_image_dimensions()
    {
        using var image = Image.CreateEmpty(2, 2, true, Image.Format.Rgba8);
        var red = new Color(1, 0, 0, 1);
        image.SetPixel(1, 1, red);
        var exact = image.GetWidth() == 2 && image.GetHeight() == 2 &&
            image.GetPixel(1, 1) == red && image.GetMipmapOffset(1) == 16;
        image.Resize(4, 4, Image.Interpolation.Nearest);
        var resized = image.GetWidth() == 4 && image.GetHeight() == 4;
        image.Crop(3, 2);
        var cropped = image.GetWidth() == 3 && image.GetHeight() == 2;
        byte[] data = [255, 0, 0, 255];
        image.SetData(1, 1, false, Image.Format.Rgba8, data);
        using var copy = Image.CreateFromData(1, 1, false, Image.Format.Rgba8, data);
        return exact && resized && cropped && image.GetWidth() == 1 && image.GetHeight() == 1 &&
            copy.GetPixel(0, 0) == red && image.GetPixel(0, 0) == red;
    }

    public override string[] _GetRecognizedExtensions()
    {
        recognized = true;
        return ["kpix"];
    }

    public override Error _LoadImage(Image image, FileAccess file, ImageFormatLoader.LoaderFlags flags, float scale)
    {
        if (flags != 0 || scale != 1.0f)
            return Error.Unavailable;

        var magic = file.GetLength() == 7 ? file.GetBuffer(3) : [];
        if (magic.Length != 3 || magic[0] != 75 || magic[1] != 80 || magic[2] != 49)
        {
            rejected++;
            return Error.FileCorrupt;
        }
        if (loadReply != Error.Ok)
            return loadReply;
        image.SetData(1, 1, false, Image.Format.Rgba8, file.GetBuffer(4));
        loaded++;
        return Error.Ok;
    }
}
