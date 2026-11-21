using Godot;

public partial class GraphNodeDrawReference : GraphNode
{
    private Vector2I? left;
    private Vector2I? right;
    private bool valid = true;

    public void kotlin_reset_ports()
    {
        left = null;
        right = null;
        valid = true;
    }

    public long kotlin_port_draw_mask()
    {
        if (!valid || (left is Vector2I a && right is Vector2I b && (a.X >= b.X || a.Y != b.Y)))
            return -1;
        return (left.HasValue ? 1 : 0) + (right.HasValue ? 2 : 0);
    }

    public override void _DrawPort(int slot, Vector2I position, bool leftPort, Color color)
    {
        if (slot != 0 || position.X < 0 || position.Y <= 0 || color != (leftPort ? Colors.Red : Colors.Blue))
        {
            valid = false;
            return;
        }
        DrawCircle(position, 3, color);
        if (leftPort)
            left = position;
        else
            right = position;
    }
}
