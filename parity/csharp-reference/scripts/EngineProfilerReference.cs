using Godot;
using Godot.Collections;

public partial class EngineProfilerReference : EngineProfiler
{
    private int _toggles;
    private int _frames;
    private int _ticks;
    private bool _validTicks = true;
    private bool _optionsMatch;
    private bool _frameMatches;
    private bool _emptyDisable;

    public override void _Toggle(bool enable, Array options)
    {
        _toggles++;
        if (enable)
            _optionsMatch = options.Count == 2 && options[0].AsString() == "profile Ω" && options[1].AsInt64() == 43;
        else
            _emptyDisable = options.Count == 0;
    }

    public override void _AddFrame(Array data)
    {
        _frames++;
        _frameMatches = data.Count == 3 && data[0].AsInt64() == 12 &&
                        data[1].AsString() == "frame 初" && data[2].AsBool();
    }

    public override void _Tick(double frameTime, double processTime, double physicsTime, double physicsFrameTime)
    {
        _ticks++;
        _validTicks = _validTicks && double.IsFinite(frameTime) && frameTime >= 0 &&
                      double.IsFinite(processTime) && processTime >= 0 &&
                      double.IsFinite(physicsTime) && physicsTime >= 0 &&
                      double.IsFinite(physicsFrameTime) && physicsFrameTime > 0;
    }

    public Array<long> kotlin_snapshot() => new()
    {
        _toggles, _frames, _ticks, _validTicks ? 1 : 0, _optionsMatch ? 1 : 0,
        _frameMatches ? 1 : 0, _emptyDisable ? 1 : 0,
    };
}
