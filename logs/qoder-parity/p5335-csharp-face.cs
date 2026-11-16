// P5-335 — measure the C# generated face of the physics family from the SHIPPED GodotSharp.dll metadata, offline.
// The .NET bindings are generated at editor build time and are not checked in, so the generator source alone is a
// document inference. This reads the actual ECMA-335 tables of the assembly the locked mono editor ships and writes
// JSON that logs/qoder-parity/p5335-inventory.py compares against the pinned dump and the emitted Kotlin bytes.
//
// Repro (no engine, no NuGet, no project build):
//   /usr/local/share/dotnet/dotnet run /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5335-csharp-face.cs -- \
//     /Users/brian/projects/MMORPG/godot-kotlin-csharp-work/editor/Godot_mono.app/Contents/Resources/GodotSharp/Api/Release/GodotSharp.dll \
//     /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5335-csharp-face.json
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

// The 29 physics-family classes: PhysicsBody2D/3D with every Node-derived subclass, the CollisionObject
// bases, KinematicCollision2D/3D, the per-body state types (incl. both Extension virtuals), PhysicsMaterial,
// RayCast/ShapeCast and the CollisionShape/Polygon nodes. GLTFPhysicsBody is NOT in this row's denominator
// (GLTF import family, not 1.6's signal/query/body face); the inventory records that.
string[] family =
{
    "AnimatableBody2D", "AnimatableBody3D", "Area2D", "Area3D", "CharacterBody2D", "CharacterBody3D",
    "CollisionObject2D", "CollisionObject3D", "CollisionPolygon2D", "CollisionPolygon3D",
    "CollisionShape2D", "CollisionShape3D", "KinematicCollision2D", "KinematicCollision3D",
    "PhysicsBody2D", "PhysicsBody3D", "PhysicsDirectBodyState2D", "PhysicsDirectBodyState2DExtension",
    "PhysicsDirectBodyState3D", "PhysicsDirectBodyState3DExtension", "PhysicsMaterial",
    "RayCast2D", "RayCast3D", "RigidBody2D", "RigidBody3D", "ShapeCast2D", "ShapeCast3D",
    "StaticBody2D", "StaticBody3D",
};
// Each enum is requested as (declaring class, engine enum name) so a bare name lookup would be unambiguous.
string[][] enumSpecs =
{
    new[] { "Area2D", "SpaceOverride" }, new[] { "Area3D", "SpaceOverride" },
    new[] { "CharacterBody2D", "MotionMode" }, new[] { "CharacterBody2D", "PlatformOnLeave" },
    new[] { "CharacterBody3D", "MotionMode" }, new[] { "CharacterBody3D", "PlatformOnLeave" },
    new[] { "CollisionObject2D", "DisableMode" }, new[] { "CollisionObject3D", "DisableMode" },
    new[] { "CollisionPolygon2D", "BuildMode" },
    new[] { "RigidBody2D", "CenterOfMassMode" }, new[] { "RigidBody2D", "CCDMode" },
    new[] { "RigidBody2D", "DampMode" }, new[] { "RigidBody2D", "FreezeMode" },
    new[] { "RigidBody3D", "CenterOfMassMode" }, new[] { "RigidBody3D", "DampMode" },
    new[] { "RigidBody3D", "FreezeMode" },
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
// longer than two letters. The measured name is discovered, never assumed.
TypeDefinitionHandle FindRenamed(string name, out string measured)
{
    if (byName.ContainsKey(name)) { measured = name; return Find(name, null); }
    var candidates = byName.Where(kv => string.Equals(kv.Key, name, StringComparison.OrdinalIgnoreCase)).ToList();
    if (candidates.Count != 1) throw new InvalidOperationException($"no unique case-insensitive match for {name}: {candidates.Count}");
    measured = candidates[0].Key;
    return Find(measured, null);
}

var enums = new List<object>();
foreach (string[] spec in enumSpecs)
{
    string declaring = spec[0], n = spec[1];
    bool global = declaring.Length == 0;
    // A class-nested enum keeps its name UNLESS it collides with a PascalCase property/method/signal of that
    // class, in which case the generator appends "Enum" (bindings_generator.cpp:4351-4357). Both outcomes are
    // discovered from the assembly here, never assumed.
    List<TypeDefinitionHandle> Nested(string name) =>
        byName.TryGetValue(name, out List<TypeDefinitionHandle>? direct)
            ? direct.Where(x => global
                ? md.GetTypeDefinition(x).GetDeclaringType().IsNil
                : (!md.GetTypeDefinition(x).GetDeclaringType().IsNil &&
                   md.GetString(md.GetTypeDefinition(md.GetTypeDefinition(x).GetDeclaringType()).Name) == declaring)).ToList()
            : new List<TypeDefinitionHandle>();
    // Third shape, measured not assumed: the bindings generator ALSO renames an enum whose PascalCase
    // conversion differs from the engine spelling (CCDMode -> CcdMode, no Enum suffix, because the class's
    // ccd_mode property becomes CcdMode in C# and THAT is the collision the BG table resolves). Each entry
    // here is proved against bindings_generator.cpp in p5335-inventory.py before it is trusted.
    Dictionary<string, string> enumRenames = new() { ["RigidBody2D.CCDMode"] = "CcdMode" };
    string found = n;
    bool suffix = false;
    TypeDefinitionHandle h;
    List<TypeDefinitionHandle> hits = Nested(n);
    if (hits.Count == 1) { h = hits[0]; }
    else
    {
        List<TypeDefinitionHandle> alt = Nested(n + "Enum");
        string rk = declaring + "." + n;
        string rn = enumRenames.TryGetValue(rk, out string? rv) ? rv : "";
        List<TypeDefinitionHandle> ren = rn.Length > 0 ? Nested(rn) : new List<TypeDefinitionHandle>();
        if (alt.Count != 1 && ren.Count != 1)
            throw new InvalidOperationException($"nested enum not found: {declaring}.{n} (direct={hits.Count} suffixed={alt.Count} renamed={ren.Count})");
        if (alt.Count == 1) { found = n + "Enum"; suffix = true; h = alt[0]; }
        else { found = rn; h = ren[0]; }
    }
    TypeDefinition td = md.GetTypeDefinition(h);
    FieldDefinition value = md.GetFieldDefinition(td.GetFields().First(f => md.GetString(md.GetFieldDefinition(f).Name) == "value__"));
    enums.Add(new
    {
        name = n,
        declaring,
        measuredName = found,
        suffixApplied = suffix,
        renamed = found != n && !suffix,
        qualified = TypeName(h),
        nested = !global,
        underlying = value.DecodeSignature(provider, null),
        flags = HasFlags(td),
        constants = Constants(td),
    });
}

var classes = new List<object>();
foreach (string n in family) classes.Add(Class(FindRenamed(n, out string measured), null, n));

// Every enum declaration whose simple name is one of the requested names, across ALL types (nested AND top-level),
// so the comparator can see each collision: a name shared by two classes, a name shadowed by a property, or a
// global enum that a class-nested enum of the same name does NOT replace.
var wanted = new HashSet<string>(enumSpecs.Select(x => x[1]));
var related = new List<object>();
foreach (TypeDefinitionHandle h in md.TypeDefinitions)
{
    TypeDefinition td = md.GetTypeDefinition(h);
    string n = md.GetString(td.Name);
    string bare = n.EndsWith("Enum") ? n.Substring(0, n.Length - 4) : n;
    if (!wanted.Contains(bare)) continue;
    bool isEnum = td.GetFields().Any(f => md.GetString(md.GetFieldDefinition(f).Name) == "value__");
    related.Add(new
    {
        qualified = TypeName(h),
        declaring = td.GetDeclaringType().IsNil ? "" : md.GetString(md.GetTypeDefinition(td.GetDeclaringType()).Name),
        isEnum,
        @static = (td.Attributes & TypeAttributes.Abstract) != 0 && (td.Attributes & TypeAttributes.Sealed) != 0,
        constantCount = isEnum ? Constants(td).Length : 0,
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
Console.WriteLine($"P5334_FACE_WROTE {outPath} enums={enums.Count} classes={classes.Count} related={related.Count}");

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