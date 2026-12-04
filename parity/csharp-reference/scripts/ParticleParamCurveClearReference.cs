using Godot;

[Tool]
public partial class ParticleParamCurveClearReference : EditorPlugin
{
    public void install_curves(ParticleProcessMaterial material, CurveTexture angular, CurveTexture scaling)
    {
        material.SetParamTexture(ParticleProcessMaterial.Parameter.AngularVelocity, angular);
        material.SetParamTexture(ParticleProcessMaterial.Parameter.ScaleOverVelocity, scaling);
        // The native caller owns the material and its installed curves.
        material.Dispose();
        angular.Dispose();
        scaling.Dispose();
    }

    public void clear_scale(ParticleProcessMaterial material)
    {
        material.SetParamTexture(ParticleProcessMaterial.Parameter.ScaleOverVelocity, null);
        material.Dispose();
    }

    public void rebind_scale(ParticleProcessMaterial material, CurveTexture texture)
    {
        material.SetParamTexture(ParticleProcessMaterial.Parameter.ScaleOverVelocity, texture);
        material.Dispose();
        texture.Dispose();
    }
}
