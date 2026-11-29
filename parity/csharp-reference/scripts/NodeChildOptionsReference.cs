using Godot;

public partial class NodeChildOptionsReference : Resource
{
    public bool configure(Node parent, Node front, Node original, Node duplicate, Node back)
    {
        parent.AddChild(original);
        parent.AddChild(front, @internal: Node.InternalMode.Front);
        parent.AddChild(duplicate, forceReadableName: true);
        parent.AddChild(back, forceReadableName: true, @internal: Node.InternalMode.Back);

        return parent.GetChildCount() == 2 && parent.GetChildCount(includeInternal: true) == 4 &&
            parent.GetChild(0) == original && parent.GetChild(-1, false) == duplicate &&
            parent.GetChild(0, true) == front && parent.GetChild<Node2D>(-1, true) == back &&
            parent.GetNode(new NodePath(front.Name)) == front &&
            parent.GetNodeOrNull(new NodePath(back.Name)) == back &&
            parent.GetNodeOrNull(new NodePath(original.Name)) == original &&
            parent.GetNodeOrNull(new NodePath("missing")) == null &&
            duplicate.Name.ToString().StartsWith("Actor", System.StringComparison.Ordinal) && duplicate.Name.ToString() != "Actor";
    }
}
