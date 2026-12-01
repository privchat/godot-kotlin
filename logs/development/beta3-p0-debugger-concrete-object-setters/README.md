# Concrete engine object setter arguments

The probe uses the pinned official beta3 game and the native remote debugger receiver. It checks a generated LabelSettings wrapper with a live engine reference, after explicit release, and with a null argument. It checks a generated MainLoop wrapper through the engine singleton. The original build reaches the same authored locations and emits no rows for the two concrete wrapper types. The candidate reads borrowed object IDs and retains the original release behavior. Resource and PackedArray setter controls pass.

The original negative stops at the typed-row check. The first candidate emitted the correct rows. Its identity-check regular expression expected unsigned decimals, while Godot transmits a signed integer for the reference-counted ID. The final check accepts both signs and compares the exact value against the creation and release markers. The corrected check was rerun with the same candidate build.
