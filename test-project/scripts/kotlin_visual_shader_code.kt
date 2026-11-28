package test.project

import godot.api.Shader
import godot.api.VisualShader
import godot.api.VisualShaderNode
import godot.api.VisualShaderNodeCustom

class KotlinVisualShaderCode : VisualShaderNodeCustom() {
    private var codeCalls = 0L
    private var receivedPorts = false

    fun _get_name(): String = "Kotlin Fold Alpha"
    fun _get_input_port_count(): Long = 1L
    fun _get_input_port_type(port: Long): VisualShaderNode.PortType = VisualShaderNode.PortType.SCALAR
    fun _get_input_port_name(port: Long): String = "input_alpha"
    fun _get_input_port_default_value(port: Long): Any? = 0.75
    fun _get_output_port_count(): Long = 1L
    fun _get_output_port_type(port: Long): VisualShaderNode.PortType = VisualShaderNode.PortType.SCALAR
    fun _get_output_port_name(port: Long): String = "output_alpha"

    fun _get_code(inputs: List<String>, outputs: List<String>, mode: Shader.Mode, stage: VisualShader.Type): String {
        codeCalls++
        receivedPorts = inputs.size == 1 && outputs.size == 1 && inputs[0].isNotEmpty() && outputs[0].isNotEmpty() &&
            mode == Shader.Mode.CANVAS_ITEM && stage == VisualShader.Type.FRAGMENT
        if (!receivedPorts) return ""
        return outputs[0] + " = " + inputs[0] + " * 0.5; // parity_alpha_code"
    }

    fun get_code_calls(): Long = codeCalls
    fun ordinary_names(input: List<String>): Long = input.size.toLong()

    fun received_ports(): Boolean = receivedPorts
}
