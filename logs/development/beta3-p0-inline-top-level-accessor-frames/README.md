# Private inline top-level extension accessor debugger frames

Official Godot beta3 remote debugger acceptance uses private authored scalar getter and setter accessors for a nullable top-level script extension. The runtime checks receiver identity against the same active script. The setter stop exposes the argument and its local scalar. The getter returns to the existing caller and its local scope.

Foreign and null calls in the same trace run their original property body. The foreign call returns 40, the null call returns 19 and its setter records 16. A private inline accessor returning a script object preserves object identity. None of those control calls opens an accessor frame. Existing scalar member extension and non-inline top-level extension fixtures both pass. The same Kotlin fixture and Godot binary apply to both builds.
