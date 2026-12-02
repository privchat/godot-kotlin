# Godot beta3 navigation through Kotlin interface delegation

Both sessions run symbol lookup through the official headless CodeEdit. The frozen baseline includes the verified R148 source-analysis patch. The two builds use the same native artifact, source fixture and lock file. The pinned engine parses the GDScript fixture before the paired tests.

The fixture uses two delegated interfaces. One delegate is a bounded factory expression and the second is a constructor parameter. Lookup checks the interfaces, constructor parameter, most-specific factory, generic forwarded overload, properties in an initializer and a method, current override, qualified interface super call, concrete receiver, and competing extension. Forwarded functions and properties resolve to the authored contract identified by the compiler. The probe also checks that ambiguous calls, an incompatible delegate, and physically omitted factories or extensions refuse. It compares the active source and both temporarily displaced files with their disk contents.

Run `python3 parity/editor_tooling.py --only kbudgetpsiinterfacedelegation`. The earlier property delegation suite uses `--only kbudgetpsidelegates`. The manifest records engine, native and compiler-helper hashes, exact exits and original output.
