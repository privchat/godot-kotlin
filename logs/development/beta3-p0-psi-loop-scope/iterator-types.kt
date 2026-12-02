package proof.loop
class LoopRange
interface Left
interface Right
class Ambiguous : Left, Right
class Item
class Wrong
class ExactIterator {
    operator fun hasNext(): Boolean = false
    operator fun next(): Item = Item()
}
class BroadIterator {
    operator fun hasNext(): Boolean = false
    operator fun next(): Wrong = Wrong()
}
operator fun Any.iterator(): BroadIterator = BroadIterator()
operator fun Left.iterator(): ExactIterator = ExactIterator()
operator fun Right.iterator(): BroadIterator = BroadIterator()
