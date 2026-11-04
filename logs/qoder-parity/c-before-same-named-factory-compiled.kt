# generator at 392522c, case refused-same-named-factory
# exit=0
# generateScriptTables: 28 source file(s) → ApiStore(19 methods, 0 properties), ArityBase(5 methods, 1 properties), ArityChild(8 methods, 2 properties, inherits ArityBase), ArityStore(14 methods, 1 properties), ArrayStore(18 methods, 1 properties), BoundaryStore(22 methods, 1 properties), CallableStore(14 methods, 1 properties), ChainBase(6 methods, 5 properties), ChainChild(9 methods, 7 properties, inherits ChainMiddle → ChainBase), ChainMiddle(8 methods, 6 properties, inherits ChainBase), ClosureStore(10 methods, 1 properties), DebugStore(3 methods, 2 properties), DefectProbeStore(12 methods, 0 properties), Enemy(8 methods, 2 properties), ExportHolder(46 methods, 13 properties), FaultProbe(3 methods, 1 properties), LeakStore(8 methods, 1 properties), MemberStore(8 methods, 1 properties), MemberStoreB(2 methods, 0 properties), ObjectListStore(19 methods, 1 properties), Player(37 methods, 4 properties), RefStore(13 methods, 1 properties), SignalArgsStore(25 methods, 1 properties), SignalStore(9 methods, 1 properties), StressStore(7 methods, 1 properties), SyntaxStore(7 methods, 3 properties), ThreadRefStore(7 methods, 1 properties), TmpRefusedSameNamedFactory(1 methods, 1 properties)
# generateScriptTables: 3 source file(s) carry 5 ownership accessor(s) and 9 carry 31 owning-container factory call(s) in godotScriptSources/
# BUILD SUCCESSFUL in 490ms
# the author's bytes were:
# | package test.project
# | 
# | import godot.scripting.Export
# | import godot.scripting.GodotScript
# | import godot.scripting.Signal
# | 
# | fun mutableListOf(): Long = 0L
# | 
# | class TmpRefusedSameNamedFactory : GodotScript() {
# |     @Export var pack: List<RefCounted> = listOf()
# | 
# |     fun kotlin_any(): Long {
# |         pack = mutableListOf<RefCounted>()
# |         return mutableListOf()
# |     }
# | }
# what follows is the copy it compiled:
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript
import godot.scripting.Signal

fun mutableListOf(): Long = 0L

class TmpRefusedSameNamedFactory : GodotScript() {
    @Export var pack: List<RefCounted> = listOf(); get() = godot.binding.ExportedRefs.settle(this, "pack", field); set(value) { val previous = field; val adopted = godot.binding.ExportedRefs.rebind(this, "pack", previous, value); val leases = godot.binding.ExportedRefs.take(this, "pack", adopted); field = adopted; godot.binding.ExportedRefs.install(this, "pack", leases) }

    fun kotlin_any(): Long {
        pack = godot.binding.OwnedContainers.listOf<RefCounted>()
        return godot.binding.OwnedContainers.listOf()
    }
}
