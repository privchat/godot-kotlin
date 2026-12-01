using Godot;

public partial class DirectBody2DWidthReference : PhysicsDirectBodyState2DExtension
{
    private uint _mask;
    private int _contact;

    public void kotlin_reply(uint mask, int contact)
    {
        _mask = mask;
        _contact = contact;
    }

    public override uint _GetCollisionLayer() => _mask;
    public override uint _GetCollisionMask() => _mask;
    public override int _GetContactCount() => _contact;
    public override int _GetContactLocalShape(int index) => index == 4 ? _contact : 0;
    public override int _GetContactColliderShape(int index) => index == 7 ? _contact : 0;
}
