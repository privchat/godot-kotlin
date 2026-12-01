package test.project

import godot.api.InputEventKey
import godot.api.Resource
import godot.api.StreamPeerBuffer
import godot.api.processPriority
import godot.scripting.Node

class KotlinNativeIntegerWidths : Resource() {
    fun native_integer_widths(buffer: StreamPeerBuffer, node: Node, key: InputEventKey): Boolean {
        val wide = 0x1_0000_0000L
        val codePoint = 0x1f680L
        node.processPriority = -3
        key.unicode = codePoint

        buffer.put8(Byte.MIN_VALUE.toLong())
        buffer.putU8(UByte.MAX_VALUE.toLong())
        buffer.put16(Short.MIN_VALUE.toLong())
        buffer.putU16(UShort.MAX_VALUE.toLong())
        buffer.put32(Int.MIN_VALUE.toLong())
        buffer.putU32(UInt.MAX_VALUE.toLong())
        buffer.put64(Long.MIN_VALUE)
        buffer.putU64(-1L)
        val size = buffer.getSize()
        val end = buffer.getPosition()
        val bytes = buffer.dataArray
        val refused = listOf<() -> Any?>(
            { buffer.put8(-129) }, { buffer.put8(128) },
            { buffer.putU8(-1) }, { buffer.putU8(256) },
            { buffer.put16(-32769) }, { buffer.put16(32768) },
            { buffer.putU16(-1) }, { buffer.putU16(65536) },
            { buffer.put32(wide + 1) }, { buffer.putU32(-1) },
            { buffer.putU32(wide) }, { node.processPriority = wide + 3 },
            { key.unicode = -1 }, { key.unicode = wide + codePoint },
        ).map { operation ->
            try {
                operation()
                false
            } catch (_: IllegalArgumentException) {
                true
            }
        }.all { it }
        val unchanged = size == 30L && end == size && buffer.getSize() == size &&
            buffer.getPosition() == end && buffer.dataArray == bytes &&
            node.processPriority == -3L && key.unicode == codePoint
        buffer.seek(0)
        val readback = listOf(buffer.get8(), buffer.getU8(), buffer.get16(), buffer.getU16(),
            buffer.get32(), buffer.getU32(), buffer.get64(), buffer.getU64())
        return refused && unchanged && readback == listOf(
            Byte.MIN_VALUE.toLong(), UByte.MAX_VALUE.toLong(), Short.MIN_VALUE.toLong(),
            UShort.MAX_VALUE.toLong(), Int.MIN_VALUE.toLong(), UInt.MAX_VALUE.toLong(), Long.MIN_VALUE, -1L,
        )
    }
}
