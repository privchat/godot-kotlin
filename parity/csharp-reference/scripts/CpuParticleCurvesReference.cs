#nullable enable

using Godot;

[Tool]
public partial class CpuParticleCurvesReference : EditorPlugin
{
    public void set_curve_2d(CpuParticles2D particles, int which, Curve? curve)
    {
        particles.SetParamCurve((CpuParticles2D.Parameter)which, curve);
        curve?.Dispose();
    }

    public void set_curve_3d(CpuParticles3D particles, int which, Curve? curve)
    {
        particles.SetParamCurve((CpuParticles3D.Parameter)which, curve);
        curve?.Dispose();
    }
}
