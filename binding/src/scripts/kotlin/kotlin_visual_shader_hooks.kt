package test.project

import godot.api.Shader
import godot.api.VisualShader
import godot.api.VisualShaderNode
import godot.api.VisualShaderNodeCustom
import godot.scripting.PackedStringArray

class KotlinVisualShaderHooks : VisualShaderNodeCustom() {
    private var optionCalls = 0L
    private var inputPorts = 0L
    private var outputPorts = 1L
    private var propertyCount = 1L
    private var defaultInput = 0L
    private var inputType = VisualShaderNode.PortType.SCALAR.value
    private var outputType = VisualShaderNode.PortType.SCALAR.value

    fun kotlin_set_port_types(input: Long, output: Long) {
        inputType = input
        outputType = output
    }

    fun kotlin_set_port_width_values(inputs: Long, outputs: Long, options: Long, defaultPort: Long) {
        inputPorts = inputs
        outputPorts = outputs
        propertyCount = options
        defaultInput = defaultPort
    }

    fun _get_name(): String = "Selectable Alpha"
    fun _get_input_port_count(): Long = inputPorts
    fun _get_input_port_type(port: Long): VisualShaderNode.PortType = VisualShaderNode.PortType(inputType)
    fun _get_default_input_port(type: VisualShaderNode.PortType): Long = defaultInput
    fun _get_output_port_count(): Long = outputPorts
    fun _get_output_port_type(port: Long): Long = outputType
    fun _get_output_port_name(port: Long): String = "alpha"

    fun _get_property_count(): Long = propertyCount
    fun _get_property_name(index: Long): String = "Strength"

    fun _get_property_options(index: Long): PackedStringArray {
        if (index != 0L) return PackedStringArray(emptyList())
        optionCalls++
        return PackedStringArray(listOf("Subtle", "Strong"))
    }

    fun options_requested(): Boolean = optionCalls > 0L

    fun _get_global_code(mode: Shader.Mode): String {
        if (mode != Shader.Mode.CANVAS_ITEM) return ""
        val strength = if (getOptionIndex(0L) == 1L) "0.8" else "0.2"
        return "const float PARITY_OPTION_ALPHA = " + strength + ";"
    }

    fun _get_func_code(mode: Shader.Mode, stage: VisualShader.Type): String =
        if (mode == Shader.Mode.CANVAS_ITEM && stage == VisualShader.Type.FRAGMENT)
            "COLOR.rgb = vec3(PARITY_OPTION_ALPHA); // parity_fragment_hook"
        else ""

    fun _get_code(inputs: List<String>, outputs: List<String>, mode: Shader.Mode, stage: VisualShader.Type): String =
        if (mode == Shader.Mode.CANVAS_ITEM && stage == VisualShader.Type.FRAGMENT && outputs.size == 1)
            outputs[0] + " = PARITY_OPTION_ALPHA;"
        else ""
}
