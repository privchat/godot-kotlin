using Godot;
using Godot.Collections;

public partial class GltfImageExportReference : GltfDocumentExtension
{
    private const string Format = "Probe PNG";

    public override string[] _GetSaveableImageFormats() => [Format];
    public override string _GetImageFileExtension() => ".png";

    public override byte[] _SerializeImageToBytes(GltfState state, Image image, Dictionary metadata, string selected, float quality)
    {
        if (selected != Format || metadata["name"].AsString() != "proof" || quality != 0.75f)
            return [];
        GD.Print("GLTF_IMAGE_EXPORT_CALLBACK embedded");
        metadata["mimeType"] = "image/png";
        return image.SavePngToBuffer();
    }

    public override Error _SaveImageAtPath(GltfState state, Image image, string path, string selected, float quality)
    {
        if (selected != Format || quality != 0.75f)
            return Error.Skip;
        GD.Print("GLTF_IMAGE_EXPORT_CALLBACK external");
        return image.SavePng(path);
    }

    public override Error _SerializeTextureJson(GltfState state, Dictionary metadata, GltfTexture texture, string selected)
    {
        if (selected != Format)
            return Error.Skip;
        GD.Print("GLTF_IMAGE_EXPORT_CALLBACK texture");
        metadata["source"] = texture.SrcImage;
        return Error.Ok;
    }

    public void ReleaseManagedReference() => Dispose();
}
