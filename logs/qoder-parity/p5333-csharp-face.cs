// P5-333 — measure the C# generated face of the input family from the SHIPPED GodotSharp.dll metadata, offline.
// The .NET bindings are generated at editor build time and are not checked in, so the generator source alone is a
// document inference. This reads the actual ECMA-335 tables of the assembly the locked mono editor ships and writes
// JSON that logs/qoder-parity/p5333-csharp-face.py compares against the pinned dump and the emitted Kotlin bytes.
//
// Repro (no engine, no NuGet, no project build):
//   /usr/local/share/dotnet/dotnet run /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5333-csharp-face.cs -- \
//     /Users/brian/projects/MMORPG/godot-kotlin-csharp-work/editor/Godot_mono.app/Contents/Resources/GodotSharp/Api/Release/GodotSharp.dll \
//     /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5333-csharp-face.json
#:property JsonSerializerIsReflectionEnabledByDefault=true
#nullable enable
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text.Json;

string dll = args[0];
string outPath = args[1];

// The 19 input classes, the two virtual owners, and the eight enums the input cells reach.
string[] family =
{
    "Input", "InputMap", "InputEvent", "InputEventAction", "InputEventFromWindow", "InputEventGesture",
    "InputEventJoypadButton", "InputEventJoypadMotion", "InputEventKey", "InputEventMIDI",
    "InputEventMagnifyGesture", "InputEventMouse", "InputEventMouseButton", "InputEventMouseMotion",
    "InputEventPanGesture", "InputEventScreenDrag", "InputEventScreenTouch", "InputEventShortcut",
    "InputEventWithModifiers",
};
string[] enumNames = { "Key", "KeyLocation", "KeyModifierMask", "MouseButton", "MouseButtonMask", "JoyButton", "JoyAxis", "MIDIMessage", "MouseMode", "CursorShape" };
// Node and Control carry hundreds of members; only the input virtuals and the processing predicates are measured.
string[] nodeControlMembers =
{
    "_Input", "_UnhandledInput", "_UnhandledKeyInput", "_ShortcutInput", "_GuiInput",
    "IsProcessingInput", "IsProcessingUnhandledInput", "IsProcessingUnhandledKeyInput", "IsProcessingShortcutInput",
    "SetProcessInput", "SetProcessUnhandledInput", "SetProcessUnhandledKeyInput", "SetProcessShortcutInput",
};

using var fs = File.OpenRead(dll);
using var pe = new PEReader(fs);
MetadataReader md = pe.GetMetadataReader();
var provider = new Provider(md);

string TypeName(TypeDefinitionHandle h)
{
    TypeDefinition td = md.GetTypeDefinition(h);
    string name = md.GetString(td.Name);
    int tick = name.IndexOf('`');
    if (tick >= 0) name = name.Substring(0, tick);
    TypeDefinitionHandle parent = td.GetDeclaringType();
    if (!parent.IsNil) return TypeName(parent) + "." + name;
    string ns = md.GetString(td.Namespace);
    return ns.Length == 0 ? name : ns + "." + name;
}

string RefName(TypeReferenceHandle h)
{
    TypeReference tr = md.GetTypeReference(h);
    string name = md.GetString(tr.Name);
    int tick = name.IndexOf('`');
    if (tick >= 0) name = name.Substring(0, tick);
    EntityHandle scope = tr.ResolutionScope;
    if (scope.Kind == HandleKind.TypeReference) return RefName((TypeReferenceHandle)scope) + "." + name;
    if (scope.Kind == HandleKind.ModuleReference) return name;
    string ns = md.GetString(tr.Namespace);
    return ns.Length == 0 ? name : ns + "." + name;
}

string BaseType(TypeDefinition td)
{
    EntityHandle b = td.BaseType;
    if (b.IsNil) return "";
    if (b.Kind == HandleKind.TypeDefinition) return TypeName((TypeDefinitionHandle)b);
    if (b.Kind == HandleKind.TypeReference) return RefName((TypeReferenceHandle)b);
    return provider.GetTypeFromSpecification(md, null, (TypeSpecificationHandle)b, 0);
}

