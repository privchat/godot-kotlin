using Godot;
using Godot.Collections;

[Tool]
public partial class VisualShaderHooksReference : VisualShaderNodeCustom
{
    private long _optionCalls;

    public override string _GetName() => "Selectable Alpha";
    public override int _GetOutputPortCount() => 1;
    public override VisualShaderNode.PortType _GetOutputPortType(int port) => VisualShaderNode.PortType.Scalar;
    public override string _GetOutputPortName(int port) => "alpha";

    public override int _GetPropertyCount() => 1;
    public override string _GetPropertyName(int index) => "Strength";
    public override string[] _GetPropertyOptions(int index)
    {
        if (index != 0)
            return [];
        _optionCalls++;
        return ["Subtle", "Strong"];
    }

    public bool options_requested() => _optionCalls > 0;

    public override string _GetGlobalCode(Shader.Mode mode) =>
        mode == Shader.Mode.CanvasItem
            ? $"const float PARITY_OPTION_ALPHA = {(GetOptionIndex(0) == 1 ? "0.8" : "0.2")};"
            : "";

    public override string _GetFuncCode(Shader.Mode mode, VisualShader.Type stage) =>
        mode == Shader.Mode.CanvasItem && stage == VisualShader.Type.Fragment
            ? "COLOR.rgb = vec3(PARITY_OPTION_ALPHA); // parity_fragment_hook"
            : "";

    public override string _GetCode(Array<string> inputs, Array<string> outputs, Shader.Mode mode, VisualShader.Type stage) =>
        mode == Shader.Mode.CanvasItem && stage == VisualShader.Type.Fragment && outputs.Count == 1
            ? $"{outputs[0]} = PARITY_OPTION_ALPHA;"
            : "";
}
