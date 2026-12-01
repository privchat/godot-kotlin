using Godot;
using Godot.Collections;

[Tool]
public partial class VisualShaderHooksReference : VisualShaderNodeCustom
{
    private long _optionCalls;
    private int _inputPorts;
    private int _outputPorts = 1;
    private int _properties = 1;
    private int _defaultInput;
    private VisualShaderNode.PortType _inputType;
    private VisualShaderNode.PortType _outputType;

    public void kotlin_set_port_types(long input, long output)
    {
        _inputType = (VisualShaderNode.PortType)input;
        _outputType = (VisualShaderNode.PortType)output;
    }

    public void kotlin_set_port_width_values(int inputs, int outputs, int options, int defaultPort)
    {
        _inputPorts = inputs;
        _outputPorts = outputs;
        _properties = options;
        _defaultInput = defaultPort;
    }

    public override string _GetName() => "Selectable Alpha";
    public override int _GetInputPortCount() => _inputPorts;
    public override VisualShaderNode.PortType _GetInputPortType(int port) => _inputType;
    public override int _GetDefaultInputPort(VisualShaderNode.PortType type) => _defaultInput;
    public override int _GetOutputPortCount() => _outputPorts;
    public override VisualShaderNode.PortType _GetOutputPortType(int port) => _outputType;
    public override string _GetOutputPortName(int port) => "alpha";

    public override int _GetPropertyCount() => _properties;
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