bool HasFlags(TypeDefinition td)
{
    foreach (CustomAttributeHandle ah in td.GetCustomAttributes())
    {
        CustomAttribute a = md.GetCustomAttribute(ah);
        string ctorOwner = "";
        if (a.Constructor.Kind == HandleKind.MethodDefinition)
            ctorOwner = TypeName(md.GetMethodDefinition((MethodDefinitionHandle)a.Constructor).GetDeclaringType());
        else if (a.Constructor.Kind == HandleKind.MemberReference)
        {
            MemberReference mr = md.GetMemberReference((MemberReferenceHandle)a.Constructor);
            if (mr.Parent.Kind == HandleKind.TypeReference) ctorOwner = RefName((TypeReferenceHandle)mr.Parent);
        }
        if (ctorOwner == "System.FlagsAttribute") return true;
    }
    return false;
}

object[] Constants(TypeDefinition td)
{
    var rows = new List<object>();
    foreach (FieldDefinitionHandle fh in td.GetFields())
    {
        FieldDefinition fd = md.GetFieldDefinition(fh);
        string name = md.GetString(fd.Name);
        if (name == "value__") continue;
        ConstantHandle ch = fd.GetDefaultValue();
        if (ch.IsNil) throw new InvalidOperationException("enum field without a constant: " + name);
        Constant c = md.GetConstant(ch);
        BlobReader br = md.GetBlobReader(c.Value);
        long value = c.TypeCode switch
        {
            ConstantTypeCode.Int64 => br.ReadInt64(),
            ConstantTypeCode.UInt64 => (long)br.ReadUInt64(),
            ConstantTypeCode.Int32 => br.ReadInt32(),
            ConstantTypeCode.UInt32 => br.ReadUInt32(),
            ConstantTypeCode.Int16 => br.ReadInt16(),
            ConstantTypeCode.UInt16 => br.ReadUInt16(),
            ConstantTypeCode.Byte => br.ReadByte(),
            ConstantTypeCode.SByte => br.ReadSByte(),
            _ => throw new InvalidOperationException("unexpected enum constant type " + c.TypeCode),
        };
        rows.Add(new { name, value, literal = (fd.Attributes & FieldAttributes.Literal) != 0 });
    }
    return rows.ToArray();
}

object Method(MethodDefinitionHandle h)
{
    MethodDefinition m = md.GetMethodDefinition(h);
    MethodSignature<string> sig = m.DecodeSignature(provider, null);
    var ps = new List<object>();
    foreach (ParameterHandle ph in m.GetParameters())
    {
        Parameter p = md.GetParameter(ph);
        if (p.SequenceNumber == 0) continue;
        int i = p.SequenceNumber - 1;
        ps.Add(new
        {
            name = md.GetString(p.Name),
            type = i < sig.ParameterTypes.Length ? sig.ParameterTypes[i] : "?",
            optional = (p.Attributes & ParameterAttributes.Optional) != 0,
            hasDefault = !p.GetDefaultValue().IsNil,
        });
    }
    return new
    {
        name = md.GetString(m.Name),
        @static = (m.Attributes & MethodAttributes.Static) != 0,
        @virtual = (m.Attributes & MethodAttributes.Virtual) != 0,
        @public = (m.Attributes & MethodAttributes.MemberAccessMask) == MethodAttributes.Public,
        @abstract = (m.Attributes & MethodAttributes.Abstract) != 0,
        returnType = sig.ReturnType,
        genericParameters = sig.GenericParameterCount,
        parameters = ps.ToArray(),
    };
}

object Property(PropertyDefinitionHandle h)
{
    PropertyDefinition p = md.GetPropertyDefinition(h);
    var sig = p.DecodeSignature(provider, null);
    PropertyAccessors accessors = p.GetAccessors();
    string getter = "", setter = "";
    bool isStatic = false;
    if (!accessors.Getter.IsNil)
    {
        MethodDefinition a = md.GetMethodDefinition(accessors.Getter);
        getter = md.GetString(a.Name);
        isStatic = (a.Attributes & MethodAttributes.Static) != 0;
    }
    if (!accessors.Setter.IsNil) setter = md.GetString(md.GetMethodDefinition(accessors.Setter).Name);
    return new { name = md.GetString(p.Name), type = sig.ReturnType, @static = isStatic, getter, setter };
}

