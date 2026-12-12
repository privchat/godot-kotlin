using Godot;

public partial class XrRateMapReference : XRInterfaceExtension
{
    private VrsTextureFormat _format;
    private Rid _texture;
    private long _queries;
    private long _handoffs;

    public override StringName _GetName() => new("CSharp XR rate map");
    public override uint _GetCapabilities() => 0;
    public override bool _IsInitialized() => false;

    public void configure_rate_map(long formatCode, Rid offered)
    {
        _format = (VrsTextureFormat)formatCode;
        _texture = offered;
        _queries = 0;
        _handoffs = 0;
    }

    public override VrsTextureFormat _GetVrsTextureFormat()
    {
        _queries++;
        return _format;
    }

    public override Rid _GetVrsTexture()
    {
        _handoffs++;
        return _texture;
    }

    public long format_calls() => _queries;
    public long texture_calls() => _handoffs;
    public void ReleaseManagedReference() => Dispose();
}
