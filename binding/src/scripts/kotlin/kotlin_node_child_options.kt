package test.project

import godot.api.NodeInternalMode
import godot.api.Resource
import godot.api.getChildCount
import godot.scripting.Node
import godot.scripting.NodePath

class KotlinNodeChildOptions : Resource() {
    fun configure(parent: Node, front: Node, original: Node, duplicate: Node, back: Node): Boolean {
        val addDefault: (Node) -> Unit = parent::addChild
        val getDefault: (Long) -> Node = parent::getChild
        val lookupDefault: (String) -> Node? = parent::getNodeOrNull
        addDefault(original)
        parent.addChild(front, internalMode = NodeInternalMode.FRONT)
        parent.addChild(duplicate, forceReadableName = true)
        parent.addChild(back, forceReadableName = true, internalMode = NodeInternalMode.BACK)

        return parent.childCount == 2L && parent.getChildCount(includeInternal = true) == 4L &&
            getDefault(0).name == original.name && parent.getChild(-1, false).name == duplicate.name &&
            parent.getChild(0, true).name == front.name && parent.getChild2D(-1, true).name == back.name &&
            parent.getNode(NodePath(front.name)).name == front.name &&
            parent.getNodeOrNull(NodePath(back.name))?.name == back.name &&
            lookupDefault(original.name)?.name == original.name && parent.getNodeOrNull(NodePath("missing")) == null &&
            duplicate.name.startsWith("Actor") && duplicate.name != "Actor"
    }

    fun refuse_invalid(parent: Node, child: Node): Boolean =
        runCatching { parent.addChild(child, internalMode = NodeInternalMode(Long.MAX_VALUE)) }.isFailure &&
            child.parent == null && parent.getChildCount(includeInternal = true) == 4L
}
