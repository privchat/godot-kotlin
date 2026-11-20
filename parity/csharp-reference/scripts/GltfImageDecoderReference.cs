using Godot;
using System;

public partial class GltfImageDecoderReference : GltfDocumentExtension
{
    private int _decodedImages;
    private int _imageExtensions;
    private byte[] _lastPixels = Array.Empty<byte>();

    public override Error _ImportPreflight(GltfState state, string[] extensions) =>
        Array.IndexOf(extensions, "EXT_kotlin_probe") >= 0 ? Error.Ok : Error.Skip;

    public override Error _ParseImageData(GltfState state, byte[] bytes, string mimeType, Image image)
    {
        if (state == null || image == null || mimeType != "image/x-kotlin-rgba8" || bytes.Length != 12 ||
            bytes[0] != 75 || bytes[1] != 84 || bytes[2] != 76 || bytes[3] != 78)
            return Error.Ok;

        image.SetData(2, 1, false, Image.Format.Rgba8, bytes[4..]);
        _lastPixels = image.GetData();
        _decodedImages++;
        return Error.Ok;
    }

    public override string _GetImageFileExtension()
    {
        _imageExtensions++;
        return ".ktpx";
    }

    public string kotlin_image_decode_witness() =>
        $"{_decodedImages}/{_imageExtensions}:" + string.Join(",", _lastPixels);

    public void ReleaseManagedReference() => Dispose();
}
