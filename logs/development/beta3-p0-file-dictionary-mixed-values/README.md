# Mixed Dictionary snapshot values

The locked Godot beta3 arm64 Kotlin/Native and .NET builds compared the same saved records via FileAccess. Before the fix, Kotlin missed the direct, reordered, nested and array-contained dictionaries, and incorrectly matched their scalar NaN. The candidate agrees with C# on all seven assertions. The existing numeric and packed-array comparison is unchanged in the regression probe. Both drivers delete the fixture.

Dictionary ordering is irrelevant for comparison as a value. The inner lookup uses equivalent String and StringName keys and still checks value tags, packed array tags, and scalar NaN independently. Compound keys in the query use their serialized key wrappers. The recursive comparisons use the native snapshot nesting limit.
