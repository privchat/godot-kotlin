package godot.completion;

import java.util.Set;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.diagnostics.DiagnosticReporter;
import org.jetbrains.kotlin.fir.FirSession;
import org.jetbrains.kotlin.fir.analysis.checkers.MppCheckerKind;
import org.jetbrains.kotlin.fir.analysis.checkers.context.CheckerContext;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.ExpressionCheckers;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.FirExpressionChecker;
import org.jetbrains.kotlin.fir.analysis.extensions.FirAdditionalCheckersExtension;
import org.jetbrains.kotlin.fir.expressions.FirFunctionCall;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrar;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrarAdapter;
import org.jetbrains.kotlin.fir.types.ConeClassLikeType;
import org.jetbrains.kotlin.fir.types.ConeErrorType;
import org.jetbrains.kotlin.fir.types.ConeTypeUtilsKt;

/** Reads the explicit receiver resolved by K2, including its smart casts and expanded aliases. */
public final class CompletionRegistrar extends CompilerPluginRegistrar {
    private static final String MARKER = "__godot_kotlin_editor_receiver_42";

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
                                    System.out.println("GODOT_K2_RECEIVER " + id.asSingleFqName().asString() + " " + nullable);
                                }
                            }
                        }
                    });
                }
            };
        }
    }
}
