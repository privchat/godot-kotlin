package godot.completion;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.HashSet;
import java.util.regex.Pattern;
import kotlin.Unit;
import org.jetbrains.kotlin.KtSourceElement;
import org.jetbrains.kotlin.com.intellij.lang.LighterASTNode;
import org.jetbrains.kotlin.com.intellij.openapi.util.Ref;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.backend.common.extensions.IrGenerationExtension;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.descriptors.Visibilities;
import org.jetbrains.kotlin.diagnostics.DiagnosticReporter;
import org.jetbrains.kotlin.fir.FirSession;
import org.jetbrains.kotlin.fir.analysis.checkers.MppCheckerKind;
import org.jetbrains.kotlin.fir.analysis.checkers.context.CheckerContext;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.ExpressionCheckers;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.FirExpressionChecker;
import org.jetbrains.kotlin.fir.analysis.extensions.FirAdditionalCheckersExtension;
import org.jetbrains.kotlin.fir.declarations.FirResolvePhase;
import org.jetbrains.kotlin.fir.declarations.FirNamedFunction;
import org.jetbrains.kotlin.fir.expressions.FirBlock;
import org.jetbrains.kotlin.fir.expressions.FirFunctionCall;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrar;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrarAdapter;
import org.jetbrains.kotlin.fir.references.FirResolvedErrorReference;
import org.jetbrains.kotlin.fir.references.FirResolvedNamedReference;
import org.jetbrains.kotlin.fir.resolve.ScopeUtilsKt;
import org.jetbrains.kotlin.fir.resolve.providers.FirProviderKt;
import org.jetbrains.kotlin.fir.resolve.providers.FirSymbolProviderKt;
import org.jetbrains.kotlin.fir.scopes.FirDefaultImportsProviderHolderKt;
import org.jetbrains.kotlin.fir.resolve.substitution.ConeSubstitutorByMap;
import org.jetbrains.kotlin.fir.symbols.impl.FirCallableSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirNamedFunctionSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirPropertySymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirRegularClassSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirTypeParameterSymbol;
import org.jetbrains.kotlin.fir.types.ConeClassLikeType;
import org.jetbrains.kotlin.fir.types.ConeErrorType;
import org.jetbrains.kotlin.fir.types.ConeKotlinType;
import org.jetbrains.kotlin.fir.types.ConeTypeParameterType;
import org.jetbrains.kotlin.fir.types.ConeTypeUtilsKt;
import org.jetbrains.kotlin.fir.types.TypeComponentsKt;
import org.jetbrains.kotlin.lexer.KtTokens;
import org.jetbrains.kotlin.name.FqName;
import org.jetbrains.kotlin.name.Name;
import org.jetbrains.kotlin.types.AbstractTypeChecker;

/** Reads the explicit receiver resolved by K2, including its smart casts and expanded aliases. */
public final class CompletionRegistrar extends CompilerPluginRegistrar {
    private static final String MARKER = "__godot_kotlin_editor_receiver_42";
    private static final Pattern IDENTIFIER = Pattern.compile("[\\p{L}_][\\p{L}\\p{N}_]*");
    private static final Pattern BUFFER = Pattern.compile("(?:buffer|overlay-[0-7]|indexed-[0-9]{1,3})\\.kt");

    private static final String LOOKUP = System.getenv("GODOT_KOTLIN_COMPLETION_LOOKUP");

    @Override public String getPluginId() { return "godot.kotlin.editor-completion"; }

    @Override public boolean getSupportsK2() { return true; }

    @Override public void registerExtensions(ExtensionStorage extensions, CompilerConfiguration configuration) {
        if (LOOKUP != null) extensions.registerExtension(IrGenerationExtension.Companion, new BinarySourceLookup());
        extensions.registerExtension(FirExtensionRegistrarAdapter.Companion, new FirExtensionRegistrar() {
            @Override protected void configurePlugin(ExtensionRegistrarContext context) {
                context.plusAdditionalCheckersExtension((FirAdditionalCheckersExtension.Factory) Checkers::new);
            }
        });
    }

