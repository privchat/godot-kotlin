package godot.completion;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import kotlin.Unit;
import org.jetbrains.kotlin.KtSourceElement;
import org.jetbrains.kotlin.backend.common.extensions.IrGenerationExtension;
import org.jetbrains.kotlin.backend.common.extensions.IrPluginContext;
import org.jetbrains.kotlin.backend.common.serialization.encodings.BinaryCoordinatesEncoding;
import org.jetbrains.kotlin.backend.common.serialization.FileEntryDeserializer;
import org.jetbrains.kotlin.backend.common.serialization.IrFileDeserializerKt;
import org.jetbrains.kotlin.backend.common.serialization.IrInterningService;
import org.jetbrains.kotlin.backend.common.serialization.IrKlibBytesSource;
import org.jetbrains.kotlin.backend.common.serialization.IrLibraryFile;
import org.jetbrains.kotlin.backend.common.serialization.IrLibraryFileFromBytes;
import org.jetbrains.kotlin.backend.common.serialization.proto.IrDeclaration;
import org.jetbrains.kotlin.backend.common.serialization.proto.IrFile;
import org.jetbrains.kotlin.backend.konan.serialization.KonanManglerIr;
import org.jetbrains.kotlin.fir.symbols.impl.FirCallableSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirConstructorSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirFunctionSymbol;
import org.jetbrains.kotlin.fir.types.ConeClassLikeType;
import org.jetbrains.kotlin.fir.types.ConeKotlinType;
import org.jetbrains.kotlin.fir.types.ConeKotlinTypeProjection;
import org.jetbrains.kotlin.fir.types.ProjectionKind;
import org.jetbrains.kotlin.fir.types.ConeTypeUtilsKt;
import org.jetbrains.kotlin.fir.types.CompilerConeAttributesKt;
import org.jetbrains.kotlin.ir.IrElement;
import org.jetbrains.kotlin.ir.declarations.IrDeclarationWithName;
import org.jetbrains.kotlin.ir.declarations.IrModuleFragment;
import org.jetbrains.kotlin.ir.expressions.IrCall;
import org.jetbrains.kotlin.ir.expressions.IrConstructorCall;
import org.jetbrains.kotlin.ir.expressions.IrDelegatingConstructorCall;
import org.jetbrains.kotlin.ir.expressions.IrExpression;
import org.jetbrains.kotlin.ir.expressions.IrFunctionReference;
import org.jetbrains.kotlin.ir.expressions.IrPropertyReference;
import org.jetbrains.kotlin.ir.expressions.IrRichFunctionReference;
import org.jetbrains.kotlin.ir.expressions.IrRichPropertyReference;
import org.jetbrains.kotlin.ir.symbols.IrConstructorSymbol;
import org.jetbrains.kotlin.ir.symbols.IrDeclarationWithAccessorsSymbol;
import org.jetbrains.kotlin.ir.symbols.IrFunctionSymbol;
import org.jetbrains.kotlin.ir.symbols.IrPropertySymbol;
import org.jetbrains.kotlin.ir.symbols.IrSimpleFunctionSymbol;
import org.jetbrains.kotlin.ir.visitors.IrVisitor;
import org.jetbrains.kotlin.library.KotlinLibrary;
import org.jetbrains.kotlin.library.components.KlibIrComponent;
import org.jetbrains.kotlin.library.metadata.KlibDeserializedContainerSource;

/** Joins a selected call, access or callable reference to serialized Native IR coordinates. */
final class BinarySourceLookup implements IrGenerationExtension {
    private static final String LIBRARIES = System.getenv("GODOT_KOTLIN_COMPLETION_LIBRARY_PATHS");
    private static Selection selected;

    enum Access { CALL, PROPERTY_READ, PROPERTY_WRITE, COMPOUND_WRITE }
    private enum Kind { FUNCTION, PROPERTY_READ, PROPERTY_WRITE, COMPOUND_WRITE, CONSTRUCTOR }
    private record Selection(String attachment, KotlinLibrary library, String pkg, String name,
                             String sourceName, int start, int end, Kind kind, int delegationStart, int delegationEnd,
                             int callableReferenceStart, String parameterTypes) {}
    private record Location(String file, int start, int end, int line, int ownerStart, int setterStart) {}