object Class(TypeDefinitionHandle h, string[] only, string requested)
{
    TypeDefinition td = md.GetTypeDefinition(h);
    var methods = new List<object>();
    foreach (MethodDefinitionHandle mh in td.GetMethods())
    {
        string n = md.GetString(md.GetMethodDefinition(mh).Name);
        if (n == ".ctor" || n == ".cctor") continue;
        if (only != null && !only.Contains(n)) continue;
        methods.Add(Method(mh));
    }
    var ctors = new List<object>();
    foreach (MethodDefinitionHandle mh in td.GetMethods())
    {
        MethodDefinition m = md.GetMethodDefinition(mh);
        if (md.GetString(m.Name) != ".ctor") continue;
        MethodSignature<string> sig = m.DecodeSignature(provider, null);
        ctors.Add(new
        {
            @public = (m.Attributes & MethodAttributes.MemberAccessMask) == MethodAttributes.Public,
            @static = (m.Attributes & MethodAttributes.Static) != 0,
            parameterCount = sig.ParameterTypes.Length,
            parameters = sig.ParameterTypes.ToArray(),
        });
    }
    var props = new List<object>();
    foreach (PropertyDefinitionHandle ph in td.GetProperties()) props.Add(Property(ph));
    bool isStatic = (td.Attributes & TypeAttributes.Abstract) != 0 && (td.Attributes & TypeAttributes.Sealed) != 0;
    return new
    {
        requested,
        name = md.GetString(td.Name),
        renamed = md.GetString(td.Name) != requested,
        qualified = TypeName(h),
        @static = isStatic,
        @abstract = (td.Attributes & TypeAttributes.Abstract) != 0,
        sealed_ = (td.Attributes & TypeAttributes.Sealed) != 0,
        @interface = (td.Attributes & TypeAttributes.Interface) != 0,
        baseType = BaseType(td),
        methodCount = td.GetMethods().Count,
        propertyCount = td.GetProperties().Count,
        methods = methods.ToArray(),
        properties = props.ToArray(),
        ctors = ctors.ToArray(),
    };
}

var byName = new Dictionary<string, List<TypeDefinitionHandle>>();
foreach (TypeDefinitionHandle h in md.TypeDefinitions)
{
    string n = md.GetString(md.GetTypeDefinition(h).Name);
    if (!byName.TryGetValue(n, out List<TypeDefinitionHandle>? list)) byName[n] = list = new List<TypeDefinitionHandle>();
    list.Add(h);
}

TypeDefinitionHandle Find(string name, string? declaring)
{
    List<TypeDefinitionHandle> hits = byName[name];
    foreach (TypeDefinitionHandle h in hits)
    {
        TypeDefinition td = md.GetTypeDefinition(h);
        string parent = td.GetDeclaringType().IsNil ? "" : md.GetString(md.GetTypeDefinition(td.GetDeclaringType()).Name);
        if (parent == (declaring ?? "")) return h;
    }
    throw new InvalidOperationException($"type not found: {declaring}.{name}");
}

// The C# proxy name is pascal_to_pascal_case(engine name) (naming_utils.cpp:145-190), which lowercases an acronym
// longer than two letters: InputEventMIDI -> InputEventMidi. The measured name is discovered, never assumed.
TypeDefinitionHandle FindRenamed(string name, out string measured)
{
    if (byName.ContainsKey(name)) { measured = name; return Find(name, null); }
    var candidates = byName.Where(kv => string.Equals(kv.Key, name, StringComparison.OrdinalIgnoreCase)).ToList();
    if (candidates.Count != 1) throw new InvalidOperationException($"no unique case-insensitive match for {name}: {candidates.Count}");
    measured = candidates[0].Key;
    return Find(measured, null);
}

