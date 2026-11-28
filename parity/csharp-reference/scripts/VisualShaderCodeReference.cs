using Godot;
using Godot.Collections;

[Tool]
public partial class VisualShaderCodeReference : VisualShaderNodeCustom
{
    private long _codeCalls;
    private bool _receivedPorts;

    public override string _GetName() => "Kotlin Fold Alpha";
    public override int _GetInputPortCount() => 1;
    public override VisualShaderNode.PortType _GetInputPortType(int port) => VisualShaderNode.PortType.Scalar;
    public override string _GetInputPortName(int port) => "input_alpha";
    public override Variant _GetInputPortDefaultValue(int port) => 0.75;
    public override int _GetOutputPortCount() => 1;
    public override VisualShaderNode.PortType _GetOutputPortType(int port) => VisualShaderNode.PortType.Scalar;
    public override string _GetOutputPortName(int port) => "output_alpha";

    public override string _GetCode(Array<string> inputs, Array<string> outputs, Shader.Mode mode, VisualShader.Type stage)
    {
        _codeCalls++;
        _receivedPorts = inputs.Count == 1 && outputs.Count == 1 && inputs[0].Length > 0 && outputs[0].Length > 0 &&
            mode == Shader.Mode.CanvasItem && stage == VisualShader.Type.Fragment;
        return _receivedPorts ? $"{outputs[0]} = {inputs[0]} * 0.5; // parity_alpha_code" : "";
    }

    public long get_code_calls() => _codeCalls;
    public bool received_ports() => _receivedPorts;
}