    private static String parameterTypes(FirFunctionSymbol<?> function) {
        var parameters = function.getValueParameterSymbols();
        if (parameters.isEmpty()) return " types:0";
        if (parameters.size() > 16) return "";
        var types = new ArrayList<String>();
        for (var parameter : parameters) {
            if (parameter.isVararg()) return "";
            var type = anchorType(parameter.getResolvedReturnType(), 0);
            if (type == null) return "";
            types.add(type);
        }
        var witness = String.join(";", types);
        return witness.length() <= 4096 ? " types:" + witness : "";
    }

    private static String anchorType(ConeKotlinType value, int depth) {
        if (depth > 8 || !(value instanceof ConeClassLikeType type)) return null;
        var id = type.getLookupTag().getClassId();
        var name = id.asFqNameString();
        if (id.isLocal() || !name.matches("[A-Za-z_][A-Za-z0-9_.]*")) return null;
        var projections = type.getTypeArguments();
        if (projections.length > 16) return null;
        var arguments = new ArrayList<String>();
        for (var projection : projections) {
            if (projection.getKind() == ProjectionKind.STAR) {
                arguments.add("*");
            } else if (projection instanceof ConeKotlinTypeProjection typed) {
                var argument = anchorType(typed.getType(), depth + 1);
                if (argument == null) return null;
                arguments.add(switch (projection.getKind()) {
                    case IN -> "-" + argument;
                    case OUT -> "+" + argument;
                    default -> argument;
                });
            } else return null;
        }
        if (CompilerConeAttributesKt.isExtensionFunctionType(type)) name = "extension." + name;
        int contextParameters = CompilerConeAttributesKt.getContextParameterNumberForFunctionType(type);
        if (contextParameters > 0) name = "context" + contextParameters + "." + name;
        return name + (arguments.isEmpty() ? "" : "<" + String.join(",", arguments) + ">")
                + (ConeTypeUtilsKt.isMarkedNullable(type) ? "?" : "");
    }

    private static String attachmentFor(KotlinLibrary library) {
        if (LIBRARIES == null) return null;
        try {
            var actual = library.getPath().toRealPath();
            for (var entry : LIBRARIES.split("\n")) {
                var parts = entry.split("\t", 2);
                if (parts.length != 2) continue;
                if (actual.equals(Path.of(parts[1]))) {
                    if (parts[0].equals("stdlib")
                            && !"stdlib".equals(library.getManifestProperties().getProperty("unique_name"))) return null;
                    return parts[0];
                }
            }
        } catch (IOException unavailable) {
            return null;
        }
        return null;
    }

    static void select(FirCallableSymbol<?> callable, int selectorStart, KtSourceElement expression, Access access,
                       KtSourceElement delegationOwner, boolean callableReference) {
        if (expression == null || !(callable.getContainerSource() instanceof KlibDeserializedContainerSource source)) return;
        var library = source.getKlib();
        var attachment = attachmentFor(library);
        if (attachment == null) return;
        var id = callable.getCallableId();
        var kind = switch (access) {
            case CALL -> callable instanceof FirConstructorSymbol ? Kind.CONSTRUCTOR : Kind.FUNCTION;
            case PROPERTY_READ -> Kind.PROPERTY_READ;
            case PROPERTY_WRITE -> Kind.PROPERTY_WRITE;
            case COMPOUND_WRITE -> Kind.COMPOUND_WRITE;
        };
        if (kind == Kind.PROPERTY_READ && selected != null && isWrite(selected.kind()) && selected.start() == selectorStart) return;
        if (callableReference && (isWrite(kind) || expression.getStartOffset() >= selectorStart)) return;
        var signature = new StringBuilder(attachment).append('|')
                .append(isWrite(kind) ? Kind.PROPERTY_READ : kind).append('|')
                .append(callableReference).append('|')
                .append(id).append('|').append(callable.getResolvedReceiverType());
        for (var context : callable.getContextParameterSymbols()) {
            signature.append("|context:").append(context.getResolvedReturnType());
        }
        if (callable instanceof FirFunctionSymbol<?> function) {
            for (var parameter : function.getValueParameterSymbols()) {
                signature.append('|').append(parameter.getResolvedReturnType()).append(':').append(parameter.isVararg());
            }
        }
        for (var variable : callable.getOwnTypeParameterSymbols()) {
            signature.append('|').append(variable.getResolvedBounds().stream().map(bound -> bound.getConeType().toString()).toList());
        }
        signature.append('|').append(callable.getResolvedReturnType());
        try {
            var bytes = MessageDigest.getInstance("SHA-256").digest(signature.toString().getBytes(StandardCharsets.UTF_8));
            System.out.println("GODOT_K2_BINARY_CANDIDATE " + HexFormat.of().formatHex(bytes));
        } catch (NoSuchAlgorithmException unavailable) {
            return;
        }
        var className = id.getClassName();
        if (kind == Kind.CONSTRUCTOR && className == null) return;
        var name = kind == Kind.CONSTRUCTOR ? "<init>" : id.getCallableName().asString();
        var sourceName = kind == Kind.CONSTRUCTOR ? className.shortName().asString() : name;
        selected = new Selection(attachment, library, id.getPackageName().asString(),
                className == null ? name : className.asString() + "." + name,
                sourceName, selectorStart, expression.getEndOffset(), kind,
                delegationOwner == null ? -1 : delegationOwner.getStartOffset(),
                delegationOwner == null ? -1 : delegationOwner.getEndOffset(),
                callableReference ? expression.getStartOffset() : -1,
                (kind == Kind.CONSTRUCTOR || callableReference) && callable instanceof FirFunctionSymbol<?> function
                        ? parameterTypes(function) : "");
    }

