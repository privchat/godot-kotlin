package godot.binding

import godot.gdext.GDEXTENSION_VARIANT_TYPE_STRING_NAME
import godot.scripting.EditorWorkspaceValue
import godot.scripting.StringName

internal fun editorWorkspaceDictionary(values: Map<StringName, EditorWorkspaceValue>): CValue.FileDictionary =
    CValue.FileDictionary(
        values.map { (name, value) -> CValue.Name(name.text) to editorWorkspaceCell(value) },
        keyBuiltin = GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong(),
    )

private fun editorWorkspaceCell(value: EditorWorkspaceValue): CValue = when (value) {
    EditorWorkspaceValue.Nil -> CValue.Nil
    is EditorWorkspaceValue.Flag -> CValue.Flag(value.value)
    is EditorWorkspaceValue.Integer -> CValue.Number(value.value)
    is EditorWorkspaceValue.Decimal -> CValue.Decimal(value.value)
    is EditorWorkspaceValue.Text -> CValue.Text(value.value)
    is EditorWorkspaceValue.Name -> CValue.Name(value.value.text)
    is EditorWorkspaceValue.Path -> CValue.Prop(NodePathValue(value.value))
    is EditorWorkspaceValue.Math -> {
        val (kind, components) = checkNotNull(mathComponents(value.value))
        CValue.Prop(mathPropOf(kind, components))
    }
    is EditorWorkspaceValue.Sequence -> CValue.Items(value.values.map(::editorWorkspaceCell))
    is EditorWorkspaceValue.Table -> editorWorkspaceDictionary(value.values)
}