var enums = new List<object>();
foreach (string n in enumNames)
{
    // A class-nested enum keeps its name UNLESS it collides with a PascalCase property/method/signal of that
    // class, in which case the generator appends "Enum" (bindings_generator.cpp:4351-4357). Input.MouseMode
    // collides with the MouseMode property, so the measured type is Input.MouseModeEnum. A GLOBAL enum can also
    // be renamed by pascal_to_pascal_case (naming_utils.cpp:145-190), which lowercases an acronym longer than
    // two letters. Both are discovered here, never assumed, and reported as two separate facts.
    string? declaring = n == "MouseMode" || n == "CursorShape" ? "Input" : null;
    string found = n;
    bool suffix = false;
    TypeDefinitionHandle h;
    if (declaring != null)
    {
        var nested = byName.TryGetValue(n, out List<TypeDefinitionHandle>? direct)
            ? direct.Where(x => !md.GetTypeDefinition(x).GetDeclaringType().IsNil &&
                                md.GetString(md.GetTypeDefinition(md.GetTypeDefinition(x).GetDeclaringType()).Name) == declaring).ToList()
            : new List<TypeDefinitionHandle>();
        if (nested.Count == 1) { h = nested[0]; }
        else if (byName.ContainsKey(n + "Enum")) { found = n + "Enum"; suffix = true; h = Find(found, declaring); }
        else throw new InvalidOperationException($"nested enum not found: {declaring}.{n}");
    }
    else if (byName.ContainsKey(n))
    {
        h = Find(n, null);
    }
    else
    {
        var candidates = byName.Where(kv => string.Equals(kv.Key, n, StringComparison.OrdinalIgnoreCase)).ToList();
        if (candidates.Count != 1) throw new InvalidOperationException($"no unique case-insensitive match for enum {n}: {candidates.Count}");
        found = candidates[0].Key;
        h = Find(found, null);
    }
    TypeDefinition td = md.GetTypeDefinition(h);
    FieldDefinition value = md.GetFieldDefinition(td.GetFields().First(f => md.GetString(md.GetFieldDefinition(f).Name) == "value__"));
    enums.Add(new
    {
        name = n,
        measuredName = found,
        suffixApplied = suffix,
        renamed = found != n && !suffix,
        qualified = TypeName(h),
        nested = declaring != null,
        underlying = value.DecodeSignature(provider, null),
        flags = HasFlags(td),
        constants = Constants(td),
    });
}

var classes = new List<object>();
foreach (string n in family) classes.Add(Class(FindRenamed(n, out string measured), null, n));
classes.Add(Class(Find("Node", null), nodeControlMembers, "Node"));
classes.Add(Class(Find("Control", null), nodeControlMembers, "Control"));

// Every declaration of the two class-nested enum names, so the comparator can see which one a property points at.
var related = new List<object>();
foreach (TypeDefinitionHandle h in md.TypeDefinitions)
{
    TypeDefinition td = md.GetTypeDefinition(h);
    string n = md.GetString(td.Name);
    if (n is not ("MouseMode" or "MouseModeEnum" or "CursorShape" or "CursorShapeEnum")) continue;
    bool isEnum = td.GetFields().Any(f => md.GetString(md.GetFieldDefinition(f).Name) == "value__");
    related.Add(new
    {
        qualified = TypeName(h),
        isEnum,
        @static = (td.Attributes & TypeAttributes.Abstract) != 0 && (td.Attributes & TypeAttributes.Sealed) != 0,
        constantCount = Constants(td).Length,
    });
}

byte[] bytes = File.ReadAllBytes(dll);
AssemblyDefinition ad = md.GetAssemblyDefinition();
var result = new
{
    assembly = new
    {
        path = Path.GetFullPath(dll),
        bytes = bytes.Length,
        sha256 = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant(),
        name = md.GetString(ad.Name),
        version = ad.Version.ToString(),
        mvid = md.GetGuid(md.GetModuleDefinition().Mvid).ToString(),
        typeDefinitions = md.TypeDefinitions.Count,
    },
    enums = enums.ToArray(),
    relatedEnumDeclarations = related.ToArray(),
    classes = classes.ToArray(),
};
File.WriteAllText(outPath, JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }) + "\n");
Console.WriteLine($"P5333_FACE_WROTE {outPath} enums={enums.Count} classes={classes.Count} related={related.Count}");