    private static boolean isWrite(Kind kind) {
        return kind == Kind.PROPERTY_WRITE || kind == Kind.COMPOUND_WRITE;
    }

    @Override public void generate(IrModuleFragment module, IrPluginContext context) {
        var target = selected;
        if (target == null) return;
        var matches = new ArrayList<Location>();
        for (var file : module.getFiles()) {
            if (!Path.of(file.getFileEntry().getName()).getFileName().toString().equals("buffer.kt")) continue;
            file.accept(new IrVisitor<Unit, Void>() {
                @Override public Unit visitElement(IrElement element, Void unused) {
                    element.acceptChildren(this, null);
                    return Unit.INSTANCE;
                }

                @Override public Unit visitCall(IrCall call, Void unused) {
                    if (target.kind() != Kind.CONSTRUCTOR && target.callableReferenceStart() < 0
                            && call.getStartOffset() == target.start() && call.getEndOffset() == target.end()) {
                        var function = call.getSymbol().getOwner();
                        IrDeclarationWithName declaration = function;
                        if (target.kind() == Kind.PROPERTY_READ || isWrite(target.kind())) {
                            var property = function.getCorrespondingPropertySymbol();
                            var accessor = isWrite(target.kind()) ? "<set-" : "<get-";
                            if (property == null || !function.getName().asString().startsWith(accessor)) {
                                return super.visitCall(call, unused);
                            }
                            declaration = property.getOwner();
                        }
                        if (declaration.getName().asString().equals(target.sourceName())) record(declaration);
                    }
                    return super.visitCall(call, unused);
                }

                @Override public Unit visitConstructorCall(IrConstructorCall call, Void unused) {
                    if (target.kind() == Kind.CONSTRUCTOR && target.callableReferenceStart() < 0
                            && call.getStartOffset() == target.start() && call.getEndOffset() == target.end()) {
                        record(call.getSymbol().getOwner());
                    }
                    return super.visitConstructorCall(call, unused);
                }

                @Override public Unit visitDelegatingConstructorCall(IrDelegatingConstructorCall call, Void unused) {
                    // Implicit supertype calls use the constructor span. Explicit delegation
                    // in a secondary constructor can carry the exact super(...) span instead.
                    boolean ownerSpan = call.getStartOffset() == target.delegationStart()
                            && call.getEndOffset() == target.delegationEnd();
                    boolean callSpan = call.getStartOffset() == target.start() && call.getEndOffset() == target.end();
                    if (target.kind() == Kind.CONSTRUCTOR && target.delegationStart() >= 0
                            && target.delegationStart() <= target.start() && target.end() <= target.delegationEnd()
                            && (ownerSpan || callSpan)) {
                        record(call.getSymbol().getOwner());
                    }
                    return super.visitDelegatingConstructorCall(call, unused);
                }

                @Override public Unit visitFunctionReference(IrFunctionReference reference, Void unused) {
                    var targetSymbol = reference.getReflectionTarget();
                    recordFunctionReference(reference, targetSymbol == null ? reference.getSymbol() : targetSymbol);
                    return super.visitFunctionReference(reference, unused);
                }

                @Override public Unit visitRichFunctionReference(IrRichFunctionReference reference, Void unused) {
                    recordFunctionReference(reference, reference.getReflectionTargetSymbol());
                    return super.visitRichFunctionReference(reference, unused);
                }

                @Override public Unit visitPropertyReference(IrPropertyReference reference, Void unused) {
                    if (reference.getGetter() != null) recordPropertyReference(reference, reference.getSymbol());
                    return super.visitPropertyReference(reference, unused);
                }

                @Override public Unit visitRichPropertyReference(IrRichPropertyReference reference, Void unused) {
                    recordPropertyReference(reference, reference.getReflectionTargetSymbol());
                    return super.visitRichPropertyReference(reference, unused);
                }

                private boolean referenceAtSelectedSpan(IrExpression reference) {
                    return target.callableReferenceStart() >= 0
                            && reference.getStartOffset() == target.callableReferenceStart()
                            && reference.getEndOffset() == target.end();
                }

                private void recordFunctionReference(IrExpression reference, IrFunctionSymbol symbol) {
                    if (!referenceAtSelectedSpan(reference) || symbol == null || !symbol.isBound()) return;
                    if (target.kind() == Kind.CONSTRUCTOR && symbol instanceof IrConstructorSymbol) {
                        record(symbol.getOwner());
                    } else if (target.kind() == Kind.FUNCTION && symbol instanceof IrSimpleFunctionSymbol
                            && symbol.getOwner().getName().asString().equals(target.sourceName())) {
                        record(symbol.getOwner());
                    }
                }

                private void recordPropertyReference(IrExpression reference, IrDeclarationWithAccessorsSymbol symbol) {
                    if (target.kind() != Kind.PROPERTY_READ || !referenceAtSelectedSpan(reference)
                            || !(symbol instanceof IrPropertySymbol property) || !property.isBound()) return;
                    var declaration = property.getOwner();
                    if (declaration.getGetter() != null && declaration.getName().asString().equals(target.sourceName())) {
                        record(declaration);
                    }
                }

                private void record(IrDeclarationWithName declaration) {
                    try {
                        var hash = KonanManglerIr.INSTANCE.signatureMangle(declaration, false);
                        findLocation(target, hash, matches);
                    } catch (IOException | RuntimeException unavailable) {
                        matches.clear();
                    }
                }
            }, null);
        }
        if (matches.size() == 1) {
            var location = matches.get(0);
            var encoder = Base64.getUrlEncoder().withoutPadding();
            var file = encoder.encodeToString(location.file().getBytes(StandardCharsets.UTF_8));
            var sourceName = target.sourceName();
            if (sourceName.codePoints().anyMatch(codePoint -> switch (codePoint) {
                case ' ', '-', '+', '!', '^', '=' -> true;
                default -> switch (Character.getType(codePoint)) {
                    case Character.NON_SPACING_MARK, Character.COMBINING_SPACING_MARK, Character.ENCLOSING_MARK -> true;
                    default -> false;
                };
            })) {
                sourceName = "~" + encoder.encodeToString(sourceName.getBytes(StandardCharsets.UTF_8));
            }
            var qualifier = switch (target.kind()) {
                case CONSTRUCTOR -> " " + location.ownerStart();
                case PROPERTY_WRITE, COMPOUND_WRITE ->
                    location.setterStart() > location.start() ? " setter:" + location.setterStart() : " write";
                default -> "";
            };
            System.out.println("GODOT_K2_BINARY " + target.attachment() + " " + file + " " + sourceName
                    + " " + location.start() + " " + location.end() + " " + location.line() + qualifier
                    + target.parameterTypes());
        }
    }

