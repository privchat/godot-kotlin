package godot.completion;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import kotlin.Unit;
import org.jetbrains.kotlin.KtSourceElement;
import org.jetbrains.kotlin.com.intellij.lang.LighterASTNode;
import org.jetbrains.kotlin.com.intellij.openapi.util.Ref;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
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
import org.jetbrains.kotlin.fir.expressions.FirFunctionCall;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrar;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrarAdapter;
import org.jetbrains.kotlin.fir.resolve.ScopeUtilsKt;
import org.jetbrains.kotlin.fir.resolve.providers.FirProviderKt;
import org.jetbrains.kotlin.fir.symbols.impl.FirCallableSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirNamedFunctionSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirPropertySymbol;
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

    @Override public String getPluginId() { return "godot.kotlin.editor-completion"; }

    @Override public boolean getSupportsK2() { return true; }

    @Override public void registerExtensions(ExtensionStorage extensions, CompilerConfiguration configuration) {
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
                                    reportExtensions(context, klass);
                                }
                            }
                        }
                    });
                }
            };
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

    private static void reportExtensions(CheckerContext context, ConeClassLikeType receiver) {
        var active = context.getContainingFileSymbol().getFir();
        var provider = FirProviderKt.getFirProvider(context.getSession());
        var packages = new LinkedHashMap<FqName, Integer>();
        var explicit = new LinkedHashMap<FqName, List<Name>>();
        packages.put(active.getPackageDirective().getPackageFqName(), 1);
        for (var entry : active.getImports()) {
            var fqName = entry.getImportedFqName();
            if (fqName == null || fqName.isRoot()) continue;
            if (entry.isAllUnder()) packages.putIfAbsent(fqName, 2);
            else explicit.computeIfAbsent(fqName, key -> new ArrayList<>())
                    .add(entry.getAliasName() == null ? fqName.shortName() : entry.getAliasName());
        }
        for (var fqName : explicit.keySet()) packages.putIfAbsent(fqName.parent(), 3);

        // Keep all declarations at equal priority. An overloaded or ambiguous name must
        // not pick an arbitrary navigation target.
        var priorities = new LinkedHashMap<Name, Integer>();
        var candidates = new ArrayList<Extension>();
        for (var pkg : packages.entrySet()) {
            for (var file : provider.getFirFilesByPackage(pkg.getKey())) {
                for (var declaration : file.getDeclarations()) {
                    if (!(declaration.getSymbol() instanceof FirCallableSymbol<?> symbol)
                            || !(symbol instanceof FirNamedFunctionSymbol || symbol instanceof FirPropertySymbol)
                            || symbol.getReceiverParameterSymbol() == null || !symbol.getContextParameterSymbols().isEmpty()) continue;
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
        for (var extension : candidates) priorities.merge(extension.name(), extension.priority(), Math::min);
        for (var extension : candidates) {
            if (!extension.name().isSpecial() && priorities.get(extension.name()) == extension.priority()) {
                reportMember(context, extension.symbol(), extension.name(), extension.symbol() instanceof FirPropertySymbol ? 4 : 1);
            }
        }
    }

    private static boolean receiverMatches(CheckerContext context, ConeKotlinType actual, FirCallableSymbol<?> symbol) {
        var required = symbol.getResolvedReceiverType();
        if (required == null || required instanceof ConeErrorType) return false;
        var checker = AbstractTypeChecker.INSTANCE;
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        if (required instanceof ConeTypeParameterType variable &&
                symbol.getOwnTypeParameterSymbols().contains(variable.getLookupTag().getTypeParameterSymbol())) {
            // For a direct T receiver the actual type itself is a witness for T if it meets all declared bounds.
            return variable.getLookupTag().getTypeParameterSymbol().getResolvedBounds().stream()
                    .map(bound -> bound.getConeType())
                    .allMatch(bound -> !(bound instanceof ConeErrorType) && checker.isSubtypeOf(types, actual, bound, false));
        }
        return checker.isSubtypeOf(types, actual, required, false);
    }

    private record Extension(FirCallableSymbol<?> symbol, Name name, int priority) {}

    private static void reportMember(CheckerContext context, FirCallableSymbol<?> symbol, Name visibleName, int kind) {
        var name = visibleName.asString();
        if (!IDENTIFIER.matcher(name).matches()) return;
        var fileName = "-";
        var line = 0;
        if (symbol.getOrigin().getFromSource() && symbol.getSource() != null) {
            var file = FirProviderKt.getFirProvider(context.getSession()).getFirCallableContainerFile(symbol);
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
