using Godot;

public partial class XrStatusModesReference : XRInterfaceExtension
{
    private TrackingStatus _status = (TrackingStatus)3;
    private PlayAreaMode _area = (PlayAreaMode)0;

    public void configure_xr_enums(long tracking, long playArea)
    {
        _status = (TrackingStatus)tracking;
        _area = (PlayAreaMode)playArea;
    }

    public override TrackingStatus _GetTrackingStatus() => _status;
    public override PlayAreaMode _GetPlayAreaMode() => _area;
}
