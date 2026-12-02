#:property PublishAot=false
#:property NuGetAudit=false
using System.IO.Compression;
using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text.Json;

// Run from the repository root with .NET 10: dotnet run parity/csharp_audio_pointer_surface.cs -- <official-mono-zip>
bool movieWriter = args.Length == 2 && args[1] == "--movie-writer";
if (args.Length != 1 && !movieWriter)
    throw new ArgumentException("Pass the official macOS .NET editor archive and optionally --movie-writer.");

using var release = JsonDocument.Parse(File.ReadAllBytes("tools/release-4.8-beta3.json"));
const string archiveName = "Godot_v4.8-beta3_mono_macos.arm64.zip";
var asset = release.RootElement.GetProperty("assets").EnumerateArray().Single(x => x.GetProperty("name").GetString() == archiveName);
using var archive = File.OpenRead(args[0]);
var digest = Convert.ToHexStringLower(SHA256.HashData(archive));
if (asset.GetProperty("digest").GetString() != $"sha256:{digest}")
    throw new InvalidDataException("The archive does not match the pinned release asset.");

using var dump = JsonDocument.Parse(File.ReadAllBytes("godot-api/4.8-beta3/extension_api.json"));
var native = new List<string>();
foreach (var type in dump.RootElement.GetProperty("classes").EnumerateArray())
{
    string? owner = type.GetProperty("name").GetString();
    if ((movieWriter && owner != "MovieWriter") || !type.TryGetProperty("methods", out var methods))
        continue;
    foreach (var method in methods.EnumerateArray())
        if (method.GetProperty("is_virtual").GetBoolean() && method.TryGetProperty("arguments", out var arguments) &&
            arguments.EnumerateArray().Any(a =>
            {
                string? name = a.GetProperty("type").GetString();
                return movieWriter ? name == "const int32_t*" : name?.EndsWith("AudioFrame*") == true;
            }))
            native.Add(owner + "." + method.GetProperty("name").GetString());
}
var expected = movieWriter
    ? new[] { (Owner: "MovieWriter", Native: "_write_frame", Managed: "_WriteFrame", Control: "_WriteBegin") }
    : new[]
{
    (Owner: "AudioEffectInstance", Native: "_process", Managed: "_Process", Control: "_ProcessSilence"),
    (Owner: "AudioStreamPlayback", Native: "_mix", Managed: "_Mix", Control: "_GetPlaybackPosition"),
    (Owner: "AudioStreamPlaybackResampled", Native: "_mix_resampled", Managed: "_MixResampled", Control: "_GetStreamSamplingRate")
};
if (!native.Order().SequenceEqual(expected.Select(r => r.Owner + "." + r.Native).Order()))
    throw new InvalidDataException("Review the native pointer virtuals in the new dump.");

archive.Position = 0;
using var zip = new ZipArchive(archive);
var configurations = new List<object>();
foreach (var config in new[] { "Debug", "Release" })
{
    string entry = $"Godot_mono.app/Contents/Resources/GodotSharp/Api/{config}/GodotSharp.dll";
    using var input = (zip.GetEntry(entry) ?? throw new InvalidDataException(entry)).Open();
    using var dll = new MemoryStream();
    input.CopyTo(dll);
    dll.Position = 0;
    using var pe = new PEReader(dll);
    var reader = pe.GetMetadataReader();
    var rows = new List<object>();
    foreach (var row in expected)
    {
        var type = reader.TypeDefinitions.Select(reader.GetTypeDefinition).Single(t =>
            reader.GetString(t.Namespace) == "Godot" && reader.GetString(t.Name) == row.Owner);
        var methods = type.GetMethods().Select(reader.GetMethodDefinition).ToArray();
        if (methods.Any(m => reader.GetString(m.Name) == row.Managed))
            throw new InvalidDataException($"Revisit C# parity for {row.Owner}.{row.Managed}.");
        var control = methods.Single(m => reader.GetString(m.Name) == row.Control);
        var flags = control.Attributes;
        if ((flags & MethodAttributes.MemberAccessMask) != MethodAttributes.Public ||
            !flags.HasFlag(MethodAttributes.Virtual) || flags.HasFlag(MethodAttributes.Final))
            throw new InvalidDataException($"Expected an overridable control on {row.Owner}.");
        if (!movieWriter)
        {
            rows.Add(new { owner = row.Owner, absent = row.Managed, public_virtual_control = row.Control });
            continue;
        }

        var lifecycle = new[] { "_GetAudioMixRate", "_GetAudioSpeakerMode", "_HandlesFile",
            "_GetSupportedExtensions", "_WriteBegin", "_WriteEnd" };
        foreach (string name in lifecycle)
        {
            var method = methods.Single(m => reader.GetString(m.Name) == name);
            if ((method.Attributes & MethodAttributes.MemberAccessMask) != MethodAttributes.Public ||
                !method.Attributes.HasFlag(MethodAttributes.Virtual) || method.Attributes.HasFlag(MethodAttributes.Final))
                throw new InvalidDataException($"Expected public overridable MovieWriter.{name}.");
        }
        var addWriter = methods.Single(m => reader.GetString(m.Name) == "AddWriter");
        if ((addWriter.Attributes & MethodAttributes.MemberAccessMask) != MethodAttributes.Public ||
            !addWriter.Attributes.HasFlag(MethodAttributes.Static))
            throw new InvalidDataException("Expected public static MovieWriter.AddWriter.");

        rows.Add(new { owner = row.Owner, absent = row.Managed, public_static = "AddWriter",
            public_virtual = lifecycle });
    }
    configurations.Add(new { configuration = config, assembly_sha256 = Convert.ToHexStringLower(SHA256.HashData(dll.ToArray())), rows });
}
Console.WriteLine(JsonSerializer.Serialize(new { archive = archiveName, archive_sha256 = digest, native, configurations },
    new JsonSerializerOptions { WriteIndented = true }));