sealed class Provider(MetadataReader md) : ISignatureTypeProvider<string, object?>
{
    string Nested(TypeDefinitionHandle h)
    {
        TypeDefinition td = md.GetTypeDefinition(h);
        string name = md.GetString(td.Name);
        int tick = name.IndexOf('`');
        if (tick >= 0) name = name.Substring(0, tick);
        TypeDefinitionHandle parent = td.GetDeclaringType();
        if (!parent.IsNil) return Nested(parent) + "." + name;
        string ns = md.GetString(td.Namespace);
        return ns.Length == 0 ? name : ns + "." + name;
    }

    string Reference(TypeReferenceHandle h)
    {
        TypeReference tr = md.GetTypeReference(h);
        string name = md.GetString(tr.Name);
        int tick = name.IndexOf('`');
        if (tick >= 0) name = name.Substring(0, tick);
        EntityHandle scope = tr.ResolutionScope;
        if (scope.Kind == HandleKind.TypeReference) return Reference((TypeReferenceHandle)scope) + "." + name;
        string ns = md.GetString(tr.Namespace);
        return ns.Length == 0 ? name : ns + "." + name;
    }

    public string GetArrayType(string elementType, ArrayShape shape) => elementType + "[" + new string(',', shape.Rank - 1) + "]";
    public string GetByReferenceType(string elementType) => "ref " + elementType;
    public string GetFunctionPointerType(MethodSignature<string> signature) => "fnptr(" + signature.ReturnType + ")";
    public string GetGenericInstantiation(string genericType, ImmutableArray<string> typeArguments) => genericType + "<" + string.Join(", ", typeArguments) + ">";
    public string GetGenericMethodParameter(object? genericContext, int index) => "!!" + index;
    public string GetGenericTypeParameter(object? genericContext, int index) => "!" + index;
    public string GetModifiedType(string modifier, string unmodifiedType, bool isRequired) => unmodifiedType;
    public string GetPinnedType(string elementType) => elementType;
    public string GetPointerType(string elementType) => elementType + "*";
    public string GetPrimitiveType(PrimitiveTypeCode typeCode) => typeCode switch
    {
        PrimitiveTypeCode.Boolean => "bool",
        PrimitiveTypeCode.Byte => "byte",
        PrimitiveTypeCode.SByte => "sbyte",
        PrimitiveTypeCode.Char => "char",
        PrimitiveTypeCode.Int16 => "short",
        PrimitiveTypeCode.UInt16 => "ushort",
        PrimitiveTypeCode.Int32 => "int",
        PrimitiveTypeCode.UInt32 => "uint",
        PrimitiveTypeCode.Int64 => "long",
        PrimitiveTypeCode.UInt64 => "ulong",
        PrimitiveTypeCode.Single => "float",
        PrimitiveTypeCode.Double => "double",
        PrimitiveTypeCode.String => "string",
        PrimitiveTypeCode.Object => "object",
        PrimitiveTypeCode.Void => "void",
        PrimitiveTypeCode.IntPtr => "nint",
        PrimitiveTypeCode.UIntPtr => "nuint",
        PrimitiveTypeCode.TypedReference => "typedref",
        _ => typeCode.ToString(),
    };
    public string GetSZArrayType(string elementType) => elementType + "[]";
    public string GetTypeFromDefinition(MetadataReader reader, TypeDefinitionHandle handle, byte rawTypeKind) => Nested(handle);
    public string GetTypeFromReference(MetadataReader reader, TypeReferenceHandle handle, byte rawTypeKind) => Reference(handle);
    public string GetTypeFromSpecification(MetadataReader reader, object? genericContext, TypeSpecificationHandle handle, byte rawTypeKind)
        => reader.GetTypeSpecification(handle).DecodeSignature(this, genericContext);
}