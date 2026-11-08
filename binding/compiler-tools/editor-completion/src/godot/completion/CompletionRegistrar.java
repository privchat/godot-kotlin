package godot.completion;

import java.util.Comparator;
import java.util.Set;
import java.util.regex.Pattern;
import kotlin.Unit;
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
import org.jetbrains.kotlin.fir.types.ConeClassLikeType;
import org.jetbrains.kotlin.fir.types.ConeErrorType;
import org.jetbrains.kotlin.fir.types.ConeTypeUtilsKt;
import org.jetbrains.kotlin.name.Name;

/** Reads the explicit receiver resolved by K2, including its smart casts and expanded aliases. */
public final class CompletionRegistrar extends CompilerPluginRegistrar {
    private static final String MARKER = "__godot_kotlin_editor_receiver_42";
    private static final Pattern IDENTIFIER = Pattern.compile("[\\p{L}_][\\p{L}\\p{N}_]*");
    private static final Pattern BUFFER = Pattern.compile("(?:buffer|overlay-[0-7])\\.kt");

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
                    scope.processFunctionsByName(name, symbol -> reportMember(context, symbol, 1));
                    scope.processPropertiesByName(name, symbol -> reportMember(context, symbol, 4));
                });
    }

    private static Unit reportMember(CheckerContext context, FirCallableSymbol<?> symbol, int kind) {
        if (symbol.getResolvedStatus().getVisibility() != Visibilities.Public.INSTANCE) return Unit.INSTANCE;
        var name = symbol.getName().asString();
        if (!IDENTIFIER.matcher(name).matches()) return Unit.INSTANCE;
        var fileName = "-";
        var line = 0;
        if (symbol.getOrigin().getFromSource() && symbol.getSource() != null) {
            var file = FirProviderKt.getFirProvider(context.getSession()).getFirCallableContainerFile(symbol);
            if (file != null && file.getSourceFile() != null && file.getSourceFileLinesMapping() != null) {
                var candidate = file.getSourceFile().getName();
                if (BUFFER.matcher(candidate).matches()) {
                    fileName = candidate;
                    line = file.getSourceFileLinesMapping().getLineByOffset(symbol.getSource().getStartOffset()) + 1;
                }
            }
        }
        System.out.println("GODOT_K2_MEMBER " + kind + " " + name + " " + fileName + " " + line);
        return Unit.INSTANCE;
    }
}