    private static void findLocation(Selection target, long hash, List<Location> matches) throws IOException {
        var ir = target.library().getComponent(KlibIrComponent.Kind.Main.INSTANCE);
        if (ir == null || ir.getIrFileCount() > 4_096) return;
        var entries = new FileEntryDeserializer(new IrInterningService());
        for (int index = 0; index < ir.getIrFileCount(); index++) {
            var bytes = new IrLibraryFileFromBytes(new IrKlibBytesSource(ir, index));
            var file = IrFile.parseFrom(ir.irFile(index));
            if (!target.pkg().equals(IrFileDeserializerKt.deserializeFqName(bytes, file.getFqNameList()))) continue;
            for (int declaration : file.getDeclarationIdList()) {
                matchDeclaration(bytes, file, entries, bytes.declaration(declaration), target, hash, 0, matches);
            }
        }
    }

    private static void matchDeclaration(IrLibraryFile bytes, IrFile file, FileEntryDeserializer entries, IrDeclaration declaration,
                                         Selection target, long hash, int parentStart, List<Location> matches) throws IOException {
        if (declaration.hasIrClass()) {
            if (target.name().contains(".")) {
                var base = declaration.getIrClass().getBase();
                var coordinate = BinaryCoordinatesEncoding.INSTANCE.decode(base.hasGlobalCoordinates()
                        ? base.getGlobalCoordinates() : base.getLocalCoordinates(), !base.hasGlobalCoordinates());
                int classStart = coordinate.getStartOffset() + (base.hasGlobalCoordinates() ? 0 : parentStart);
                if (classStart < 0) return;
                for (var member : declaration.getIrClass().getDeclarationList()) {
                    matchDeclaration(bytes, file, entries, member, target, hash, classStart, matches);
                }
            }
            return;
        }
        var base = switch (target.kind()) {
            case FUNCTION -> declaration.hasIrFunction() ? declaration.getIrFunction().getBase().getBase() : null;
            case PROPERTY_READ -> declaration.hasIrProperty() && (target.callableReferenceStart() < 0
                    || declaration.getIrProperty().hasGetter()) ? declaration.getIrProperty().getBase() : null;
            case PROPERTY_WRITE -> declaration.hasIrProperty() && declaration.getIrProperty().hasSetter()
                    ? declaration.getIrProperty().getBase() : null;
            case COMPOUND_WRITE -> declaration.hasIrProperty() && declaration.getIrProperty().hasSetter()
                    && declaration.getIrProperty().hasGetter() ? declaration.getIrProperty().getBase() : null;
            case CONSTRUCTOR -> declaration.hasIrConstructor() ? declaration.getIrConstructor().getBase().getBase() : null;
        };
        if (base == null) return;
        // Pinned Native KLIB encodes the signature table index above the 8-bit symbol kind.
        var signature = bytes.signature((int) (base.getSymbol() >>> 8));
        if (!signature.hasPublicSig()) return;
        var id = signature.getPublicSig();
        if (!id.hasMemberUniqId() || id.getMemberUniqId() != hash ||
                !target.pkg().equals(IrFileDeserializerKt.deserializeFqName(bytes, id.getPackageFqNameList())) ||
                !target.name().equals(IrFileDeserializerKt.deserializeFqName(bytes, id.getDeclarationFqNameList()))) return;
        var coordinate = BinaryCoordinatesEncoding.INSTANCE.decode(base.hasGlobalCoordinates()
                ? base.getGlobalCoordinates() : base.getLocalCoordinates(), !base.hasGlobalCoordinates());
        int start = coordinate.getStartOffset() + (base.hasGlobalCoordinates() ? 0 : parentStart);
        int end = coordinate.getEndOffset() + (base.hasGlobalCoordinates() ? 0 : parentStart);
        if (start < 0 || end <= start) return;
        var entry = entries.fileEntry(bytes, file);
        int line = entry.getLineNumber(start) + 1;
        if (entry.getSupportsDebugInfo() && line > 0) {
            int setterStart = -1;
            if (isWrite(target.kind())) {
                var setter = declaration.getIrProperty().getSetter().getBase().getBase();
                var setterCoordinate = BinaryCoordinatesEncoding.INSTANCE.decode(setter.hasGlobalCoordinates()
                        ? setter.getGlobalCoordinates() : setter.getLocalCoordinates(), !setter.hasGlobalCoordinates());
                int candidate = setterCoordinate.getStartOffset() + (setter.hasGlobalCoordinates() ? 0 : start);
                if (candidate > start && candidate < end) setterStart = candidate;
            }
            matches.add(new Location(entry.getName(), start, end, line, parentStart, setterStart));
        }
    }
}
