using Godot;

public partial class ImageFormatLoaderReference : ImageFormatLoaderExtension
{
    private bool installed;
    private bool recognized;
    private int loaded;
    private int rejected;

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
        image.SetData(1, 1, false, Image.Format.Rgba8, file.GetBuffer(4));
        loaded++;
        return Error.Ok;
    }
}