    private static final class Checkers extends FirAdditionalCheckersExtension {
        Checkers(FirSession session) { super(session); }

        @Override public ExpressionCheckers getExpressionCheckers() {
            return new ExpressionCheckers() {
                @Override public Set<FirExpressionChecker<FirFunctionCall>> getFunctionCallCheckers() {
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirFunctionCall call) {
                            if (LOOKUP != null) {
                                reportLookup(context, call);
                                return;
                            }
                            if (!call.getCalleeReference().getName().asString().equals(MARKER)) return;
                            var receiver = call.getExplicitReceiver();
                            if (receiver == null) return;
                            var type = receiver.getConeTypeOrNull();
                            if (type instanceof ConeClassLikeType klass && !(type instanceof ConeErrorType)) {
                                var id = klass.getLookupTag().getClassId();
                                if (!id.isLocal()) {
                                    boolean nullable = ConeTypeUtilsKt.isMarkedOrFlexiblyNullable(type);
                                    var file = FirProviderKt.getFirProvider(context.getSession()).getFirClassifierContainerFileIfAny(id);
                                    boolean sourceClass = file != null && file.getSourceFile() != null
                                            && BUFFER.matcher(file.getSourceFile().getName()).matches();
                                    System.out.println("GODOT_K2_RECEIVER " + id.asSingleFqName().asString() + " " + nullable + " " + sourceClass);
                                    reportMembers(context, klass);
                                    reportExtensions(context, klass, call.getSource());
                                }
                            }
                        }
                    });
                }
            };
        }
    }

    private static void reportLookup(CheckerContext context, FirFunctionCall call) {
        var file = context.getContainingFileSymbol().getFir().getSourceFile();
        if (file == null || !file.getName().equals("buffer.kt")) return;
        var reference = call.getCalleeReference();
        var source = reference.getSource();
        if (source == null || !LOOKUP.equals(source.getStartOffset() + ":" + source.getEndOffset())) return;
        if (reference instanceof FirResolvedNamedReference resolved && !(reference instanceof FirResolvedErrorReference)
                && resolved.getResolvedSymbol() instanceof FirNamedFunctionSymbol symbol) {
            reportMember(context, symbol, reference.getName(), 1);
            BinarySourceLookup.select(symbol, source.getStartOffset(), call.getSource());
        }
    }

    private static void reportMembers(CheckerContext context, ConeClassLikeType type) {
        var scope = ScopeUtilsKt.scope(context, type, context.getReturnTypeCalculator().getCallableCopyTypeCalculator(),
                FirResolvePhase.STATUS);
        if (scope == null) return;
        scope.getCallableNames().stream().filter(name -> !name.isSpecial())
                .sorted(Comparator.comparing(Name::asString)).limit(512).forEach(name -> {
                    scope.processFunctionsByName(name, symbol -> reportOrdinaryMember(context, symbol, 1));
                    scope.processPropertiesByName(name, symbol -> reportOrdinaryMember(context, symbol, 4));
                });
    }

    private static Unit reportOrdinaryMember(CheckerContext context, FirCallableSymbol<?> symbol, int kind) {
        if (symbol.getReceiverParameterSymbol() == null &&
                symbol.getResolvedStatus().getVisibility() == Visibilities.Public.INSTANCE) {
            reportMember(context, symbol, symbol.getName(), kind);
        }
        return Unit.INSTANCE;
    }

    private static void reportExtensions(CheckerContext context, ConeClassLikeType receiver, KtSourceElement callSource) {
        var active = context.getContainingFileSymbol().getFir();
        var provider = FirProviderKt.getFirProvider(context.getSession());
        var packages = new LinkedHashMap<FqName, Integer>();
        var explicit = new LinkedHashMap<FqName, List<Name>>();
        var starImports = new LinkedHashMap<FqName, Integer>();
        var sourceCallables = new HashSet<FqName>();
        packages.put(active.getPackageDirective().getPackageFqName(), 1);
        for (var entry : active.getImports()) {
            var fqName = entry.getImportedFqName();
            if (fqName == null || fqName.isRoot()) continue;
            if (entry.isAllUnder()) {
                packages.putIfAbsent(fqName, 2);
                starImports.putIfAbsent(fqName, 2);
            } else explicit.computeIfAbsent(fqName, key -> new ArrayList<>())
                    .add(entry.getAliasName() == null ? fqName.shortName() : entry.getAliasName());
        }
        for (var fqName : explicit.keySet()) packages.putIfAbsent(fqName.parent(), 3);

        // Keep all declarations at equal priority. An overloaded or ambiguous name must
        // not pick an arbitrary navigation target.
        var priorities = new LinkedHashMap<Name, Integer>();
        var candidates = new ArrayList<Extension>();
        collectLexicalExtensions(context, receiver, callSource, candidates);
        for (var pkg : packages.entrySet()) {
            for (var file : provider.getFirFilesByPackage(pkg.getKey())) {
                for (var declaration : file.getDeclarations()) {
                    if (!isExtension(declaration.getSymbol())) continue;
                    var symbol = (FirCallableSymbol<?>) declaration.getSymbol();
                    sourceCallables.add(symbol.getCallableId().asSingleFqName());
                    var visibility = symbol.getResolvedStatus().getVisibility();
                    if (visibility != Visibilities.Public.INSTANCE && visibility != Visibilities.Internal.INSTANCE
                            && !(visibility == Visibilities.Private.INSTANCE && file == active)) continue;
                    var imported = explicit.getOrDefault(symbol.getCallableId().asSingleFqName(), List.of());
                    if (pkg.getValue() == 3 && imported.isEmpty()) continue;
                    if (!receiverMatches(context, receiver, symbol)) continue;
                    if (pkg.getValue() < 3) candidates.add(new Extension(symbol, symbol.getName(), pkg.getValue()));
                    for (var alias : imported) candidates.add(new Extension(symbol, alias, 0));
                }
            }
        }
        collectLibraryExtensions(context, receiver, explicit, starImports, sourceCallables, candidates);
        for (var extension : candidates) priorities.merge(extension.name(), extension.priority(), Math::min);
        for (var extension : candidates) {
            if (!extension.name().isSpecial() && priorities.get(extension.name()) == extension.priority()) {
                reportMember(context, extension.symbol(), extension.name(), extension.symbol() instanceof FirPropertySymbol ? 4 : 1);
            }
        }
    }

    private static void collectLibraryExtensions(CheckerContext context, ConeClassLikeType receiver,
                                                  Map<FqName, List<Name>> explicit, Map<FqName, Integer> starImports,
                                                  Set<FqName> sourceCallables, List<Extension> candidates) {
        var imports = FirDefaultImportsProviderHolderKt.getDefaultImportsProvider(context.getSession());
        var library = FirSymbolProviderKt.getDependenciesSymbolProvider(context.getSession());
        for (var entry : explicit.entrySet()) {
            if (sourceCallables.contains(entry.getKey())) continue;
            for (var symbol : library.getTopLevelCallableSymbols(entry.getKey().parent(), entry.getKey().shortName())) {
                if (isLibraryExtension(context, receiver, symbol)) {
                    for (var alias : entry.getValue()) candidates.add(new Extension(symbol, alias, 0));
                }
            }
        }

        for (var imported : imports.getDefaultImports(true)) {
            if (imported.isAllUnder()) starImports.putIfAbsent(imported.getFqName(), 4);
        }
        var excluded = Set.copyOf(imports.getExcludedImports());
        int remaining = 2_048;
        for (var entry : starImports.entrySet()) {
            var names = library.getSymbolNamesProvider().getTopLevelCallableNamesInPackage(entry.getKey());
            if (names == null || names.size() > remaining) continue;
            remaining -= names.size();
            for (var name : names) {
                if (name.isSpecial()) continue;
                var callable = entry.getKey().child(name);
                if (sourceCallables.contains(callable) || (entry.getValue() == 4 && excluded.contains(callable))) continue;
                for (var symbol : library.getTopLevelCallableSymbols(entry.getKey(), name)) {
                    if (isLibraryExtension(context, receiver, symbol)) {
                        candidates.add(new Extension(symbol, name, entry.getValue()));
                    }
                }
            }
        }
    }

    private static boolean isLibraryExtension(CheckerContext context, ConeClassLikeType receiver,
                                               FirCallableSymbol<?> symbol) {
        return !symbol.getOrigin().getFromSource() && isExtension(symbol) &&
                symbol.getResolvedStatus().getVisibility() == Visibilities.Public.INSTANCE &&
                receiverMatches(context, receiver, symbol);
    }

    private static boolean isExtension(Object symbol) {
        return symbol instanceof FirCallableSymbol<?> callable
                && (symbol instanceof FirNamedFunctionSymbol || symbol instanceof FirPropertySymbol)
                && callable.getReceiverParameterSymbol() != null && callable.getContextParameterSymbols().isEmpty();
    }

    private static void collectLexicalExtensions(CheckerContext context, ConeClassLikeType receiver,
                                                 KtSourceElement callSource, List<Extension> candidates) {
        if (callSource == null) return;
        var elements = context.getContainingElements();
        for (int index = elements.size() - 1; index >= 0; index--) {
            if (!(elements.get(index) instanceof FirBlock block)) continue;
            int priority = -1_000 - index;
            // The immediate statements of an enclosing block are visible. Do not
            // descend into sibling blocks or report declarations after the cursor.
            for (var statement : block.getStatements()) {
                if (statement.getSource() == null || statement.getSource().getEndOffset() > callSource.getStartOffset()) continue;
                if (statement instanceof FirNamedFunction function &&
                        isExtension(function.getSymbol()) && receiverMatches(context, receiver, function.getSymbol())) {
                    candidates.add(new Extension(function.getSymbol(), function.getName(), priority));
                }
            }
        }
        // The nearest ordinary class supplies an implicit dispatch receiver. Do
        // not walk unrelated outer classes across Kotlin's static nesting boundary.
        var declarations = context.getContainingDeclarations();
        for (int index = declarations.size() - 1; index >= 0; index--) {
            var containing = declarations.get(index);
            if (containing instanceof FirCallableSymbol<?> callable && callable.getResolvedStatus().isStatic()) return;
            if (!(containing instanceof FirRegularClassSymbol owner)) continue;
            for (var declaration : owner.getFir().getDeclarations()) {
                if (!isExtension(declaration.getSymbol())) continue;
                var symbol = (FirCallableSymbol<?>) declaration.getSymbol();
                if (receiverMatches(context, receiver, symbol)) candidates.add(new Extension(symbol, symbol.getName(), -1));
            }
            return;
        }
    }

    private static boolean receiverMatches(CheckerContext context, ConeClassLikeType actual, FirCallableSymbol<?> symbol) {
        var required = symbol.getResolvedReceiverType();
        if (required == null || required instanceof ConeErrorType) return false;
        var checker = AbstractTypeChecker.INSTANCE;
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        if (checker.isSubtypeOf(types, actual, required, false)) return true;
        var variables = symbol.getOwnTypeParameterSymbols();
        if (variables.isEmpty()) return false;
        var candidates = new ArrayList<ConeClassLikeType>();
        if (required instanceof ConeClassLikeType shape && !actual.getLookupTag().equals(shape.getLookupTag())) {
            var supertypes = types.fastCorrespondingSupertypes(actual, types.typeConstructor(shape));
            if (supertypes != null) candidates.addAll(supertypes);
        } else candidates.add(actual);
        for (var candidate : candidates) {
            var inferred = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
            if (!collectTypeArguments(required, candidate, variables, inferred) || inferred.isEmpty()) continue;
            var substitutor = ConeSubstitutorByMap.Companion.create(inferred, context.getSession(), false);
            if (!checker.isSubtypeOf(types, actual, substitutor.substituteOrSelf(required), false)) continue;
            if (inferred.entrySet().stream().allMatch(entry -> entry.getKey().getResolvedBounds().stream()
                    .map(bound -> substitutor.substituteOrSelf(bound.getConeType()))
                    .allMatch(bound -> !(bound instanceof ConeErrorType) &&
                            checker.isSubtypeOf(types, entry.getValue(), bound, false)))) return true;
        }
        return false;
    }

    private static boolean collectTypeArguments(ConeKotlinType pattern, ConeKotlinType actual,
                                                List<FirTypeParameterSymbol> variables,
                                                Map<FirTypeParameterSymbol, ConeKotlinType> inferred) {
        if (actual instanceof ConeErrorType) return false;
        if (pattern instanceof ConeTypeParameterType variable) {
            var parameter = variable.getLookupTag().getTypeParameterSymbol();
            if (variables.contains(parameter)) {
                var previous = inferred.putIfAbsent(parameter, actual);
                return previous == null || previous.equals(actual);
            }
        }
        if (pattern instanceof ConeClassLikeType left && actual instanceof ConeClassLikeType right
                && left.getLookupTag().equals(right.getLookupTag())) {
            var formal = left.getTypeArguments();
            var concrete = right.getTypeArguments();
            for (int index = 0; index < formal.length && index < concrete.length; index++) {
                if (formal[index] instanceof ConeKotlinType expected && concrete[index] instanceof ConeKotlinType observed
                        && !collectTypeArguments(expected, observed, variables, inferred)) return false;
            }
        }
        return true;
    }

    private record Extension(FirCallableSymbol<?> symbol, Name name, int priority) {}

    private static void reportMember(CheckerContext context, FirCallableSymbol<?> symbol, Name visibleName, int kind) {
        var name = visibleName.asString();
        if (!IDENTIFIER.matcher(name).matches()) return;
        var fileName = "-";
        var line = 0;
        if (symbol.getOrigin().getFromSource() && symbol.getSource() != null) {
            var file = symbol.getCallableId().isLocal() ? context.getContainingFileSymbol().getFir()
                    : FirProviderKt.getFirProvider(context.getSession()).getFirCallableContainerFile(symbol);
            if (file != null && file.getSourceFile() != null && file.getSourceFileLinesMapping() != null) {
                var candidate = file.getSourceFile().getName();
                if (BUFFER.matcher(candidate).matches()) {
                    fileName = candidate;
                    line = file.getSourceFileLinesMapping().getLineByOffset(declarationNameOffset(symbol.getSource())) + 1;
                }
            }
        }
        System.out.println("GODOT_K2_MEMBER " + kind + " " + name + " " + fileName + " " + line);
    }

    private static int declarationNameOffset(KtSourceElement source) {
        // FIR gives the declaration span, which may start at KDoc or an annotation. The
        // immediate identifier child is the callable's name, including in extension declarations.
        var node = source.getLighterASTNode();
        var tree = source.getTreeStructure();
        var childrenRef = new Ref<LighterASTNode[]>();
        int count = tree.getChildren(node, childrenRef);
        var children = childrenRef.get();
        if (children != null) {
            try {
                for (int index = 0; index < count; index++) {
                    if (children[index].getTokenType() == KtTokens.IDENTIFIER) {
                        return source.getStartOffset() + tree.getStartOffset(children[index]) - tree.getStartOffset(node);
                    }
                }
            } finally {
                tree.disposeChildren(children, count);
            }
        }
        return source.getStartOffset();
    }

}
