package godot.completion;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.nio.charset.StandardCharsets;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.HashSet;
import java.util.regex.Pattern;
import kotlin.Unit;
import kotlin.jvm.functions.Function0;
import org.jetbrains.kotlin.KtFakeSourceElementKind;
import org.jetbrains.kotlin.KtNodeTypes;
import org.jetbrains.kotlin.KtRealSourceElementKind;
import org.jetbrains.kotlin.KtSourceElement;
import org.jetbrains.kotlin.com.intellij.lang.LighterASTNode;
import org.jetbrains.kotlin.com.intellij.psi.tree.IElementType;
import org.jetbrains.kotlin.com.intellij.util.diff.FlyweightCapableTreeStructure;
import org.jetbrains.kotlin.com.intellij.openapi.util.Ref;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.backend.common.extensions.IrGenerationExtension;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.descriptors.ClassKind;
import org.jetbrains.kotlin.descriptors.Visibilities;
import org.jetbrains.kotlin.diagnostics.DiagnosticReporter;
import org.jetbrains.kotlin.diagnostics.impl.DiagnosticsCollectorImpl;
import org.jetbrains.kotlin.fir.ClassMembersKt;
import org.jetbrains.kotlin.fir.FirLabel;
import org.jetbrains.kotlin.fir.FirSession;
import org.jetbrains.kotlin.fir.FirVisibilityCheckerKt;
import org.jetbrains.kotlin.fir.SessionAndScopeSessionHolder;
import org.jetbrains.kotlin.fir.extensions.FirExpressionResolutionExtension;
import org.jetbrains.kotlin.fir.extensions.FirExpressionResolutionExtensionKt;
import org.jetbrains.kotlin.fir.extensions.FirExtensionServiceKt;
import org.jetbrains.kotlin.fir.resolve.BodyResolveComponents;
import org.jetbrains.kotlin.fir.resolve.ImplicitValueStorage;
import org.jetbrains.kotlin.fir.resolve.diagnostics.ConeResolvedToCompanionObjectWasRecentlyFixed;
import org.jetbrains.kotlin.fir.resolve.calls.ArgumentUtilsKt;
import org.jetbrains.kotlin.fir.resolve.calls.ImplicitExtensionReceiverValue;
import org.jetbrains.kotlin.fir.resolve.calls.InaccessibleImplicitReceiverValue;
import org.jetbrains.kotlin.fir.resolve.dfa.DataFlowAnalyzerContext;
import org.jetbrains.kotlin.fir.resolve.transformers.body.resolve.BodyResolveContext;
import org.jetbrains.kotlin.fir.resolve.ToSymbolUtilsKt;
import org.jetbrains.kotlin.fir.resolve.TypeExpansionUtilsKt;
import org.jetbrains.kotlin.fir.symbols.FirBasedSymbol;
import org.jetbrains.kotlin.fir.analysis.checkers.MppCheckerKind;
import org.jetbrains.kotlin.fir.analysis.checkers.declaration.DeclarationCheckers;
import org.jetbrains.kotlin.fir.analysis.checkers.declaration.FirDeclarationChecker;
import org.jetbrains.kotlin.fir.analysis.checkers.context.CheckerContext;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.ExpressionCheckers;
import org.jetbrains.kotlin.fir.analysis.checkers.type.FirTypeChecker;
import org.jetbrains.kotlin.fir.analysis.checkers.type.TypeCheckers;
import org.jetbrains.kotlin.fir.types.FirQualifierPart;
import org.jetbrains.kotlin.fir.types.FirResolvedTypeRef;
import org.jetbrains.kotlin.fir.types.FirUserTypeRef;
import org.jetbrains.kotlin.fir.types.FirErrorTypeRef;
import org.jetbrains.kotlin.fir.types.AbbreviatedTypeAttributeKt;
import org.jetbrains.kotlin.fir.resolve.providers.FirSymbolProviderKt;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.FirAssignmentTypeMismatchChecker;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.FirExpressionChecker;
import org.jetbrains.kotlin.fir.analysis.checkers.expression.FirReassignmentAndInvisibleSetterChecker;
import org.jetbrains.kotlin.fir.analysis.extensions.FirAdditionalCheckersExtension;
import org.jetbrains.kotlin.fir.declarations.FirResolvePhase;
import org.jetbrains.kotlin.fir.declarations.FirNamedFunction;
import org.jetbrains.kotlin.fir.declarations.FirPropertyAccessor;
import org.jetbrains.kotlin.fir.declarations.FirDeclarationOrigin;
import org.jetbrains.kotlin.fir.declarations.FirAnonymousFunction;
import org.jetbrains.kotlin.fir.declarations.FirFile;
import org.jetbrains.kotlin.fir.declarations.FirTypeParameter;
import org.jetbrains.kotlin.fir.declarations.FirResolvedImport;
import org.jetbrains.kotlin.fir.declarations.FirAnnotationUtilsKt;
import org.jetbrains.kotlin.fir.expressions.FirAnnotation;
import org.jetbrains.kotlin.fir.expressions.FirAnonymousFunctionExpression;
import org.jetbrains.kotlin.fir.expressions.FirErrorResolvedQualifier;
import org.jetbrains.kotlin.fir.expressions.FirExpression;
import org.jetbrains.kotlin.fir.expressions.FirResolvedQualifier;
import org.jetbrains.kotlin.fir.expressions.FirBlock;
import org.jetbrains.kotlin.fir.expressions.FirFunctionCall;
import org.jetbrains.kotlin.fir.expressions.FirImplicitInvokeCall;
import org.jetbrains.kotlin.fir.expressions.FirAnnotationCall;
import org.jetbrains.kotlin.fir.expressions.FirArgumentList;
import org.jetbrains.kotlin.fir.expressions.FirCall;
import org.jetbrains.kotlin.fir.expressions.FirCallableReferenceAccess;
import org.jetbrains.kotlin.fir.expressions.FirDelegatedConstructorCall;
import org.jetbrains.kotlin.fir.expressions.FirNamedArgumentExpression;
import org.jetbrains.kotlin.fir.expressions.FirSpreadArgumentExpression;
import org.jetbrains.kotlin.fir.expressions.FirLoopJump;
import org.jetbrains.kotlin.fir.expressions.FirReturnExpression;
import org.jetbrains.kotlin.fir.expressions.FirSuperReceiverExpression;
import org.jetbrains.kotlin.fir.expressions.FirThisReceiverExpression;
import org.jetbrains.kotlin.fir.expressions.FirPropertyAccessExpression;
import org.jetbrains.kotlin.fir.expressions.FirQualifiedAccessExpression;
import org.jetbrains.kotlin.fir.expressions.FirVariableAssignment;
import org.jetbrains.kotlin.fir.expressions.FirDesugaredAssignmentValueReferenceExpression;
import org.jetbrains.kotlin.fir.expressions.FirVarargArgumentsExpression;
import org.jetbrains.kotlin.fir.expressions.FirWrappedArgumentExpression;
import org.jetbrains.kotlin.fir.expressions.impl.FirResolvedArgumentList;
import org.jetbrains.kotlin.fir.expressions.impl.FirResolvedArgumentListForErrorCall;
import org.jetbrains.kotlin.fir.references.FirNamedReference;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrar;
import org.jetbrains.kotlin.fir.extensions.FirExtensionRegistrarAdapter;
import org.jetbrains.kotlin.fir.references.FirResolvedErrorReference;
import org.jetbrains.kotlin.fir.references.FirResolvedNamedReference;
import org.jetbrains.kotlin.fir.resolve.ScopeUtilsKt;
import org.jetbrains.kotlin.fir.resolve.providers.FirProviderKt;
import org.jetbrains.kotlin.fir.resolve.providers.FirSymbolProviderKt;
import org.jetbrains.kotlin.fir.scopes.impl.FirAbstractImportingScopeKt;
import org.jetbrains.kotlin.fir.scopes.impl.FirExplicitSimpleImportingScope;
import org.jetbrains.kotlin.fir.scopes.impl.TypeAliasConstructorsSubstitutingScopeKt;
import org.jetbrains.kotlin.fir.scopes.FirDefaultImportsProviderHolderKt;
import org.jetbrains.kotlin.fir.resolve.substitution.ConeSubstitutor;
import org.jetbrains.kotlin.fir.resolve.substitution.ConeSubstitutorByMap;
import org.jetbrains.kotlin.fir.symbols.impl.FirAnonymousFunctionSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirAnonymousInitializerSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirAnonymousObjectSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirCallableSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirClassLikeSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirConstructorSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirFunctionSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirNamedFunctionSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirBackingFieldSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirPropertyAccessorSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirPropertySymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirReceiverParameterSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirEnumEntrySymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirLocalPropertySymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirRegularClassSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirTypeAliasSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirTypeParameterSymbol;
import org.jetbrains.kotlin.fir.symbols.impl.FirValueParameterSymbol;
import org.jetbrains.kotlin.fir.types.ConeCapturedType;
import org.jetbrains.kotlin.fir.types.FirTypeUtilsKt;
import org.jetbrains.kotlin.fir.types.ConeClassLikeType;
import org.jetbrains.kotlin.fir.types.ConeErrorType;
import org.jetbrains.kotlin.fir.types.ConeKotlinType;
import org.jetbrains.kotlin.fir.types.ConeKotlinTypeProjection;
import org.jetbrains.kotlin.fir.types.ConeDefinitelyNotNullType;
import org.jetbrains.kotlin.fir.types.ConeIntersectionType;
import org.jetbrains.kotlin.fir.types.ConeTypeParameterType;
import org.jetbrains.kotlin.fir.types.ConeTypeUtilsKt;
import org.jetbrains.kotlin.fir.types.TypeUtilsKt;
import org.jetbrains.kotlin.fir.types.CustomAnnotationTypeAttributeKt;
import org.jetbrains.kotlin.fir.types.FunctionalTypeUtilsKt;
import org.jetbrains.kotlin.fir.types.TypeComponentsKt;
import org.jetbrains.kotlin.lexer.KtTokens;
import org.jetbrains.kotlin.name.ClassId;
import org.jetbrains.kotlin.name.FqName;
import org.jetbrains.kotlin.name.StandardClassIds;
import org.jetbrains.kotlin.name.Name;
import org.jetbrains.kotlin.types.AbstractTypeChecker;
import org.jetbrains.kotlin.types.Variance;

/** Reads the explicit receiver resolved by K2, including its smart casts and expanded aliases. */
public final class CompletionRegistrar extends CompilerPluginRegistrar {
    private static final int DISPATCH_PRIORITY = -900;
    private static final String MARKER = "__godot_kotlin_editor_receiver_42";
    private static final Pattern IDENTIFIER = Pattern.compile("[\\p{L}_][\\p{L}\\p{N}_]*");
    private static final Pattern BUFFER = Pattern.compile("(?:buffer|overlay-[0-7]|indexed-[0-9]{1,3})\\.kt");

    private static final String SUSPEND_CALL_CANDIDATE = "GODOT_K2_SUSPEND_CALL_CANDIDATE";

    private static final String LOOKUP = System.getenv("GODOT_KOTLIN_COMPLETION_LOOKUP");
    // Completion candidates also use LOOKUP to verify a name, but never consume classifier destinations.
    private static final boolean COMPLETE_SOURCE_SCOPE =
            "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_COMPLETE_SOURCE_SCOPE"));
    private static final boolean QUALIFIED_NAVIGATION = "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_QUALIFIED_NAVIGATION"));
    private static final boolean SCOPED_EFFECT_LOOKUP = QUALIFIED_NAVIGATION
            && "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_SCOPED_EFFECT_LOOKUP"));

    private static final boolean SCOPED_OWNER_TYPE_LOOKUP = QUALIFIED_NAVIGATION
            && "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_SCOPED_OWNER_TYPE_LOOKUP"));

    private static final boolean SCOPED_INTERFACE_DELEGATE_LOOKUP = QUALIFIED_NAVIGATION
            && "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_SCOPED_INTERFACE_DELEGATE_LOOKUP"));

    private static final boolean SCOPED_LAZY_DELEGATE_LOOKUP = QUALIFIED_NAVIGATION
            && "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_SCOPED_LAZY_DELEGATE_LOOKUP"));

    private static final boolean SCOPED_SOURCE_WRITE_LOOKUP = QUALIFIED_NAVIGATION
            && "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_SCOPED_SOURCE_WRITE_LOOKUP"));

    private static final boolean ARGUMENT_LABEL_PROOF =
            "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_ARGUMENT_LABEL_PROOF"));
    private static final boolean CONSTRUCTOR_ALIAS_COMPLETION =
            "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_CONSTRUCTOR_ALIAS"));
    private static final boolean SINGLETON_VALUE_COMPLETION =
            "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_SINGLETON_VALUE"));
    private static final String SCOPED_RECEIVER_MENU_PREFIX =
            System.getenv("GODOT_KOTLIN_COMPLETION_SCOPED_RECEIVER_MENU_PREFIX");
    private static final boolean CALLBACK_BODY_MENU =
            "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_CALLBACK_BODY_MENU"));
    private static final String CONTEXT_PREFIX = System.getenv().getOrDefault("GODOT_KOTLIN_COMPLETION_CONTEXT_PREFIX", "");
    private static final boolean CONTEXT_PROOF = "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_CONTEXT_PROOF"));
    private static final String PACKAGE_SOURCE = "1".equals(System.getenv("GODOT_KOTLIN_COMPLETION_PACKAGE_SOURCE_PROOF"))
            ? System.getenv("GODOT_KOTLIN_COMPLETION_PACKAGE_SOURCE_NAME") : null;
    // Send one extra spelling so the host can detect an incomplete verification set.
    private static final int CONTEXT_CANDIDATE_LIMIT = 5;

    @Override public String getPluginId() { return "godot.kotlin.editor-completion"; }

    @Override public boolean getSupportsK2() { return true; }

    @Override public void registerExtensions(ExtensionStorage extensions, CompilerConfiguration configuration) {
        if (LOOKUP != null) extensions.registerExtension(IrGenerationExtension.Companion, new BinarySourceLookup());
        extensions.registerExtension(FirExtensionRegistrarAdapter.Companion, new FirExtensionRegistrar() {
            @Override protected void configurePlugin(ExtensionRegistrarContext context) {
                if (LOOKUP == null) {
                    context.plusExpressionResolutionExtension((FirExpressionResolutionExtension.Factory) DispatchScope::new);
                }
                context.plusAdditionalCheckersExtension((FirAdditionalCheckersExtension.Factory) Checkers::new);
            }
        });
    }

    private record DispatchReceiver(ConeKotlinType type, FirExpression expression, FirBasedSymbol<?> owner) {}
    private record CallScope(List<DispatchReceiver> receivers, List<List<ConeKotlinType>> contextGroups) {}
    private record DispatchSnapshot(int selectorOffset, CallScope scope) {}

    private static List<DispatchReceiver> dispatchReceivers(ImplicitValueStorage storage) {
        return storage.receiversAsReversed().stream()
                .filter(receiver -> !(receiver instanceof InaccessibleImplicitReceiverValue))
                .limit(16)
                .map(receiver -> new DispatchReceiver(receiver.getType(), receiver.getReceiverExpression(),
                        receiver.getBoundSymbol()))
                .toList();
    }

    private static CallScope callScope(ImplicitValueStorage storage) {
        var groups = new LinkedHashMap<FirBasedSymbol<?>, List<ConeKotlinType>>();
        var values = storage.getImplicitValues();
        // A partial tower could hide an equally near match. Over budget, only offer context-free extensions.
        if (values.size() <= 64) {
            for (var value : values) {
                var expression = value.computeExpression();
                if (ArgumentUtilsKt.isInaccessibleAndInapplicable(expression)) continue;
                var type = expression.getConeTypeOrNull();
                if (type == null || type instanceof ConeErrorType) continue;
                var owner = value.getBoundSymbol();
                if (owner instanceof FirValueParameterSymbol parameter) owner = parameter.getContainingDeclarationSymbol();
                else if (owner instanceof FirReceiverParameterSymbol parameter) owner = parameter.getContainingDeclarationSymbol();
                groups.computeIfAbsent(owner, ignored -> new ArrayList<>()).add(type);
            }
        }
        // As in K2's context argument lookup, parameters and receivers of the same
        // declaration share a level, and a nearer level wins before an outer one.
        var nearestFirst = new ArrayList<>(groups.values());
        Collections.reverse(nearestFirst);
        return new CallScope(dispatchReceivers(storage), nearestFirst.stream().map(List::copyOf).toList());
    }

    /** Observes the active FIR body-resolution tower without adding or replacing receivers. */
    private static final class DispatchScope extends FirExpressionResolutionExtension {
        private DispatchSnapshot snapshot;

        DispatchScope(FirSession session) { super(session); }

        @Override public List<ImplicitExtensionReceiverValue> addNewImplicitReceivers(
                FirFunctionCall call, SessionAndScopeSessionHolder holder, FirBasedSymbol<?> owner) {
            if (holder instanceof BodyResolveComponents body && call.getCalleeReference().getName().asString().equals(MARKER)) {
                var source = call.getCalleeReference().getSource();
                var file = body.getFile().getSourceFile();
                if (source != null && file != null && file.getName().equals("buffer.kt")) {
                    snapshot = new DispatchSnapshot(source.getStartOffset(),
                            callScope(body.getImplicitValueStorage()));
                }
            }
            return List.of();
        }
    }

    private static final class Checkers extends FirAdditionalCheckersExtension {
        Checkers(FirSession session) { super(session); }

        @Override public DeclarationCheckers getDeclarationCheckers() {
            return new DeclarationCheckers() {
                @Override public Set<FirDeclarationChecker<FirTypeParameter>> getTypeParameterCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE) return Set.of();
                    return Set.of(new FirDeclarationChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirTypeParameter parameter) {
                            reportConstraintParameter(context, parameter);
                        }
                    });
                }

                @Override public Set<FirDeclarationChecker<FirFile>> getFileCheckers() {
                    if (LOOKUP == null || !QUALIFIED_NAVIGATION || !COMPLETE_SOURCE_SCOPE) return Set.of();
                    return Set.of(new FirDeclarationChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirFile file) {
                            reportImportLookup(context, file);
                        }
                    });
                }
            };
        }

        @Override public TypeCheckers getTypeCheckers() {
            return new TypeCheckers() {
                @Override public Set<FirTypeChecker<FirResolvedTypeRef>> getResolvedTypeRefCheckers() {
                    if (LOOKUP == null) return Set.of();
                    return Set.of(new FirTypeChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirResolvedTypeRef ref) {
                            reportTypeLookup(context, ref);
                        }
                    });
                }
            };
        }

        @Override public ExpressionCheckers getExpressionCheckers() {
            return new ExpressionCheckers() {
                @Override public Set<FirExpressionChecker<FirFunctionCall>> getFunctionCallCheckers() {
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirFunctionCall call) {
                            if (LOOKUP != null) {
                                if (QUALIFIED_NAVIGATION || ARGUMENT_LABEL_PROOF) reportNamedArgumentLookup(context, call);
                                // In `value()` the written selector names the receiver binding. FIR also
                                // uses that token for its synthetic invoke reference.
                                if (!(call instanceof FirImplicitInvokeCall)) {
                                    if (SCOPED_LAZY_DELEGATE_LOOKUP) reportStandardLazyCall(context, call);
                                    if (QUALIFIED_NAVIGATION) reportExpressionQualifierLookup(context, call);
                                    if (CONTEXT_PROOF) reportContextProof(context, call);
                                    if (PACKAGE_SOURCE != null) reportPackageSourceProof(context, call.getCalleeReference());
                                    reportFunctionLookup(context, call);
                                }
                                return;
                            }
                            if (SCOPED_RECEIVER_MENU_PREFIX != null && !(call instanceof FirImplicitInvokeCall))
                                reportStandardLazyCall(context, call);
                            if (!call.getCalleeReference().getName().asString().equals(MARKER)) return;
                            if (SCOPED_RECEIVER_MENU_PREFIX != null && !isLookupBuffer(context)) return;
                            if (CALLBACK_BODY_MENU && !hasResolvedCallbackOwners(context)) return;
                            var receiver = call.getExplicitReceiver();
                            if (receiver == null) return;
                            if (receiver instanceof FirErrorResolvedQualifier) return;
                            if (receiver instanceof FirResolvedQualifier qualifier && qualifier.getQualifierSymbol() == null) {
                                // FIR gives package qualifiers a synthetic Unit type. It is not a receiver value.
                                if (!qualifier.getPackageFqName().isRoot()) {
                                    System.out.println("GODOT_K2_PACKAGE_RECEIVER " + qualifier.getPackageFqName().asString());
                                }
                                return;
                            }
                            var enumClass = qualifiedEnum(context, receiver);
                            if (enumClass != null) reportEnumEntries(context, enumClass);
                            var type = receiver.getConeTypeOrNull();
                            var bounds = concreteReceiverBounds(context, type);
                            if (!bounds.isEmpty()) {
                                var primary = bounds.get(0);
                                var id = primary.getLookupTag().getClassId();
                                var companion = enumClass == null ? null : enumClass.getCompanionObjectSymbol();
                                if (!id.isLocal() && (enumClass == null || companion != null && companion.getClassId().equals(id))) {
                                    boolean nullable = ConeTypeUtilsKt.isMarkedOrFlexiblyNullable(type)
                                            || bounds.stream().allMatch(ConeTypeUtilsKt::isMarkedOrFlexiblyNullable);
                                    reportReceiver(context, id, nullable);
                                    var scope = callScopeAtCall(context, call);
                                    // FIR combines inherited members and overrides across constraints.
                                    reportMembers(context, bounds.size() == 1 ? primary : type, scope, call);
                                    for (var bound : bounds) reportExtensions(context, bound, call, scope);
                                    return;
                                }
                            }
                            if (enumClass != null) reportReceiver(context, enumClass.getClassId(), false);
                        }
                    });
                }
                @Override public Set<FirExpressionChecker<FirAnnotationCall>> getAnnotationCallCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE
                            || (!QUALIFIED_NAVIGATION && !ARGUMENT_LABEL_PROOF)) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirAnnotationCall annotation) {
                            if (QUALIFIED_NAVIGATION && annotation.getAnnotationTypeRef() instanceof FirResolvedTypeRef type) {
                                reportTypeLookup(context, type, annotation);
                            }
                            reportAnnotationArgumentLookup(context, annotation);
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirCall>> getCallCheckers() {
                    if (LOOKUP == null) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirCall call) {
                            if (call instanceof FirDelegatedConstructorCall delegated
                                    && delegated.getCalleeReference() instanceof FirNamedReference reference) {
                                KtSourceElement ownerSource = null;
                                for (var owner : context.getContainingDeclarations()) {
                                    if (owner instanceof FirConstructorSymbol) ownerSource = owner.getSource();
                                }
                                if (ownerSource != null) reportLookup(context, reference, delegated.getSource(),
                                        BinarySourceLookup.Access.CALL, ownerSource);
                                if (COMPLETE_SOURCE_SCOPE && (QUALIFIED_NAVIGATION || ARGUMENT_LABEL_PROOF)
                                        && isLookupBuffer(context) && reference instanceof FirResolvedNamedReference resolved
                                        && !(reference instanceof FirResolvedErrorReference)
                                        && resolved.getResolvedSymbol() instanceof FirConstructorSymbol) {
                                    reportResolvedArgumentLabel(context, delegated.getArgumentList(),
                                            "GODOT_K2_DELEGATED_ARGUMENT_CANDIDATE");
                                }
                            }
                        }
                    });
                }
                @Override public Set<FirExpressionChecker<FirResolvedQualifier>> getResolvedQualifierCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE
                            || (!SINGLETON_VALUE_COMPLETION && !QUALIFIED_NAVIGATION)) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirResolvedQualifier qualifier) {
                            if (!isLookupBuffer(context) || qualifier instanceof FirErrorResolvedQualifier
                                    || qualifier.getConeTypeOrNull() == null
                                    || qualifier.getConeTypeOrNull() instanceof ConeErrorType
                                    || !qualifier.getNonFatalDiagnostics().isEmpty()
                                    || !(qualifier.getQualifierSymbol() instanceof FirRegularClassSymbol singleton)
                                    || singleton.getClassKind() != ClassKind.OBJECT
                                    || singleton.getClassId().isLocal() || !singleton.getOrigin().getFromSource()
                                    || singleton.getSource() == null) return;
                            var source = qualifier.getSource();
                            var name = expressionQualifierToken(context, source);
                            if (name == null) return;
                            var id = singleton.getClassId();
                            var bare = source.getElementType() == KtNodeTypes.REFERENCE_EXPRESSION;
                            if (SINGLETON_VALUE_COMPLETION) {
                                // Bare nested-value menus are limited to a uniquely imported object.
                                if (id.getOuterClassId() != null
                                        && (!bare || !matchesImportedClassName(context, name, id, false))) return;
                                reportSourceClassifier(context, singleton, name, 4);
                                return;
                            }
                            // Member navigation already checks the explicit receiver in its enclosing access.
                            if (context.getCallsOrAssignments().stream().anyMatch(statement ->
                                    statement instanceof FirQualifiedAccessExpression access
                                            && access.getExplicitReceiver() == qualifier)) return;
                            // A qualified use names the actual terminal object. A bare nested name
                            // or a visible alias must also prove its exact direct import.
                            var declaredName = id.getShortClassName().equals(name);
                            var requiresImport = bare && (id.getOuterClassId() != null || !declaredName);
                            if ((!bare && !declaredName)
                                    || (requiresImport && !matchesImportedClassName(context, name, id, false))) return;
                            System.out.println("GODOT_K2_SINGLETON_VALUE_CANDIDATE");
                            reportSourceClassifier(context, singleton, name);
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirThisReceiverExpression>> getThisReceiverExpressionCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirThisReceiverExpression receiver) {
                            if (receiver.isImplicit() || receiver.getConeTypeOrNull() instanceof ConeErrorType) return;
                            var symbol = receiver.getCalleeReference().getBoundSymbol();
                            var source = receiver.getSource();
                            if (symbol instanceof FirRegularClassSymbol owner) {
                                var name = thisReceiverLookupName(context, source, owner.getClassId().getShortClassName());
                                if (name == null) return;
                                System.out.println("GODOT_K2_THIS_RECEIVER_CANDIDATE");
                                reportSourceClassifier(context, owner, name);
                            } else if (symbol instanceof FirReceiverParameterSymbol parameter) {
                                reportSourceExtensionReceiver(context, parameter, source);
                            }
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirReturnExpression>> getReturnExpressionCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirReturnExpression expression) {
                            reportReturnLabel(context, expression);
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirLoopJump>> getLoopJumpCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter, FirLoopJump jump) {
                            var source = jump.getSource();
                            if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE) return;
                            String keyword;
                            if (source.getElementType() == KtNodeTypes.BREAK) {
                                keyword = "break";
                            } else if (source.getElementType() == KtNodeTypes.CONTINUE) {
                                keyword = "continue";
                            } else {
                                return;
                            }
                            var target = jump.getTarget();
                            if (target.getLabelName() != null) {
                                reportJumpLabel(context, source, keyword, target.getLabelName(), target.getLabeledElement().getLabel());
                            }
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirSuperReceiverExpression>> getSuperReceiverExpressionCheckers() {
                    if (LOOKUP == null || !COMPLETE_SOURCE_SCOPE) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirSuperReceiverExpression receiver) {
                            if (!matchesReceiverKeyword(context, receiver.getSource(), KtNodeTypes.SUPER_EXPRESSION, "super")
                                    || !(receiver.getCalleeReference().getSuperTypeRef() instanceof FirResolvedTypeRef ref)
                                    || !(ref.getConeType() instanceof ConeClassLikeType type)
                                    || type instanceof ConeErrorType) return;
                            var id = type.getLookupTag().getClassId();
                            if (id.isLocal()) return;
                            var owner = FirSymbolProviderKt.getSymbolProvider(context.getSession()).getClassLikeSymbolByClassId(id);
                            System.out.println("GODOT_K2_SUPER_RECEIVER_CANDIDATE");
                            reportSourceClassifier(context, owner, Name.identifier("super"));
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirPropertyAccessExpression>> getPropertyAccessExpressionCheckers() {
                    if (LOOKUP == null) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirPropertyAccessExpression access) {
                            var reference = access.getCalleeReference();
                            boolean exact = exactLookup(context, reference) != null;
                            boolean qualified = QUALIFIED_NAVIGATION && access.getExplicitReceiver() instanceof FirResolvedQualifier
                                    && isLookupBuffer(context);
                            if ((!exact && !qualified) || invalidInvocationReceiver(context, access)) return;
                            if (qualified) reportExpressionQualifierLookup(context, access);
                            if (exact && !isAssignmentTarget(context, access)
                                    && (!SCOPED_SOURCE_WRITE_LOOKUP || binaryInPlaceAssignment(context, access))) {
                                if (PACKAGE_SOURCE != null) reportPackageSourceProof(context, reference);
                                reportLookup(context, reference, access.getSource(), BinarySourceLookup.Access.PROPERTY_READ);
                            }
                        }
                    });
                }
                @Override public Set<FirExpressionChecker<FirCallableReferenceAccess>> getCallableReferenceAccessCheckers() {
                    if (LOOKUP == null) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirCallableReferenceAccess access) {
                            var type = access.getConeTypeOrNull();
                            if (type == null || type instanceof ConeErrorType || !access.getNonFatalDiagnostics().isEmpty()) return;
                            var reference = access.getCalleeReference();
                            var callable = exactLookup(context, reference);
                            if (callable == null || invalidCallableReferenceArgument(context, access)) return;
                            reportCallableReferenceDiagnosticSpan(context, access.getSource());
                            if (callable instanceof FirNamedFunctionSymbol || callable instanceof FirPropertySymbol) {
                                boolean property = callable instanceof FirPropertySymbol;
                                reportMember(context, callable, reference.getName(), property ? 4 : 1);
                                BinarySourceLookup.select(callable, reference.getSource().getStartOffset(),
                                        access.getSource(), property ? BinarySourceLookup.Access.PROPERTY_READ
                                                : BinarySourceLookup.Access.CALL, null, true);
                            } else if (callable instanceof FirConstructorSymbol constructor) {
                                // The constructor symbol can be named <init>; CodeEdit needs the exact source token.
                                var spelling = org.jetbrains.kotlin.KtSourceElementKt.getText(reference.getSource());
                                if (spelling != null && IDENTIFIER.matcher(spelling).matches()) {
                                    var visibleName = Name.identifier(spelling.toString());
                                    var alias = TypeAliasConstructorsSubstitutingScopeKt.getTypeAliasConstructorInfo(constructor);
                                    if (COMPLETE_SOURCE_SCOPE && alias != null
                                            && alias.getTypeAliasSymbol().getOrigin().getFromSource()) {
                                        // FIR has already selected the constructor using the expected function
                                        // type. The synthetic constructor has no written source name or location.
                                        System.out.println("GODOT_K2_CONSTRUCTOR_ALIAS_REFERENCE_CANDIDATE");
                                        reportSourceClassifier(context, alias.getTypeAliasSymbol(), visibleName, 1);
                                        return;
                                    }
                                    reportMember(context, callable, visibleName, 1);
                                    BinarySourceLookup.select(callable, reference.getSource().getStartOffset(),
                                            access.getSource(), BinarySourceLookup.Access.CALL, null, true);
                                }
                            }
                        }
                    });
                }

                @Override public Set<FirExpressionChecker<FirVariableAssignment>> getVariableAssignmentCheckers() {
                    if (LOOKUP == null) return Set.of();
                    return Set.of(new FirExpressionChecker<>(MppCheckerKind.Common) {
                        @Override public void check(CheckerContext context, DiagnosticReporter reporter,
                                                    FirVariableAssignment assignment) {
                            var source = assignment.getSource();
                            if (source == null) return;
                            var left = assignment.getLValue();
                            if (source.getKind() == KtRealSourceElementKind.INSTANCE
                                    && left instanceof FirPropertyAccessExpression access) {
                                reportPropertyWrite(context, assignment, access, BinarySourceLookup.Access.PROPERTY_WRITE);
                            } else if ((source.getKind() instanceof KtFakeSourceElementKind.DesugaredAugmentedAssign
                                        || source.getKind() instanceof KtFakeSourceElementKind.DesugaredIncrementOrDecrement)
                                    && left instanceof FirDesugaredAssignmentValueReferenceExpression reference
                                    && reference.getExpressionRef().getValue() instanceof FirPropertyAccessExpression access) {
                                reportPropertyWrite(context, assignment, access, BinarySourceLookup.Access.COMPOUND_WRITE);
                            }
                        }
                    });
                }
            };
        }
    }

    private record ImportToken(boolean alias, int owners) {}

    private static void reportImportLookup(CheckerContext context, FirFile file) {
        if (!isLookupBuffer(context)) return;
        var session = context.getSession();
        for (var item : file.getImports()) {
            if (!(item instanceof FirResolvedImport resolved) || resolved.isAllUnder()) continue;
            var selected = importLookupToken(context, resolved);
            if (selected == null) continue;
            var name = resolved.getImportedName();
            if (name == null) return;
            var importedName = resolved.getAliasName() == null ? name : resolved.getAliasName();
            for (var other : file.getImports()) {
                if (other == resolved || other.isAllUnder()) continue;
                var otherName = other.getAliasName();
                if (otherName == null && other.getImportedFqName() != null) {
                    otherName = other.getImportedFqName().shortNameOrSpecial();
                }
                if (importedName.equals(otherName)) return;
            }
            // Ask the same explicit importing scope as the compiler. It can
            // see nested classifiers and distinguishes them from named callables.
            var scope = new FirExplicitSimpleImportingScope(List.of(resolved), session, context.getScopeSession());
            Set<FirBasedSymbol<?>> candidates = new HashSet<>();
            scope.processClassifiersByNameWithSubstitution(importedName, (symbol, substitution) -> {
                candidates.add(symbol);
                return Unit.INSTANCE;
            });
            scope.processFunctionsByName(importedName, symbol -> {
                candidates.add(symbol);
                return Unit.INSTANCE;
            });
            scope.processPropertiesByName(importedName, symbol -> {
                candidates.add(symbol);
                return Unit.INSTANCE;
            });
            var enumEntry = scope.findEnumEntryWithoutResolution(importedName);
            if (enumEntry != null) candidates.add(enumEntry);
            // Imports have no call arguments to choose an overload.
            if (candidates.size() != 1) return;
            var symbol = candidates.iterator().next();
            var visibleName = selected.alias() ? importedName : name;
            if (symbol instanceof FirClassLikeSymbol<?> classifier) {
                reportImportedClassifier(context, file, resolved, classifier, visibleName, selected.owners());
                return;
            }
            if (symbol instanceof FirCallableSymbol<?> callable) {
                reportImportedCallable(context, file, resolved, callable, visibleName, selected.owners());
            }
            return;
        }
    }

    private static void reportImportedClassifier(CheckerContext context, FirFile file, FirResolvedImport resolved,
                                                   FirClassLikeSymbol<?> classifier, Name visibleName, int owners) {
        var id = classifier.getClassId();
        if (id.isLocal() || !id.asSingleFqName().equals(resolved.getImportedFqName())
                || !Objects.equals(id.getOuterClassId(), resolved.getResolvedParentClassId())
                || !visibleSourceImport(context, file, classifier)) return;
        if (owners > 0) {
            reportImportedOwner(context, file, id.getOuterClassId(), owners - 1);
            return;
        }
        System.out.println("GODOT_K2_IMPORT_CANDIDATE");
        reportSourceClassifier(context, classifier, visibleName);
    }

    private static void reportImportedCallable(CheckerContext context, FirFile file, FirResolvedImport resolved,
                                                 FirCallableSymbol<?> callable, Name visibleName, int owners) {
        var owner = resolved.getResolvedParentClassId();
        var imported = FirAbstractImportingScopeKt.getImportedFromObjectOrStaticData(callable.getFir());
        if (imported != null) {
            // K2 builds a scope-local wrapper for a singleton import. Its
            // original declaration and explicit owner still have to agree.
            if (owner == null || !owner.equals(imported.getObjectClassId())) return;
            callable = imported.getOriginal().getSymbol();
        }
        int kind;
        if (callable instanceof FirNamedFunctionSymbol) {
            kind = 1;
        } else if (callable instanceof FirPropertySymbol) {
            kind = 4;
        } else if (callable instanceof FirEnumEntrySymbol) {
            kind = 5;
        } else {
            return;
        }
        var id = callable.getCallableId();
        if (id == null || id.isLocal() || !Objects.equals(id.getClassId(), owner)
                || !id.asSingleFqName().equals(resolved.getImportedFqName())
                || !visibleSourceImport(context, file, callable)) return;
        if (owner == null) {
            if (owners != 0 || resolved.getRelativeParentClassName() != null) return;
        } else {
            var declaring = FirSymbolProviderKt.getSymbolProvider(context.getSession()).getClassLikeSymbolByClassId(owner);
            if (!(declaring instanceof FirRegularClassSymbol klass) || !visibleSourceImport(context, file, klass)
                    || klass.getClassKind() != (kind == 5 ? ClassKind.ENUM_CLASS : ClassKind.OBJECT)) return;
            // A qualified import uses the literal declaring singleton or enum.
            // A proxy for an inherited member or an implicit companion is not its source owner.
            if (owners > 0) {
                reportImportedOwner(context, file, owner, owners - 1);
                return;
            }
        }
        System.out.println("GODOT_K2_IMPORT_CANDIDATE");
        reportMember(context, callable, visibleName, kind);
    }

    private static void reportImportedOwner(CheckerContext context, FirFile file, ClassId owner, int depth) {
        while (owner != null && depth > 0) {
            owner = owner.getOuterClassId();
            depth--;
        }
        if (owner == null) return;
        // Package tokens have no enclosing ClassId. A typealias keeps its
        // own declaration instead of navigating into the expanded type.
        var symbol = FirSymbolProviderKt.getSymbolProvider(context.getSession()).getClassLikeSymbolByClassId(owner);
        if (symbol == null || !visibleSourceImport(context, file, symbol)) return;
        System.out.println("GODOT_K2_IMPORT_CANDIDATE");
        reportSourceClassifier(context, symbol, owner.getShortClassName());
    }

    private static boolean visibleSourceImport(CheckerContext context, FirFile file, FirBasedSymbol<?> symbol) {
        var session = context.getSession();
        return symbol.getOrigin().getFromSource() && symbol.getSource() != null
                && FirVisibilityCheckerKt.isVisible(FirVisibilityCheckerKt.getVisibilityChecker(session),
                        symbol, session, file.getSymbol(), List.of(), null, true);
    }

    private static ImportToken importLookupToken(CheckerContext context, FirResolvedImport resolved) {
        var source = resolved.getSource();
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.IMPORT_DIRECTIVE) return null;
        var tree = source.getTreeStructure();
        var node = source.getLighterASTNode();
        int offset = source.getStartOffset() - tree.getStartOffset(node);
        return withSyntaxChildren(tree, node, children -> {
            for (var child : children) {
                if (child.getTokenType() == KtNodeTypes.IMPORT_ALIAS && withSyntaxChildren(tree, child, parts -> parts.stream().anyMatch(
                        part -> part.getTokenType() == KtTokens.IDENTIFIER && matchesImportLeaf(context, tree, part, offset)))) {
                    return new ImportToken(true, 0);
                }
                var owners = importOwnerDistance(context, tree, child, offset, 0);
                if (owners >= 0) return new ImportToken(false, owners);
            }
            return null;
        });
    }

    private static int importOwnerDistance(CheckerContext context, FlyweightCapableTreeStructure<LighterASTNode> tree,
                                            LighterASTNode node, int offset, int owners) {
        if (node.getTokenType() == KtNodeTypes.REFERENCE_EXPRESSION) {
            return matchesImportLeaf(context, tree, node, offset) ? owners : -1;
        }
        if (owners >= 32 || node.getTokenType() != KtNodeTypes.DOT_QUALIFIED_EXPRESSION) return -1;
        return withSyntaxChildren(tree, node, parts -> {
            if (parts.size() < 3) return -1;
            var selector = parts.get(parts.size() - 1);
            if (selector.getTokenType() != KtNodeTypes.REFERENCE_EXPRESSION) return -1;
            if (matchesImportLeaf(context, tree, selector, offset)) return owners;
            return importOwnerDistance(context, tree, parts.get(0), offset, owners + 1);
        });
    }

    private static boolean matchesImportLeaf(CheckerContext context, FlyweightCapableTreeStructure<LighterASTNode> tree,
                                             LighterASTNode leaf, int offset) {
        return matchesLookup(context, offset + tree.getStartOffset(leaf), offset + tree.getEndOffset(leaf));
    }

    private static void reportTypeLookup(CheckerContext context, FirResolvedTypeRef ref) {
        reportTypeLookup(context, ref, null);
    }

    private static void reportTypeLookup(CheckerContext context, FirResolvedTypeRef ref, FirAnnotationCall annotation) {
        if (!isLookupBuffer(context) || ref instanceof FirErrorTypeRef || ref.getConeType() instanceof ConeErrorType
                || !(ref.getDelegatedTypeRef() instanceof FirUserTypeRef user) || user.getQualifier().isEmpty()) return;
        var parts = user.getQualifier();
        int selected = parts.size() - 1;
        if (QUALIFIED_NAVIGATION) {
            while (selected >= 0 && !matchesLookup(context, parts.get(selected).getSource())) selected--;
            if (selected < 0) return;
        } else if (!matchesLookup(context, parts.get(selected).getSource())) {
            return;
        }
        var part = parts.get(selected);
        if (!isRealTypeQualifier(part)) return;
        // Preserve the alias symbol the user wrote when FIR carries its expanded type.
        var original = AbbreviatedTypeAttributeKt.getAbbreviatedTypeOrSelf(ref.getConeType());
        if (original instanceof ConeTypeParameterType type) {
            if (annotation == null && parts.size() == 1) {
                reportSourceTypeParameter(context, type.getLookupTag().getSymbol(), part.getName());
            }
            return;
        }
        if (!(original instanceof ConeClassLikeType type) || type instanceof ConeErrorType) return;
        var id = type.getLookupTag().getClassId();
        if (id.isLocal()) {
            // Local classes have no provider entry by ClassId. FIR binds their lookup tag directly
            // to the lexical declaration, even when an outer classifier has the same name.
            if (!COMPLETE_SOURCE_SCOPE || annotation != null || parts.size() != 1) return;
            var local = ToSymbolUtilsKt.toClassSymbol(context, type);
            if (!(local instanceof FirRegularClassSymbol named) || !named.getClassId().isLocal()
                    || !named.getName().equals(part.getName()) || !named.getOrigin().getFromSource()) return;
            var declaration = named.getSource();
            if (declaration == null || declaration.getKind() != KtRealSourceElementKind.INSTANCE
                    || declaration.getElementType() != KtNodeTypes.CLASS) return;
            System.out.println("GODOT_K2_LOCAL_CLASS_TYPE_CANDIDATE");
            reportSourceLocation(context.getContainingFileSymbol().getFir(), declaration, part.getName(), 0);
            return;
        }
        if (selected < parts.size() - 1) {
            id = qualifiedTypePrefix(context, parts, selected, id);
            if (id == null) return;
        }
        var symbol = FirSymbolProviderKt.getSymbolProvider(context.getSession()).getClassLikeSymbolByClassId(id);
        if (annotation != null) {
            if (symbol == null || !symbol.getOrigin().getFromSource() || symbol.getSource() == null) return;
            if (symbol instanceof FirTypeAliasSymbol) {
                // FIR can resolve an alias before Kotlin rejects its annotation target or arguments.
                System.out.println("GODOT_K2_ANNOTATION_ALIAS_CANDIDATE");
            } else {
                // A recovered type can still have a real source declaration even if the annotation is invalid.
                var source = annotation.getSource();
                if (source == null) return;
                System.out.println("GODOT_K2_CALL_SPAN " + source.getStartOffset() + " " + source.getEndOffset());
            }
        }
        reportSourceClassifier(context, symbol, part.getName());
    }

    private static void reportConstraintParameter(CheckerContext context, FirTypeParameter parameter) {
        if (!isLookupBuffer(context)) return;
        var name = parameter.getSymbol().getName();
        for (var bound : parameter.getBounds()) {
            if (!(bound instanceof FirResolvedTypeRef ref) || ref instanceof FirErrorTypeRef
                    || ref.getConeType() instanceof ConeErrorType) continue;
            var source = ref.getSource();
            if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                    || source.getElementType() != KtNodeTypes.TYPE_REFERENCE) continue;
            var tree = source.getTreeStructure();
            var node = source.getLighterASTNode();
            var constraint = tree.getParent(node);
            if (constraint == null || constraint.getTokenType() != KtNodeTypes.TYPE_CONSTRAINT) continue;
            int offset = source.getStartOffset() - tree.getStartOffset(node);
            // FIR attaches a where bound to its exact parameter. Its sibling reference is the authored left-hand token.
            var matched = withSyntaxChildren(tree, constraint, children -> children.stream().anyMatch(child ->
                    child.getTokenType() == KtNodeTypes.REFERENCE_EXPRESSION
                            && name.asString().contentEquals(tree.toString(child))
                            && matchesLookup(context, offset + tree.getStartOffset(child), offset + tree.getEndOffset(child))));
            if (Boolean.TRUE.equals(matched)) {
                reportSourceTypeParameter(context, parameter.getSymbol(), name);
                return;
            }
        }
    }

    private static void reportSourceTypeParameter(CheckerContext context, FirTypeParameterSymbol parameter,
                                                   Name visibleName) {
        var source = parameter.getSource();
        if ((!COMPLETE_SOURCE_SCOPE && !SCOPED_OWNER_TYPE_LOOKUP) || !parameter.getName().equals(visibleName) || !parameter.getOrigin().getFromSource()
                || source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.TYPE_PARAMETER) return;
        var owner = parameter.getContainingDeclarationSymbol();
        FirFile file;
        if (owner instanceof FirClassLikeSymbol<?> classifier) {
            var id = classifier.getClassId();
            file = id.isLocal() ? context.getContainingFileSymbol().getFir()
                    : FirProviderKt.getFirProvider(context.getSession()).getFirClassifierContainerFileIfAny(id);
        } else if (owner instanceof FirCallableSymbol<?> callable) {
            file = declarationFile(context, callable);
        } else {
            return;
        }
        // A bounded PSI owner proof may publish only the active class's actual type parameter.
        if (!COMPLETE_SOURCE_SCOPE && (!(owner instanceof FirClassLikeSymbol<?>)
                || file != context.getContainingFileSymbol().getFir())) return;
        // Some invalid type applications retain the original parameter symbol during recovery.
        System.out.println("GODOT_K2_TYPE_PARAMETER_CANDIDATE");
        reportSourceLocation(file, source, visibleName, 0);
    }

    private static void reportSourceClassifier(CheckerContext context, FirClassLikeSymbol<?> symbol, Name visibleName) {
        reportSourceClassifier(context, symbol, visibleName, 0);
    }

    private static void reportSourceClassifier(CheckerContext context, FirClassLikeSymbol<?> symbol, Name visibleName, int kind) {
        if (symbol == null || symbol.getClassId().isLocal() || !symbol.getOrigin().getFromSource()
                || symbol.getSource() == null) return;
        var file = FirProviderKt.getFirProvider(context.getSession()).getFirClassifierContainerFileIfAny(symbol.getClassId());
        reportSourceLocation(file, symbol.getSource(), visibleName, kind);
    }

    private static void reportSourceLocation(FirFile file, KtSourceElement declaration, Name visibleName, int kind) {
        if (file == null || file.getSourceFile() == null || file.getSourceFileLinesMapping() == null) return;
        var filename = file.getSourceFile().getName();
        if (!BUFFER.matcher(filename).matches()) return;
        var line = file.getSourceFileLinesMapping().getLineByOffset(declarationNameOffset(declaration)) + 1;
        System.out.println("GODOT_K2_MEMBER " + kind + " " + memberWireName(visibleName) + " " + filename + " " + line);
    }

    private static void reportNamedArgumentLookup(CheckerContext context, FirFunctionCall call) {
        if (!isLookupBuffer(context) || !(call.getCalleeReference() instanceof FirResolvedNamedReference reference)
                || reference instanceof FirResolvedErrorReference || call.getConeTypeOrNull() == null
                || call.getConeTypeOrNull() instanceof ConeErrorType || !call.getNonFatalDiagnostics().isEmpty()) return;
        // Only the authored named argument can identify a parameter of an implicit invoke.
        // The receiver's coordinate is handled by the property/variable access checker.
        var validation = call instanceof FirImplicitInvokeCall ? "GODOT_K2_IMPLICIT_INVOKE_ARGUMENT_CANDIDATE" : null;
        reportResolvedArgumentLabel(context, call.getArgumentList(), validation);
    }

    private static void reportResolvedArgumentLabel(CheckerContext context, FirArgumentList arguments,
                                                    String cleanCompileCandidate) {
        if (!(arguments instanceof FirResolvedArgumentList resolved)
                || resolved instanceof FirResolvedArgumentListForErrorCall) return;
        for (var original : resolved.getOriginalArgumentList().getArguments()) {
            if (!(original instanceof FirNamedArgumentExpression named) || !matchesArgumentLabel(context, named.getSource())) continue;
            // K2 strips the named wrapper from its mapping. It holds the same expression directly,
            // except for a vararg array lowered to a named spread in its parameter's group.
            var mapped = resolved.getMapping().get(named.getExpression());
            if (mapped == null) {
                var vararg = namedVarargParameter(resolved, named);
                if (vararg != null) reportArgumentLabel(context, named.getName(), vararg,
                        "GODOT_K2_NAMED_VARARG_ARGUMENT_CANDIDATE");
            } else if (mapped.getName().equals(named.getName())) {
                reportArgumentLabel(context, named.getName(), mapped.getSymbol(), cleanCompileCandidate);
            }
            return;
        }
    }

    private static FirValueParameterSymbol namedVarargParameter(FirResolvedArgumentList resolved,
                                                                FirNamedArgumentExpression named) {
        FirValueParameterSymbol selected = null;
        for (var entry : resolved.getMapping().entrySet()) {
            var parameter = entry.getValue();
            if (!parameter.isVararg() || !parameter.getName().equals(named.getName())
                    || !(entry.getKey() instanceof FirVarargArgumentsExpression group) || group.getArguments().size() != 1
                    || !(group.getArguments().get(0) instanceof FirSpreadArgumentExpression spread)
                    || !spread.isNamed() || spread.getExpression() != named.getExpression()
                    || !Objects.equals(spread.getSource(), named.getSource())) continue;
            if (selected != null) return null;
            selected = parameter.getSymbol();
        }
        return selected;
    }

    private static void reportAnnotationArgumentLookup(CheckerContext context, FirAnnotationCall annotation) {
        if (!isLookupBuffer(context) || !(annotation.getCalleeReference() instanceof FirResolvedNamedReference reference)
                || reference instanceof FirResolvedErrorReference
                || !(reference.getResolvedSymbol() instanceof FirConstructorSymbol constructor)) return;
        var alias = TypeAliasConstructorsSubstitutingScopeKt.getTypeAliasConstructorInfo(constructor);
        var sourceConstructor = alias == null ? constructor : alias.getOriginalConstructor().getSymbol();
        for (var entry : annotation.getArgumentMapping().getMapping().entrySet()) {
            var name = entry.getKey();
            var expression = entry.getValue();
            var source = expression.getSource();
            if (source == null) continue;
            var grouped = expression instanceof FirVarargArgumentsExpression;
            var tree = source.getTreeStructure();
            var node = source.getLighterASTNode();
            LighterASTNode argument;
            if (grouped) {
                // FIR flattens named arrays, even empty arrays, into operands. The synthetic
                // group still points at the single whole authored argument and its label.
                if (!(source.getKind() instanceof KtFakeSourceElementKind.VarargArgument)
                        || source.getElementType() != KtNodeTypes.VALUE_ARGUMENT
                        || source.getEndOffset() - source.getStartOffset()
                            != tree.getEndOffset(node) - tree.getStartOffset(node)) continue;
                argument = node;
            } else {
                if (source.getKind() != KtRealSourceElementKind.INSTANCE) continue;
                argument = tree.getParent(node);
            }
            // The annotation mapping contains values instead of FirNamedArgumentExpression wrappers.
            // Match the written label immediately around the exact mapped value, excluding positional arguments.
            if (argument == null || argument.getTokenType() != KtNodeTypes.VALUE_ARGUMENT) continue;
            int offset = source.getStartOffset() - tree.getStartOffset(node);
            var exact = withSyntaxChildren(tree, argument, children -> children.stream().anyMatch(child -> {
                if (child.getTokenType() != KtNodeTypes.VALUE_ARGUMENT_NAME
                        || !matchesLookup(context, offset + tree.getStartOffset(child), offset + tree.getEndOffset(child))) {
                    return false;
                }
                // FIR uses the semantic name while the exact syntax leaf includes any enclosing backticks.
                var authored = tree.toString(child);
                return name.asString().contentEquals(authored) || ("`" + name.asString() + "`").contentEquals(authored);
            }));
            if (!Boolean.TRUE.equals(exact)) continue;
            for (var parameter : sourceConstructor.getValueParameterSymbols()) {
                if (name.equals(parameter.getName()) && (!grouped || parameter.isVararg())) {
                    reportArgumentLabel(context, name, parameter, "GODOT_K2_ANNOTATION_ARGUMENT_CANDIDATE");
                    return;
                }
            }
        }
    }

    private static void reportArgumentLabel(CheckerContext context, Name name, FirValueParameterSymbol parameter,
                                            String cleanCompileCandidate) {
        if (parameter.getContainingDeclarationSymbol() instanceof FirFunctionSymbol<?> selected) {
            if (ClassMembersKt.isIntersectionOverride(selected)) return;
            FirFunctionSymbol<?> original = selected;
            if (selected instanceof FirConstructorSymbol constructor) {
                var alias = TypeAliasConstructorsSubstitutingScopeKt.getTypeAliasConstructorInfo(constructor);
                if (alias != null && alias.getTypeAliasSymbol().getOrigin().getFromSource()) {
                    original = alias.getOriginalConstructor().getSymbol();
                    cleanCompileCandidate = "GODOT_K2_CONSTRUCTOR_ALIAS_ARGUMENT_CANDIDATE";
                }
            }
            if (original == selected && ClassMembersKt.isSubstitutionOverride(selected)) {
                cleanCompileCandidate = "GODOT_K2_INHERITED_ARGUMENT_CANDIDATE";
            }
            for (int depth = 0; ClassMembersKt.isSubstitutionOverride(original); depth++) {
                var base = ClassMembersKt.getOriginalForSubstitutionOverrideAttr(original.getFir());
                if (depth >= 32 || base == null || base.getSymbol() == original) return;
                original = base.getSymbol();
            }
            if (original != selected) {
                if (!COMPLETE_SOURCE_SCOPE || ClassMembersKt.isIntersectionOverride(original)) return;
                var selectedParameters = selected.getValueParameterSymbols();
                var sourceParameters = original.getValueParameterSymbols();
                var slot = selectedParameters.indexOf(parameter);
                if (slot < 0 || selectedParameters.size() != sourceParameters.size()) return;
                // The substituted types may differ, but the ordinal and the authored label must agree.
                parameter = sourceParameters.get(slot);
                if (!name.equals(parameter.getName())) return;
            }
            if (original instanceof FirNamedFunctionSymbol copy
                    && copy.getOrigin() instanceof FirDeclarationOrigin.Synthetic.DataClassMember
                    && copy.getName().asString().equals("copy")) {
                parameter = dataCopyParameter(context, copy, parameter);
                if (parameter == null) return;
                cleanCompileCandidate = "GODOT_K2_DATA_COPY_ARGUMENT_CANDIDATE";
            }
            if (original.getResolvedStatus().isSuspend()) {
                if (!COMPLETE_SOURCE_SCOPE) return;
                // FIR can map a label even when the enclosing coroutine context forbids the call.
                cleanCompileCandidate = SUSPEND_CALL_CANDIDATE;
            }
        }
        if (!parameter.getOrigin().getFromSource() || !hasExplicitParameterSource(parameter)
                || !(parameter.getContainingDeclarationSymbol() instanceof FirCallableSymbol<?> owner)
                || !owner.getOrigin().getFromSource()) return;
        if (ARGUMENT_LABEL_PROOF) {
            System.out.println("GODOT_K2_ARGUMENT_LABEL " + memberWireName(name));
        }
        if (cleanCompileCandidate != null) System.out.println(cleanCompileCandidate);
        reportSourceLocation(declarationFile(context, owner), parameter.getSource(), name, 0);
    }

    private static FirValueParameterSymbol dataCopyParameter(CheckerContext context, FirNamedFunctionSymbol copy,
                                                               FirValueParameterSymbol selected) {
        var id = copy.getCallableId().getClassId();
        if (!COMPLETE_SOURCE_SCOPE || id == null || id.isLocal()) return null;
        var owner = FirSymbolProviderKt.getSymbolProvider(context.getSession()).getClassLikeSymbolByClassId(id);
        if (!(owner instanceof FirRegularClassSymbol dataClass) || !dataClass.getOrigin().getFromSource()
                || !dataClass.getResolvedStatus().isData()) return null;
        var constructors = dataClass.getDeclarationSymbols().stream()
                .filter(symbol -> symbol instanceof FirConstructorSymbol constructor && constructor.isPrimary())
                .map(FirConstructorSymbol.class::cast).toList();
        if (constructors.size() != 1) return null;
        var parameters = constructors.get(0).getValueParameterSymbols();
        var generated = copy.getValueParameterSymbols();
        var slot = generated.indexOf(selected);
        if (slot < 0 || generated.size() != parameters.size()) return null;
        // The selected generated member must mirror this primary constructor's authored parameters.
        for (int i = 0; i < parameters.size(); i++) {
            if (!parameters.get(i).getName().equals(generated.get(i).getName())) return null;
        }
        return parameters.get(slot);
    }

    private static boolean matchesArgumentLabel(CheckerContext context, KtSourceElement source) {
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.VALUE_ARGUMENT) return false;
        var tree = source.getTreeStructure();
        var node = source.getLighterASTNode();
        int offset = source.getStartOffset() - tree.getStartOffset(node);
        return withSyntaxChildren(tree, node, children -> children.stream().anyMatch(child ->
                child.getTokenType() == KtNodeTypes.VALUE_ARGUMENT_NAME
                        && matchesLookup(context, offset + tree.getStartOffset(child), offset + tree.getEndOffset(child))));
    }

    private static void reportExpressionQualifierLookup(CheckerContext context, FirQualifiedAccessExpression access) {
        if (!(access.getExplicitReceiver() instanceof FirResolvedQualifier receiver) || !isLookupBuffer(context)
                || !(access.getCalleeReference() instanceof FirResolvedNamedReference reference)
                || reference instanceof FirResolvedErrorReference || access.getConeTypeOrNull() == null
                || access.getConeTypeOrNull() instanceof ConeErrorType || !access.getNonFatalDiagnostics().isEmpty()) return;
        // FIR carries a resolved source owner for each explicit receiver prefix. In a companion
        // access the selected token still names that owner, not its implicit companion receiver.
        for (int depth = 0; receiver != null && depth < 32; receiver = receiver.getExplicitParent(), depth++) {
            if (receiver instanceof FirErrorResolvedQualifier) return;
            var name = expressionQualifierToken(context, receiver.getSource());
            if (name != null) {
                reportSourceClassifier(context, receiver.getQualifierSymbol(), name);
                return;
            }
        }
    }

    private static Name expressionQualifierToken(CheckerContext context, KtSourceElement source) {
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE) return null;
        var node = source.getLighterASTNode();
        var tree = source.getTreeStructure();
        if (source.getElementType() == KtNodeTypes.REFERENCE_EXPRESSION) {
            return matchesLookup(context, source) ? expressionQualifierName(tree.toString(node).toString()) : null;
        }
        if (source.getElementType() != KtNodeTypes.DOT_QUALIFIED_EXPRESSION) return null;
        // The receiver source spans the whole prefix. Match only its own selector syntax node,
        // never the preceding qualifier or package text within that span.
        int offset = source.getStartOffset() - tree.getStartOffset(node);
        return withSyntaxChildren(tree, node, children -> {
            if (children.isEmpty()) return null;
            var selector = children.get(children.size() - 1);
            if (selector.getTokenType() != KtNodeTypes.REFERENCE_EXPRESSION || !matchesLookup(context,
                    offset + tree.getStartOffset(selector), offset + tree.getEndOffset(selector))) return null;
            return expressionQualifierName(tree.toString(selector).toString());
        });
    }

    private static Name expressionQualifierName(String spelling) {
        if (spelling.length() > 2 && spelling.startsWith("`") && spelling.endsWith("`")) {
            spelling = spelling.substring(1, spelling.length() - 1);
        }
        return IDENTIFIER.matcher(spelling).matches() ? Name.identifier(spelling) : null;
    }

    private static boolean isRealTypeQualifier(FirQualifierPart part) {
        var token = part.getSource();
        return token != null && token.getKind() == KtRealSourceElementKind.INSTANCE
                && token.getElementType() == KtNodeTypes.REFERENCE_EXPRESSION;
    }

    private static ClassId qualifiedTypePrefix(CheckerContext context, List<FirQualifierPart> parts,
                                               int selected, ClassId resolved) {
        int firstClass = Math.max(0, parts.size() - resolved.getRelativeClassName().pathSegments().size());
        if (selected < firstClass) return null;
        if (firstClass > 0) {
            var packages = resolved.getPackageFqName().pathSegments();
            if (firstClass != packages.size()) return null;
            for (int i = 0; i < firstClass; i++) {
                if (!parts.get(i).getName().equals(packages.get(i))) return null;
            }
        }
        // FIR resolved the entire type. Only the literal class suffix can be read back from its ID.
        // At the start of an unqualified chain, a unique resolved import can prove an alias.
        ClassId target = null;
        ClassId owner = resolved;
        for (int i = parts.size() - 1; i >= firstClass; i--) {
            var part = parts.get(i);
            if (owner == null || !isRealTypeQualifier(part)) return null;
            if (!part.getName().equals(owner.getShortClassName())
                    && (i != 0 || !matchesImportedClassAlias(context, part, owner))) return null;
            if (i == selected) target = owner;
            owner = owner.getOuterClassId();
        }
        return target;
    }

    private static boolean matchesImportedClassAlias(CheckerContext context, FirQualifierPart part, ClassId owner) {
        return matchesImportedClassName(context, part.getName(), owner, true);
    }

    private static boolean matchesImportedClassName(CheckerContext context, Name written, ClassId owner, boolean aliasOnly) {
        var file = context.getContainingFileSymbol();
        if (file == null) return false;
        FirResolvedImport match = null;
        for (var item : file.getFir().getImports()) {
            var visible = item.getAliasName();
            if (!aliasOnly && visible == null && !item.isAllUnder() && item.getImportedFqName() != null) {
                visible = item.getImportedFqName().shortNameOrSpecial();
            }
            if (!written.equals(visible)) continue;
            if (match != null || !(item instanceof FirResolvedImport resolved) || resolved.isAllUnder()) return false;
            match = resolved;
        }
        return match != null && owner.getPackageFqName().equals(match.getPackageFqName())
                && owner.getShortClassName().equals(match.getImportedName())
                && Objects.equals(owner.getOuterClassId(), match.getResolvedParentClassId());
    }

    private static void reportPackageSourceProof(CheckerContext context, FirNamedReference reference) {
        if (!COMPLETE_SOURCE_SCOPE) return;
        var callable = exactLookup(context, reference);
        if ((!(callable instanceof FirNamedFunctionSymbol) && !(callable instanceof FirPropertySymbol))
                || !callable.getOrigin().getFromSource() || callable.getFir().getReceiverParameter() != null) return;
        var id = callable.getCallableId();
        if (!id.isLocal() && id.getClassId() == null && id.getPackageName().asString().equals(PACKAGE_SOURCE)) {
            System.out.println("GODOT_K2_PACKAGE_SOURCE_CONFIRMED " + memberWireName(reference.getName()));
        }
    }

    private static void reportStandardLazyCall(CheckerContext context, FirFunctionCall call) {
        if (!isLookupBuffer(context) || !(call.getCalleeReference() instanceof FirResolvedNamedReference reference)
                || reference instanceof FirResolvedErrorReference
                || !(reference.getResolvedSymbol() instanceof FirNamedFunctionSymbol function)
                || function.getOrigin().getFromSource()) return;
        var id = function.getCallableId();
        var source = call.getSource();
        if (id == null || id.isLocal() || id.getClassId() != null || !"kotlin.lazy".equals(id.asSingleFqName().asString())
                || source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || function.getFir().getReceiverParameter() != null) return;
        var parameters = function.getValueParameterSymbols();
        if (parameters.size() != 1 || !(parameters.get(0).getResolvedReturnType() instanceof ConeClassLikeType initializer)
                || !"kotlin.Function0".equals(initializer.getLookupTag().getClassId().asSingleFqName().asString())) return;
        System.out.println("GODOT_K2_STANDARD_LAZY " + source.getStartOffset() + " " + source.getEndOffset());
    }

    private static boolean resolvedArgumentTypes(CheckerContext context, FirFunctionCall call) {
        var arguments = call.getArgumentList().getArguments();
        if (arguments.isEmpty()) return true;
        var pending = new java.util.ArrayDeque<ConeKotlinType>();
        var seen = new java.util.IdentityHashMap<ConeKotlinType, Boolean>();
        for (var argument : arguments) {
            var type = argument.getConeTypeOrNull();
            if (type == null) return false;
            pending.add(type);
        }
        // Visit both written and expanded parameters. Aliases can introduce nested
        // errors even when their outer classifier and the recovered call are valid.
        while (!pending.isEmpty()) {
            var type = pending.removeLast();
            if (seen.put(type, Boolean.TRUE) != null) continue;
            if (type instanceof ConeErrorType || seen.size() > 4096) return false;
            var expanded = TypeExpansionUtilsKt.fullyExpandedType(context, type);
            if (expanded != type) pending.add(expanded);
            for (var projection : type.getTypeArguments()) {
                // A star has no underlying argument to resolve.
                if (projection instanceof ConeKotlinTypeProjection typed) pending.add(typed.getType());
            }
        }
        return true;
    }

    private static void reportFunctionLookup(CheckerContext context, FirFunctionCall call) {
        var reference = call.getCalleeReference();
        var symbol = exactLookup(context, reference);
        if (!(symbol instanceof FirNamedFunctionSymbol) && !(symbol instanceof FirConstructorSymbol)) return;
        // A broken alias may be diagnosed only in another source file. FIR recovery
        // still selects the narrowest overload when the argument has an error type.
        if (!resolvedArgumentTypes(context, call)) return;
        if (symbol.getResolvedStatus().isSuspend()) {
            if (!COMPLETE_SOURCE_SCOPE && !SCOPED_EFFECT_LOOKUP) return;
            System.out.println(SUSPEND_CALL_CANDIDATE);
        }
        var source = call.getSource();
        var receiver = call.getExplicitReceiver();
        var receiverSource = receiver == null ? null : receiver.getSource();
        int start = source == null ? -1 : source.getStartOffset();
        if (receiverSource != null) start = Math.min(start, receiverSource.getStartOffset());
        int end = source == null ? -1 : source.getEndOffset();
        // Match compiler-reported errors to this exact input after diagnostics finish.
        // A recovered FIR symbol can otherwise look resolved while an argument has no type.
        System.out.println("GODOT_K2_CALL_SPAN " + start + " " + end);
        reportLookup(context, reference, source, BinarySourceLookup.Access.CALL);
    }

    private static void reportPropertyWrite(CheckerContext context, FirVariableAssignment assignment,
                                            FirPropertyAccessExpression access, BinarySourceLookup.Access write) {
        var reference = access.getCalleeReference();
        var symbol = exactLookup(context, reference);
        boolean writable = symbol instanceof FirPropertySymbol property && property.isVar()
                || symbol instanceof FirBackingFieldSymbol backing && backing.getPropertySymbol().isVar();
        if (!writable) return;
        var assigned = assignment.getRValue().getConeTypeOrNull();
        var target = assignment.getLValue().getConeTypeOrNull();
        if (assigned == null || assigned instanceof ConeErrorType || target == null || target instanceof ConeErrorType) return;

        // A resolved LHS may coexist with an invalid assignment. Use the compiler's local checks
        // so unrelated errors in the buffer do not hide a valid destination.
        var diagnostics = new DiagnosticsCollectorImpl();
        FirAssignmentTypeMismatchChecker.INSTANCE.check(context, diagnostics, assignment);
        FirReassignmentAndInvisibleSetterChecker.INSTANCE.check(context, diagnostics, assignment);
        if (diagnostics.getHasErrors()) return;
        if (SCOPED_SOURCE_WRITE_LOOKUP && symbol instanceof FirPropertySymbol property && property.getOrigin().getFromSource()) {
            reportScopedSourceWrite(context, property, reference.getName());
            return;
        }
        reportLookup(context, reference, assignment.getSource(), write);
    }

    private static void reportScopedSourceWrite(CheckerContext context, FirPropertySymbol selected, Name visibleName) {
        var original = authoredWriteSymbol(selected);
        if (!(original instanceof FirPropertySymbol property) || ClassMembersKt.isDelegated(property)
                || ClassMembersKt.isIntersectionOverride(property)) return;
        var source = property.getSource();
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.PROPERTY) return;
        var file = declarationFile(context, property);
        if (file == null || file.getSourceFile() == null || file.getSourceFileLinesMapping() == null) return;
        var fileName = file.getSourceFile().getName();
        if (!BUFFER.matcher(fileName).matches()) return;
        int bindingLine = file.getSourceFileLinesMapping().getLineByOffset(declarationNameOffset(source)) + 1;
        var setter = property.getFir().getSetter();
        if (property.getFir().getDelegate() != null) {
            var target = delegateSetter(setter);
            if (target == null) return;
            reportMember(context, target, visibleName, 4);
        } else {
            var accessor = setter == null ? null : setter.getSource();
            boolean explicit = accessor != null && accessor.getKind() == KtRealSourceElementKind.INSTANCE
                    && accessor.getElementType() == KtNodeTypes.PROPERTY_ACCESSOR;
            reportSourceLocation(file, explicit ? accessor : source, visibleName, 4);
        }
        System.out.println("GODOT_K2_SOURCE_WRITE " + fileName + " " + bindingLine);
    }

    private static FirNamedFunctionSymbol delegateSetter(FirPropertyAccessor setter) {
        var body = setter == null ? null : setter.getBody();
        if (body == null || body.getStatements().size() != 1) return null;
        var statement = body.getStatements().get(0);
        var expression = statement instanceof FirReturnExpression returned ? returned.getResult() : statement;
        if (!(expression instanceof FirFunctionCall call)
                || !(call.getCalleeReference() instanceof FirResolvedNamedReference reference)
                || reference instanceof FirResolvedErrorReference
                || !(reference.getResolvedSymbol() instanceof FirNamedFunctionSymbol resolved)) return null;
        var target = authoredWriteSymbol(resolved);
        return target instanceof FirNamedFunctionSymbol function && "setValue".equals(function.getName().asString())
                && function.getSource() != null
                && function.getSource().getKind() == KtRealSourceElementKind.INSTANCE ? function : null;
    }

    private static FirCallableSymbol<?> authoredWriteSymbol(FirCallableSymbol<?> symbol) {
        for (int depth = 0; depth < 32; depth++) {
            var base = ClassMembersKt.getOriginalForSubstitutionOverrideAttr(symbol.getFir());
            if (base == null || base.getSymbol() == symbol) {
                return symbol.getOrigin().getFromSource() ? symbol : null;
            }
            symbol = base.getSymbol();
        }
        return null;
    }

    private static boolean binaryInPlaceAssignment(CheckerContext context, FirPropertyAccessExpression access) {
        var symbol = exactLookup(context, access.getCalleeReference());
        if (!(symbol instanceof FirPropertySymbol property) || property.getOrigin().getFromSource()) return false;
        // Kotlin lowers an in-place augmented write to a real operator call on the
        // property's value. Only that exact read may bypass scoped setter reporting.
        return context.getCallsOrAssignments().stream().anyMatch(statement ->
                statement instanceof FirFunctionCall call && call.getExplicitReceiver() == access
                        && call.getCalleeReference() instanceof FirResolvedNamedReference reference
                        && !(reference instanceof FirResolvedErrorReference)
                        && switch (reference.getName().asString()) {
                            case "plusAssign", "minusAssign", "timesAssign", "divAssign", "remAssign" -> true;
                            default -> false;
                        });
    }

    private static boolean isAssignmentTarget(CheckerContext context, FirPropertyAccessExpression access) {
        // A write's LHS can also be visited as a property access. Let the assignment checker
        // own the coordinate so a rejected write cannot still surface as an ordinary read.
        for (var statement : context.getCallsOrAssignments()) {
            if (!(statement instanceof FirVariableAssignment assignment)) continue;
            var left = assignment.getLValue();
            if (left == access || left instanceof FirDesugaredAssignmentValueReferenceExpression reference
                    && reference.getExpressionRef().getValue() == access) return true;
        }
        return false;
    }

    private static void reportCallableReferenceDiagnosticSpan(CheckerContext context, KtSourceElement source) {
        if (source == null) {
            System.out.println("GODOT_K2_CALL_SPAN -1 -1");
            return;
        }
        var tree = source.getTreeStructure();
        var reference = source.getLighterASTNode();
        var expression = reference;
        int encloses = 0;
        LighterASTNode outer;
        while ((outer = enclosingCallableReferenceValue(tree, expression)) != null) {
            if (++encloses > 8) {
                System.out.println("GODOT_K2_CALL_SPAN -1 -1");
                return;
            }
            expression = outer;
        }
        var parent = tree.getParent(expression);
        var property = parent != null && parent.getTokenType() == KtNodeTypes.PROPERTY_ACCESSOR ? tree.getParent(parent) : null;
        int start = source.getStartOffset() + tree.getStartOffset(expression) - tree.getStartOffset(reference);
        int end = source.getEndOffset() + tree.getEndOffset(expression) - tree.getEndOffset(reference);
        var invocation = callableInvocationDiagnosticScope(tree, expression, parent);
        var scope = invocation == null ? callableArgumentDiagnosticScope(tree, expression) : invocation;
        if (scope != null) {
            start = source.getStartOffset() + tree.getStartOffset(scope) - tree.getStartOffset(reference);
            end = source.getEndOffset() + tree.getEndOffset(scope) - tree.getEndOffset(reference);
        } else if (property != null && property.getTokenType() == KtNodeTypes.PROPERTY) {
            start = source.getStartOffset() + tree.getStartOffset(property) - tree.getStartOffset(reference);
            end = source.getEndOffset() + tree.getEndOffset(property) - tree.getEndOffset(reference);
        } else if (parent != null && (parent.getTokenType() == KtNodeTypes.PROPERTY
                || parent.getTokenType() == KtNodeTypes.VALUE_PARAMETER
                || parent.getTokenType() == KtNodeTypes.FUN || parent.getTokenType() == KtNodeTypes.RETURN
                || isAssignmentRhs(tree, parent, tree.getStartOffset(expression)))) {
            // A contextual mismatch can be located at the assignment or return token,
            // before the resolved reference, while errors in other statements are unrelated.
            start = source.getStartOffset() + tree.getStartOffset(parent) - tree.getStartOffset(reference);
            if (parent.getTokenType() == KtNodeTypes.RETURN) {
                var target = callableReturnDiagnosticSource(context, start, end);
                if (target != null) {
                    var targetTree = target.getTreeStructure();
                    var targetNode = target.getLighterASTNode();
                    var targetScope = callableArgumentDiagnosticScope(targetTree, targetNode);
                    start = target.getStartOffset();
                    end = target.getEndOffset();
                    if (targetScope != null) {
                        start += targetTree.getStartOffset(targetScope) - targetTree.getStartOffset(targetNode);
                        end += targetTree.getEndOffset(targetScope) - targetTree.getEndOffset(targetNode);
                    }
                }
            }
        }
        System.out.println("GODOT_K2_CALL_SPAN " + start + " " + end);
    }

    private static LighterASTNode callableInvocationDiagnosticScope(FlyweightCapableTreeStructure<LighterASTNode> tree,
                                                                    LighterASTNode callee, LighterASTNode owner) {
        if (owner == null || tree.getStartOffset(owner) != tree.getStartOffset(callee)) return null;
        if (owner.getTokenType() == KtNodeTypes.CALL_EXPRESSION) {
            return withSyntaxChildren(tree, owner, children -> children.stream().anyMatch(child ->
                    (child.getTokenType() == KtNodeTypes.VALUE_ARGUMENT_LIST || child.getTokenType() == KtNodeTypes.LAMBDA_ARGUMENT)
                            && tree.getStartOffset(child) >= tree.getEndOffset(callee))) ? owner : null;
        }
        if (owner.getTokenType() != KtNodeTypes.DOT_QUALIFIED_EXPRESSION
                && owner.getTokenType() != KtNodeTypes.SAFE_ACCESS_EXPRESSION) return null;
        boolean selector = withSyntaxChildren(tree, owner, children -> children.stream().anyMatch(child ->
                child.getTokenType() == KtNodeTypes.CALL_EXPRESSION
                        && tree.getStartOffset(child) >= tree.getEndOffset(callee)
                        && tree.getEndOffset(child) == tree.getEndOffset(owner)
                        && withSyntaxChildren(tree, child, parts -> parts.stream().anyMatch(part ->
                                part.getTokenType() == KtNodeTypes.REFERENCE_EXPRESSION
                                        && tree.getStartOffset(part) == tree.getStartOffset(child)
                                        && "invoke".contentEquals(tree.toString(part))))));
        return selector ? owner : null;
    }

    private static LighterASTNode callableArgumentDiagnosticScope(FlyweightCapableTreeStructure<LighterASTNode> tree,
                                                       LighterASTNode expression) {
        var wrapper = tree.getParent(expression);
        for (int depth = 0; wrapper != null && depth < 8; depth++) {
            var type = wrapper.getTokenType();
            if (type != KtNodeTypes.PARENTHESIZED && type != KtNodeTypes.LABELED_EXPRESSION
                    && !(type == KtNodeTypes.LAMBDA_EXPRESSION && expression.getTokenType() == KtNodeTypes.FUNCTION_LITERAL)) break;
            expression = wrapper;
            wrapper = tree.getParent(expression);
        }
        if (wrapper == null) return null;
        LighterASTNode call;
        var operand = expression;
        if (wrapper.getTokenType() == KtNodeTypes.BINARY_EXPRESSION
                && withSyntaxChildren(tree, wrapper, children -> children.stream().anyMatch(child ->
                        child.getTokenType() == KtNodeTypes.OPERATION_REFERENCE
                                && tree.getStartOffset(child) >= tree.getEndOffset(operand)
                                && ("in".contentEquals(tree.toString(child)) || "!in".contentEquals(tree.toString(child)))))) {
            // The membership operator passes the left operand as an argument to the right receiver.
            call = wrapper;
        } else if (isBinaryOperatorRhs(tree, wrapper, tree.getStartOffset(expression), CompletionRegistrar::isCallableBinaryOperator)) {
            call = wrapper;
        } else if (wrapper.getTokenType() == KtNodeTypes.INDICES) {
            call = indexedArgumentDiagnosticScope(tree, wrapper);
            if (call == null) return null;
        } else {
            call = tree.getParent(wrapper);
            if (wrapper.getTokenType() == KtNodeTypes.VALUE_ARGUMENT) {
                if (call == null || call.getTokenType() != KtNodeTypes.VALUE_ARGUMENT_LIST) return null;
                call = tree.getParent(call);
            } else if (wrapper.getTokenType() != KtNodeTypes.LAMBDA_ARGUMENT) {
                return null;
            }
            if (call == null || (call.getTokenType() != KtNodeTypes.CALL_EXPRESSION
                    && call.getTokenType() != KtNodeTypes.SUPER_TYPE_CALL_ENTRY
                    && call.getTokenType() != KtNodeTypes.CONSTRUCTOR_DELEGATION_CALL)) return null;
        }
        var owner = tree.getParent(call);
        if (owner != null && (owner.getTokenType() == KtNodeTypes.DOT_QUALIFIED_EXPRESSION
                || owner.getTokenType() == KtNodeTypes.SAFE_ACCESS_EXPRESSION)
                && tree.getEndOffset(owner) == tree.getEndOffset(call)) {
            call = owner;
        }
        var value = call;
        for (int depth = 0; depth <= 8; depth++) {
            owner = tree.getParent(value);
            if (owner != null && owner.getTokenType() == KtNodeTypes.PROPERTY_DELEGATE) {
                var property = tree.getParent(owner);
                if (property != null && property.getTokenType() == KtNodeTypes.PROPERTY) return property;
            }
            var outer = enclosingCallableReferenceValue(tree, value);
            if (outer == null || outer.getTokenType() == KtNodeTypes.LAMBDA_EXPRESSION) break;
            value = outer;
        }
        return call;
    }

    private static LighterASTNode indexedArgumentDiagnosticScope(FlyweightCapableTreeStructure<LighterASTNode> tree,
                                                                 LighterASTNode indices) {
        var access = tree.getParent(indices);
        if (access == null || access.getTokenType() != KtNodeTypes.ARRAY_ACCESS_EXPRESSION) return null;
        var assignment = tree.getParent(access);
        if (assignment != null && assignment.getTokenType() == KtNodeTypes.BINARY_EXPRESSION
                && withSyntaxChildren(tree, assignment, children -> children.stream().anyMatch(child ->
                        child.getTokenType() == KtNodeTypes.OPERATION_REFERENCE
                                && tree.getStartOffset(child) >= tree.getEndOffset(access)
                                && isIndexedAssignment(tree.toString(child))))) return assignment;
        if (assignment != null && (assignment.getTokenType() == KtNodeTypes.PREFIX_EXPRESSION
                || assignment.getTokenType() == KtNodeTypes.POSTFIX_EXPRESSION)
                && withSyntaxChildren(tree, assignment, children -> children.stream().anyMatch(child ->
                        child.getTokenType() == KtNodeTypes.OPERATION_REFERENCE
                                && ("++".contentEquals(tree.toString(child)) || "--".contentEquals(tree.toString(child)))))) return assignment;
        return access;
    }

    private static boolean isIndexedAssignment(CharSequence operator) {
        return switch (operator.toString()) {
            case "=", "+=", "-=", "*=", "/=", "%=" -> true;
            default -> false;
        };
    }

    private static KtSourceElement callableReturnDiagnosticSource(CheckerContext context, int start, int end) {
        for (var element : context.getContainingElements()) {
            if (!(element instanceof FirReturnExpression returned)) continue;
            var source = returned.getSource();
            if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                    || source.getStartOffset() != start || source.getEndOffset() < end) continue;
            var target = returned.getTarget();
            KtSourceElement scope = null;
            if (target.getLabeledElement() instanceof FirPropertyAccessor accessor && accessor.isGetter()) {
                scope = accessor.getPropertySymbol().getFir().getSource();
            } else if (target.getLabelName() != null && target.getLabeledElement() instanceof FirAnonymousFunction lambda) {
                scope = lambda.getSource();
            }
            if (scope != null && scope.getStartOffset() <= start && scope.getEndOffset() >= end) return scope;
        }
        return null;
    }

    private static LighterASTNode enclosingCallableReferenceValue(FlyweightCapableTreeStructure<LighterASTNode> tree,
                                                                     LighterASTNode expression) {
        var parent = tree.getParent(expression);
        if (parent == null) return null;
        if (parent.getTokenType() == KtNodeTypes.PARENTHESIZED
                || parent.getTokenType() == KtNodeTypes.LABELED_EXPRESSION) return parent;
        if (parent.getTokenType() == KtNodeTypes.BINARY_EXPRESSION
                && withSyntaxChildren(tree, parent, children -> children.stream().anyMatch(child ->
                        child.getTokenType() == KtNodeTypes.OPERATION_REFERENCE
                                && tree.toString(child).toString().equals("?:")))) return parent;
        if (parent.getTokenType() == KtNodeTypes.BLOCK) {
            if (!isBlockResult(tree, parent, expression)) return null;
            expression = parent;
            parent = tree.getParent(expression);
            if (parent == null) return null;
        }
        if (parent.getTokenType() == KtNodeTypes.TRY) return parent;
        var owner = tree.getParent(parent);
        if (owner == null) return null;
        if (parent.getTokenType() == KtNodeTypes.FUNCTION_LITERAL
                && owner.getTokenType() == KtNodeTypes.LAMBDA_EXPRESSION) return owner;
        if (owner.getTokenType() == KtNodeTypes.IF
                && (parent.getTokenType() == KtNodeTypes.THEN || parent.getTokenType() == KtNodeTypes.ELSE)) return owner;
        if (owner.getTokenType() == KtNodeTypes.TRY && parent.getTokenType() == KtNodeTypes.CATCH) return owner;
        if (owner.getTokenType() == KtNodeTypes.WHEN && parent.getTokenType() == KtNodeTypes.WHEN_ENTRY) {
            int branchStart = tree.getStartOffset(expression);
            boolean result = withSyntaxChildren(tree, parent, children -> children.stream().anyMatch(child ->
                    child.getTokenType() == KtTokens.ARROW && tree.getEndOffset(child) <= branchStart));
            if (result) return owner;
        }
        return null;
    }

    private static boolean isBlockResult(FlyweightCapableTreeStructure<LighterASTNode> tree, LighterASTNode block,
                                         LighterASTNode expression) {
        return withSyntaxChildren(tree, block, children -> {
            for (int index = children.size() - 1; index >= 0; index--) {
                var child = children.get(index);
                var type = child.getTokenType();
                if (type == KtTokens.SEMICOLON || type == KtTokens.RBRACE
                        || KtTokens.WHITE_SPACE_OR_COMMENT_BIT_SET.contains(type)) continue;
                return tree.getStartOffset(child) == tree.getStartOffset(expression)
                        && tree.getEndOffset(child) == tree.getEndOffset(expression);
            }
            return false;
        });
    }

    private static boolean isCallableBinaryOperator(CharSequence operator) {
        return (operator.length() == 1 && "+-*/%<>".indexOf(operator.charAt(0)) >= 0)
                || (operator.length() == 2 && operator.charAt(1) == '=' && "+-*/%".indexOf(operator.charAt(0)) >= 0)
                || "<=".contentEquals(operator) || ">=".contentEquals(operator)
                || "..".contentEquals(operator) || "..<".contentEquals(operator)
                || IDENTIFIER.matcher(operator).matches();
    }

    private static boolean isAssignmentRhs(FlyweightCapableTreeStructure<LighterASTNode> tree, LighterASTNode parent,
                                           int rhsStart) {
        return isBinaryOperatorRhs(tree, parent, rhsStart, "="::contentEquals);
    }

    private static boolean isBinaryOperatorRhs(FlyweightCapableTreeStructure<LighterASTNode> tree, LighterASTNode parent,
                                               int rhsStart, Predicate<CharSequence> operator) {
        return parent.getTokenType() == KtNodeTypes.BINARY_EXPRESSION
                && withSyntaxChildren(tree, parent, children -> children.stream().anyMatch(child ->
                        child.getTokenType() == KtNodeTypes.OPERATION_REFERENCE && tree.getEndOffset(child) <= rhsStart
                                && operator.test(tree.toString(child))));
    }

    private static boolean invalidCallableReferenceArgument(CheckerContext context, FirCallableReferenceAccess access) {
        for (var statement : context.getCallsOrAssignments()) {
            if (!(statement instanceof FirFunctionCall call)) continue;
            var arguments = call.getArgumentList();
            var resolved = arguments instanceof FirResolvedArgumentList mapping ? mapping : null;
            var original = resolved == null ? arguments : resolved.getOriginalArgumentList();
            boolean direct = original.getArguments().stream().anyMatch(argument -> argument == access
                    || argument instanceof FirNamedArgumentExpression named && named.getExpression() == access);
            if (!direct && (resolved == null || !resolved.getMapping().containsKey(access))) continue;
            // A callable reference can resolve while the call supplying its expected type fails.
            var callee = call.getCalleeReference();
            var type = call.getConeTypeOrNull();
            return !(callee instanceof FirResolvedNamedReference) || callee instanceof FirResolvedErrorReference
                    || type == null || type instanceof ConeErrorType || !call.getNonFatalDiagnostics().isEmpty()
                    || resolved == null || resolved instanceof FirResolvedArgumentListForErrorCall
                    || !resolved.getMapping().containsKey(access);
        }
        return false;
    }

    private static boolean invalidInvocationReceiver(CheckerContext context, FirPropertyAccessExpression access) {
        for (var statement : context.getCallsOrAssignments()) {
            if (!(statement instanceof FirImplicitInvokeCall call) || call.getDispatchReceiver() != access) continue;
            var reference = call.getCalleeReference();
            var type = call.getConeTypeOrNull();
            return !(reference instanceof FirResolvedNamedReference) || reference instanceof FirResolvedErrorReference
                    || type == null || type instanceof ConeErrorType || !call.getNonFatalDiagnostics().isEmpty();
        }
        return false;
    }

    private static Name propertyLookupName(CheckerContext context, FirNamedReference reference, FirPropertySymbol property) {
        var original = reference.getName();
        var id = property.getCallableId();
        var source = org.jetbrains.kotlin.KtSourceElementKt.getText(reference.getSource());
        if (!property.getOrigin().getFromSource() || id == null || id.isLocal() || id.getClassId() != null
                || source == null || !IDENTIFIER.matcher(source).matches() || original.asString().contentEquals(source)) return original;
        // FirImplicitInvokeCall can replace the source import alias with the property's canonical name.
        // Use the spelling only for the exact property access proven to serve as this call's receiver.
        boolean invocation = context.getCallsOrAssignments().stream().anyMatch(statement ->
                statement instanceof FirImplicitInvokeCall call
                        && call.getDispatchReceiver() instanceof FirPropertyAccessExpression access
                        && access.getCalleeReference() == reference && !invalidInvocationReceiver(context, access));
        if (!invocation) return original;
        var file = context.getContainingFileSymbol();
        if (file == null) return null;
        var written = Name.identifier(source.toString());
        FirResolvedImport match = null;
        for (var item : file.getFir().getImports()) {
            var visible = item.getAliasName();
            if (visible == null && !item.isAllUnder() && item instanceof FirResolvedImport resolved) {
                visible = resolved.getImportedName();
            }
            if (!written.equals(visible)) continue;
            if (match != null || !(item instanceof FirResolvedImport resolved) || resolved.isAllUnder()
                    || !written.equals(resolved.getAliasName())
                    || !id.asSingleFqName().equals(resolved.getImportedFqName())) return null;
            match = resolved;
        }
        return match == null ? null : written;
    }

    private static void reportLookup(CheckerContext context, FirNamedReference reference,
                                     KtSourceElement expression, BinarySourceLookup.Access lookup) {
        reportLookup(context, reference, expression, lookup, null);
    }

    private static void reportLookup(CheckerContext context, FirNamedReference reference,
                                     KtSourceElement expression, BinarySourceLookup.Access lookup,
                                     KtSourceElement delegationOwner) {
        var symbol = exactLookup(context, reference);
        if (symbol == null) return;
        if (lookup != BinarySourceLookup.Access.CALL && symbol instanceof FirBackingFieldSymbol backing) {
            reportSourceBackingField(context, reference, backing);
            return;
        }
        var accepted = switch (lookup) {
            case CALL -> symbol instanceof FirNamedFunctionSymbol || symbol instanceof FirConstructorSymbol;
            case PROPERTY_READ -> symbol instanceof FirPropertySymbol || symbol instanceof FirEnumEntrySymbol
                    || symbol instanceof FirValueParameterSymbol parameter && hasExplicitParameterSource(parameter);
            case PROPERTY_WRITE, COMPOUND_WRITE -> symbol instanceof FirPropertySymbol property && property.isVar();
        };
        if (accepted) {
            var visibleName = reference.getName();
            if (lookup == BinarySourceLookup.Access.PROPERTY_READ && symbol instanceof FirPropertySymbol property) {
                visibleName = propertyLookupName(context, reference, property);
                if (visibleName == null) return;
            }
            if (visibleName.isSpecial() && symbol instanceof FirConstructorSymbol) {
                var text = org.jetbrains.kotlin.KtSourceElementKt.getText(reference.getSource());
                if (text == null || !IDENTIFIER.matcher(text).matches()) return;
                visibleName = Name.identifier(text.toString());
            }
            if (CONSTRUCTOR_ALIAS_COMPLETION && lookup == BinarySourceLookup.Access.CALL
                    && symbol instanceof FirConstructorSymbol constructor) {
                var alias = TypeAliasConstructorsSubstitutingScopeKt.getTypeAliasConstructorInfo(constructor);
                if (alias != null) {
                    reportSourceClassifier(context, alias.getTypeAliasSymbol(), visibleName, 1);
                    return;
                }
            }
            if (symbol instanceof FirEnumEntrySymbol) {
                reportMember(context, symbol, visibleName, 5);
                return;
            }
            reportMember(context, symbol, visibleName, lookup == BinarySourceLookup.Access.CALL ? 1 : 4);
            if (symbol instanceof FirValueParameterSymbol) return;
            BinarySourceLookup.select(symbol, reference.getSource().getStartOffset(), expression,
                    lookup, delegationOwner, false);
        }
    }

    private static void reportSourceBackingField(CheckerContext context, FirNamedReference reference,
                                                  FirBackingFieldSymbol backing) {
        if (!COMPLETE_SOURCE_SCOPE) return;
        var spelling = org.jetbrains.kotlin.KtSourceElementKt.getText(reference.getSource());
        if (spelling == null || !"field".contentEquals(spelling)) return;
        var property = backing.getPropertySymbol();
        var source = property.getSource();
        if (!property.getOrigin().getFromSource() || source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.PROPERTY) return;
        boolean insideOwner = context.getContainingDeclarations().stream().anyMatch(declaration ->
                declaration instanceof FirPropertyAccessorSymbol accessor && accessor.getPropertySymbol() == property);
        if (!insideOwner) return;
        System.out.println("GODOT_K2_BACKING_FIELD_CANDIDATE");
        reportSourceLocation(declarationFile(context, property), source, Name.identifier("field"), 4);
    }

    private static boolean hasExplicitParameterSource(FirValueParameterSymbol parameter) {
        var source = parameter.getSource();
        // An implicit lambda's it has no named declaration to open.
        return source != null && source.getKind() == KtRealSourceElementKind.INSTANCE
                && source.getElementType() == KtNodeTypes.VALUE_PARAMETER;
    }

    private static void reportReturnLabel(CheckerContext context, FirReturnExpression expression) {
        var source = expression.getSource();
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.RETURN) return;
        var target = expression.getTarget();
        if (target.getLabeledElement() instanceof FirAnonymousFunction function) {
            reportJumpLabel(context, source, "return", target.getLabelName(), function.getLabel());
        }
    }

    private static void reportJumpLabel(CheckerContext context, KtSourceElement source, String keyword,
                                        String name, FirLabel label) {
        if (name == null || !IDENTIFIER.matcher(name).matches()) return;
        var prefix = keyword + "@";
        int labelStart = source.getStartOffset() + prefix.length();
        if (!matchesLookup(context, labelStart, labelStart + name.length())) return;
        var text = org.jetbrains.kotlin.KtSourceElementKt.getText(source);
        var spelling = prefix + name;
        if (text == null || text.length() < spelling.length()
                || !spelling.contentEquals(text.subSequence(0, spelling.length()))) return;
        var declaration = label == null ? null : label.getSource();
        if (declaration == null || declaration.getKind() != KtRealSourceElementKind.INSTANCE
                || !label.getName().equals(name)) return;
        var authored = org.jetbrains.kotlin.KtSourceElementKt.getText(declaration);
        if (authored == null || !(name + "@").contentEquals(authored)) return;
        // The jump target is local to this file, with a real source span for its authored label.
        System.out.println("GODOT_K2_JUMP_LABEL_CANDIDATE");
        reportSourceLocation(context.getContainingFileSymbol().getFir(), declaration, Name.identifier(name), 0);
    }

    private static void reportSourceExtensionReceiver(CheckerContext context, FirReceiverParameterSymbol parameter,
                                                      KtSourceElement use) {
        var declaration = parameter.getContainingDeclarationSymbol();
        if (!(declaration instanceof FirCallableSymbol<?> callable)
                || (!(callable instanceof FirNamedFunctionSymbol) && !(callable instanceof FirPropertySymbol))
                || !callable.getOrigin().getFromSource() || callable.getReceiverParameterSymbol() != parameter) return;
        var name = thisReceiverLookupName(context, use, callable.getName());
        if (name == null) return;
        var receiverType = parameter.getFir().getTypeRef().getSource();
        if (receiverType == null || receiverType.getKind() != KtRealSourceElementKind.INSTANCE
                || receiverType.getElementType() != KtNodeTypes.TYPE_REFERENCE) return;
        // The keyword names the receiver type. An authored label names its declaration.
        var source = name.asString().equals("this") ? receiverType : callable.getSource();
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE) return;
        System.out.println("GODOT_K2_THIS_RECEIVER_CANDIDATE");
        reportSourceLocation(declarationFile(context, callable), source, name, 0);
    }

    private static Name thisReceiverLookupName(CheckerContext context, KtSourceElement source, Name ownerName) {
        if (matchesReceiverKeyword(context, source, KtNodeTypes.THIS_EXPRESSION, "this")) {
            return Name.identifier("this");
        }
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != KtNodeTypes.THIS_EXPRESSION || ownerName.isSpecial()) return null;
        var spelling = "this@" + ownerName.asString();
        var text = org.jetbrains.kotlin.KtSourceElementKt.getText(source);
        return text != null && spelling.contentEquals(text)
                && matchesLookup(context, source.getStartOffset() + "this@".length(), source.getEndOffset())
                ? ownerName : null;
    }

    private static boolean matchesReceiverKeyword(CheckerContext context, KtSourceElement source,
                                                   IElementType expression, String keyword) {
        if (source == null || source.getKind() != KtRealSourceElementKind.INSTANCE
                || source.getElementType() != expression) return false;
        int length = keyword.length();
        var text = org.jetbrains.kotlin.KtSourceElementKt.getText(source);
        // The real receiver node can include a qualifier or a label. Match only the first keyword.
        return text != null && text.length() >= length && keyword.contentEquals(text.subSequence(0, length))
                && matchesLookup(context, source.getStartOffset(), source.getStartOffset() + length);
    }

    private static boolean matchesLookup(CheckerContext context, KtSourceElement source) {
        return source != null && isLookupBuffer(context)
                && LOOKUP.equals(source.getStartOffset() + ":" + source.getEndOffset());
    }

    private static boolean matchesLookup(CheckerContext context, int start, int end) {
        return isLookupBuffer(context) && LOOKUP.equals(start + ":" + end);
    }

    private static boolean isLookupBuffer(CheckerContext context) {
        var file = context.getContainingFileSymbol().getFir().getSourceFile();
        return file != null && file.getName().equals("buffer.kt");
    }

    private static FirCallableSymbol<?> exactLookup(CheckerContext context, FirNamedReference reference) {
        if (!matchesLookup(context, reference.getSource())) return null;
        if (!(reference instanceof FirResolvedNamedReference resolved) || reference instanceof FirResolvedErrorReference) return null;
        return resolved.getResolvedSymbol() instanceof FirCallableSymbol<?> callable ? callable : null;
    }

    private static boolean hasResolvedCallbackOwners(CheckerContext context) {
        boolean sawLambda = false;
        for (var containing : context.getContainingDeclarations()) {
            if (!(containing instanceof FirAnonymousFunctionSymbol lambda)) continue;
            sawLambda = true;
            if (lambda.getValueParameterSymbols().stream()
                    .anyMatch(parameter -> unresolvedContextType(parameter.getResolvedReturnType()))) return false;
            // Named and trailing argument forms both map the real lambda expression after FIR
            // removes any argument-name wrapper. An error call does not prove a receiver type.
            long mappings = context.getCallsOrAssignments().stream().filter(statement ->
                    statement instanceof FirFunctionCall call
                            && call.getCalleeReference() instanceof FirResolvedNamedReference
                            && !(call.getCalleeReference() instanceof FirResolvedErrorReference)
                            && call.getArgumentList() instanceof FirResolvedArgumentList arguments
                            && !(arguments instanceof FirResolvedArgumentListForErrorCall)
                            && arguments.getMapping().keySet().stream().anyMatch(argument ->
                                argument instanceof FirAnonymousFunctionExpression function
                                    && function.getAnonymousFunction().getSymbol() == lambda)).count();
            if (mappings != 1) return false;
        }
        return sawLambda;
    }

    private static List<ConeClassLikeType> concreteReceiverBounds(CheckerContext context, ConeKotlinType receiver) {
        if (receiver instanceof ConeClassLikeType direct && !(direct instanceof ConeErrorType)) return List.of(direct);
        if (!COMPLETE_SOURCE_SCOPE) return List.of();
        var type = receiver instanceof ConeDefinitelyNotNullType nonnull ? nonnull.getOriginal() : receiver;
        List<ConeKotlinType> bounds;
        if (type instanceof ConeTypeParameterType parameter) {
            bounds = parameter.getLookupTag().getTypeParameterSymbol().getResolvedBounds().stream()
                    .<ConeKotlinType>map(ref -> ref.getConeType()).toList();
        } else if (type instanceof ConeIntersectionType intersection) {
            bounds = List.copyOf(intersection.getIntersectedTypes());
        } else {
            return List.of();
        }
        if (bounds.isEmpty() || bounds.size() > 4) return List.of();

        var result = new ArrayList<ConeClassLikeType>();
        for (var candidate : bounds) {
            if (!(candidate instanceof ConeClassLikeType bound) || bound.getLookupTag().getClassId().isLocal()
                    || unresolvedContextType(bound)) return List.of();
            if (bound.getLookupTag().getClassId().equals(StandardClassIds.INSTANCE.getAny())) continue;
            // FIR presents the selected safe-call receiver as T & Any.
            // Match each extension using the corresponding non-null bound.
            result.add(receiver instanceof ConeDefinitelyNotNullType ? TypeUtilsKt.withNullabilityOf(bound, receiver,
                    TypeComponentsKt.getTypeContext(context.getSession())) : bound);
        }
        return result;
    }

    private static void reportReceiver(CheckerContext context, ClassId id, boolean nullable) {
        var file = FirProviderKt.getFirProvider(context.getSession()).getFirClassifierContainerFileIfAny(id);
        boolean sourceClass = file != null && file.getSourceFile() != null && BUFFER.matcher(file.getSourceFile().getName()).matches();
        System.out.println("GODOT_K2_RECEIVER " + id.asSingleFqName().asString() + " " + nullable + " " + sourceClass);
    }

    private static FirRegularClassSymbol qualifiedEnum(CheckerContext context, FirExpression receiver) {
        if (!(receiver instanceof FirResolvedQualifier qualifier) ||
                !qualifier.getNonFatalDiagnostics().stream()
                        .allMatch(ConeResolvedToCompanionObjectWasRecentlyFixed.class::isInstance)) return null;
        var symbol = qualifier.getQualifierSymbol();
        if (symbol instanceof FirTypeAliasSymbol alias) {
            var expanded = TypeExpansionUtilsKt.fullyExpandedClass(alias.getFir(), context.getSession());
            if (expanded == null) return null;
            symbol = expanded.getSymbol();
        }
        return symbol instanceof FirRegularClassSymbol klass && klass.getClassKind() == ClassKind.ENUM_CLASS ? klass : null;
    }

    private static void reportEnumEntries(CheckerContext context, FirRegularClassSymbol enumClass) {
        enumClass.getDeclarationSymbols().stream().filter(FirEnumEntrySymbol.class::isInstance)
                .map(FirEnumEntrySymbol.class::cast)
                .sorted(Comparator.comparing(entry -> entry.getName().asString())).limit(512)
                .forEach(entry -> reportMember(context, entry, entry.getName(), 5));
    }

    private static void reportMembers(CheckerContext context, ConeKotlinType type, CallScope callScope,
                                      FirFunctionCall call) {
        var scope = ScopeUtilsKt.scope(context, type, context.getReturnTypeCalculator().getCallableCopyTypeCalculator(),
                FirResolvePhase.STATUS);
        if (scope == null) return;
        int arguments = call.getArgumentList().getArguments().size();
        var deferred = new LinkedHashSet<String>();
        boolean proveCall = COMPLETE_SOURCE_SCOPE && !CONTEXT_PREFIX.isEmpty() && arguments > 0 && arguments <= 8;
        var receiver = call.getExplicitReceiver();
        scope.getCallableNames().stream().filter(name -> !name.isSpecial()
                        && (SCOPED_RECEIVER_MENU_PREFIX == null
                            || name.asString().startsWith(SCOPED_RECEIVER_MENU_PREFIX)))
                .sorted(Comparator.comparing(Name::asString)).limit(512).forEach(name -> {
                    scope.processFunctionsByName(name, symbol -> reportOrdinaryMember(context, callScope, receiver,
                            symbol, 1, proveCall, deferred));
                    scope.processPropertiesByName(name, symbol -> reportOrdinaryMember(context, callScope, receiver,
                            symbol, 4, false, deferred));
                });
        for (var name : deferred) System.out.println("GODOT_K2_CONTEXT_DEFERRED " + name);
    }

    private static Unit reportOrdinaryMember(CheckerContext context, CallScope scope, FirExpression receiver,
                                            FirCallableSymbol<?> symbol, int kind, boolean proveCall, Set<String> deferred) {
        if (symbol.getReceiverParameterSymbol() != null || !visibleOrdinaryMember(context, symbol, receiver)) {
            return Unit.INSTANCE;
        }
        // The member scope already substitutes the receiver's type arguments, including inherited members.
        var parameters = symbol.getContextParameterSymbols();
        if (!parameters.isEmpty()) {
            if (scope == null || parameters.size() > 8) return Unit.INSTANCE;
            var name = symbol.getName().asString();
            if (proveCall && name.startsWith(CONTEXT_PREFIX) && IDENTIFIER.matcher(name).matches()
                    && symbol instanceof FirNamedFunctionSymbol && symbol.getOrigin().getFromSource()
                    && !symbol.getOwnTypeParameterSymbols().isEmpty()) {
                // The typed arguments may narrow competing context values or make the member inapplicable.
                // The host recompiles the exact authored call before supplying its menu row.
                if (deferred.size() < CONTEXT_CANDIDATE_LIMIT) deferred.add(name);
                return Unit.INSTANCE;
            }
            var requirements = parameters.stream().map(FirValueParameterSymbol::getResolvedReturnType).toList();
            if (!memberContextArgumentsAvailable(context, scope, symbol, requirements)) return Unit.INSTANCE;
        }
        reportMember(context, symbol, symbol.getName(), kind);
        return Unit.INSTANCE;
    }

    private static boolean visibleOrdinaryMember(CheckerContext context, FirCallableSymbol<?> symbol, FirExpression receiver) {
        var visibility = symbol.getResolvedStatus().getVisibility();
        if (visibility == Visibilities.Public.INSTANCE) return true;
        if (!COMPLETE_SOURCE_SCOPE || !symbol.getOrigin().getFromSource()
                || visibility != Visibilities.Private.INSTANCE && visibility != Visibilities.Protected.INSTANCE) return false;
        var session = context.getSession();
        // Protected access depends on both the enclosing subclass and the receiver's type.
        return FirVisibilityCheckerKt.isVisible(FirVisibilityCheckerKt.getVisibilityChecker(session), symbol, session,
                context.getContainingFileSymbol(), context.getContainingDeclarations(), receiver, false);
    }

    private static void reportContextProof(CheckerContext context, FirFunctionCall call) {
        var reference = call.getCalleeReference();
        if (exactLookup(context, reference) instanceof FirNamedFunctionSymbol symbol
                && symbol.getOrigin().getFromSource() && call.getExplicitReceiver() != null
                && (symbol.getReceiverParameterSymbol() != null || call.getDispatchReceiver() == call.getExplicitReceiver())
                && !symbol.getContextParameterSymbols().isEmpty()
                && call.getContextArguments().size() == symbol.getContextParameterSymbols().size()) {
            System.out.println("GODOT_K2_CONTEXT_CONFIRMED " + reference.getName().asString());
        }
    }

    private static void reportExtensions(CheckerContext context, ConeClassLikeType receiver, FirFunctionCall call,
                                         CallScope scope) {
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
        collectLexicalExtensions(context, receiver, call.getSource(), candidates);
        if (scope == null) {
            collectNearestClassExtensions(context, receiver, candidates);
        } else {
            collectDispatchExtensions(context, receiver, scope.receivers(), candidates);
        }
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
        if (COMPLETE_SOURCE_SCOPE) collectImportedObjectExtensions(context, active, receiver, candidates);
        collectLibraryExtensions(context, receiver, explicit, starImports, sourceCallables, candidates);
        var argumentSyntax = sourceArgumentSyntax(call);
        var deferredNames = new LinkedHashSet<String>();
        boolean canDefer = COMPLETE_SOURCE_SCOPE && !CONTEXT_PREFIX.isEmpty() && scope != null
                && !scope.contextGroups().isEmpty() && argumentSyntax != null
                && argumentSyntax.stream().anyMatch(ArgumentSyntax::trailingLambda);
        candidates.removeIf(extension -> {
            if (contextArgumentsAvailable(context, scope, receiver, extension.symbol(), call, argumentSyntax)) return false;
            var symbol = extension.symbol();
            var name = extension.name().asString();
            if (canDefer && deferredNames.size() < CONTEXT_CANDIDATE_LIMIT && name.startsWith(CONTEXT_PREFIX)
                    && IDENTIFIER.matcher(name).matches() && symbol instanceof FirNamedFunctionSymbol
                    && symbol.getOrigin().getFromSource() && !symbol.getOwnTypeParameterSymbols().isEmpty()
                    && !symbol.getContextParameterSymbols().isEmpty() && symbol.getContextParameterSymbols().size() <= 8) {
                deferredNames.add(name);
            }
            return true;
        });
        for (var name : deferredNames) System.out.println("GODOT_K2_CONTEXT_DEFERRED " + name);
        for (var extension : candidates) priorities.merge(extension.name(), extension.priority(), Math::min);
        for (var extension : candidates) {
            int nearest = priorities.get(extension.name());
            boolean otherDispatchOverload = extension.symbol() instanceof FirNamedFunctionSymbol
                    && nearest >= DISPATCH_PRIORITY && nearest < 0
                    && extension.priority() >= DISPATCH_PRIORITY && extension.priority() < 0;
            if (!extension.name().isSpecial() && (nearest == extension.priority() || otherDispatchOverload)) {
                reportMember(context, extension.symbol(), extension.name(), extension.symbol() instanceof FirPropertySymbol ? 4 : 1);
            }
        }
    }

    private static void collectImportedObjectExtensions(CheckerContext context, FirFile file,
                                                         ConeClassLikeType receiver, List<Extension> candidates) {
        var session = context.getSession();
        var provider = FirSymbolProviderKt.getSymbolProvider(session);
        for (var entry : file.getImports()) {
            if (!(entry instanceof FirResolvedImport resolved) || resolved.isAllUnder()
                    || resolved.getImportedName() == null) continue;
            var owner = resolved.getResolvedParentClassId();
            if (owner == null || owner.isLocal()
                    || !(provider.getClassLikeSymbolByClassId(owner) instanceof FirRegularClassSymbol singleton)
                    || singleton.getClassKind() != ClassKind.OBJECT || !singleton.getOrigin().getFromSource()
                    || !FirVisibilityCheckerKt.isVisible(FirVisibilityCheckerKt.getVisibilityChecker(session),
                        singleton, session, file.getSymbol(), List.of(), null, false)) continue;
            var name = resolved.getAliasName() == null ? resolved.getImportedName() : resolved.getAliasName();
            var importing = new FirExplicitSimpleImportingScope(List.of(resolved), session, context.getScopeSession());
            importing.processFunctionsByName(name, symbol ->
                    addImportedObjectExtension(context, file, receiver, resolved, owner, name, symbol, candidates));
            importing.processPropertiesByName(name, symbol ->
                    addImportedObjectExtension(context, file, receiver, resolved, owner, name, symbol, candidates));
        }
    }

    private static Unit addImportedObjectExtension(CheckerContext context, FirFile file, ConeClassLikeType receiver,
                                                    FirResolvedImport entry, ClassId owner, Name name,
                                                    FirCallableSymbol<?> symbol, List<Extension> candidates) {
        var imported = FirAbstractImportingScopeKt.getImportedFromObjectOrStaticData(symbol.getFir());
        if (imported == null || !owner.equals(imported.getObjectClassId())) return Unit.INSTANCE;
        var original = imported.getOriginal().getSymbol();
        var id = original.getCallableId();
        if (id != null && owner.equals(id.getClassId()) && id.asSingleFqName().equals(entry.getImportedFqName())
                && isExtension(original) && visibleSourceImport(context, file, original)
                && receiverMatches(context, receiver, original)) {
            candidates.add(new Extension(original, name, 0));
        }
        return Unit.INSTANCE;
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
                && callable.getReceiverParameterSymbol() != null;
    }

    private static boolean memberContextArgumentsAvailable(CheckerContext context, CallScope scope,
                                                           FirCallableSymbol<?> symbol, List<ConeKotlinType> requirements) {
        if (requirements.stream().noneMatch(CompletionRegistrar::unresolvedContextType)) {
            return contextRequirementsAvailable(context, scope, requirements);
        }
        if (!(symbol instanceof FirNamedFunctionSymbol)) return false;
        var variables = symbol.getOwnTypeParameterSymbols();
        if (variables.isEmpty() || variables.size() > 8) return false;
        var bindings = invariantContextBindings(context, scope, requirements, variables, Map.of());
        if (bindings == null || bindings.values().stream().anyMatch(type ->
                ConeTypeUtilsKt.contains(type, item -> item instanceof ConeCapturedType))) return false;
        var substitutor = ConeSubstitutorByMap.Companion.create(bindings, context.getSession(), false);
        return typeBindingsSatisfyBounds(context, bindings, substitutor)
                && contextRequirementsAvailable(context, scope, requirements.stream().map(substitutor::substituteOrSelf).toList());
    }

    private static boolean contextArgumentsAvailable(CheckerContext context, CallScope scope,
                                                     ConeClassLikeType receiver, FirCallableSymbol<?> symbol,
                                                     FirFunctionCall call, List<ArgumentSyntax> argumentSyntax) {
        var parameters = symbol.getContextParameterSymbols();
        if (parameters.isEmpty()) return true;
        if (scope == null || parameters.size() > 8) return false;
        var requirements = parameters.stream().map(FirValueParameterSymbol::getResolvedReturnType).toList();
        if (requirements.stream().noneMatch(CompletionRegistrar::unresolvedContextType)) {
            return contextRequirementsAvailable(context, scope, requirements);
        }
        var bindings = invariantReceiverBindings(context, receiver, symbol);
        var argumentMatch = contextFromCallArguments(context, scope, receiver, symbol, requirements, bindings,
                call.getArgumentList().getArguments(), argumentSyntax);
        if (argumentMatch != null) return argumentMatch;
        var receiverBindings = ConeSubstitutorByMap.Companion.create(bindings, context.getSession(), false);
        var resolved = requirements.stream().map(receiverBindings::substituteOrSelf).toList();
        if (resolved.stream().noneMatch(CompletionRegistrar::unresolvedContextType)) {
            return contextRequirementsAvailable(context, scope, resolved);
        }
        if (requirements.size() == 1) return contextInfersExtension(context, scope, receiver, symbol, requirements.get(0));
        return contextsInferExtension(context, scope, receiver, symbol, requirements, resolved, bindings);
    }

    // Invariant receiver or ordinary argument slots can pin a type variable before context lookup.
    // A null result leaves completion without a supported complete argument binding.
    private static Boolean contextFromCallArguments(CheckerContext context, CallScope scope, ConeClassLikeType receiver,
                                                    FirCallableSymbol<?> symbol, List<ConeKotlinType> requirements,
                                                    Map<FirTypeParameterSymbol, ConeKotlinType> receiverBindings,
                                                    List<FirExpression> arguments, List<ArgumentSyntax> argumentSyntax) {
        if (!(symbol instanceof FirNamedFunctionSymbol function) || argumentSyntax == null) return null;
        var variables = function.getOwnTypeParameterSymbols();
        if (arguments.isEmpty() || arguments.size() > 8 || variables.isEmpty()) return null;
        var mapped = mapCallArguments(function, arguments, argumentSyntax);
        if (mapped == null) return null;
        if (mapped.isEmpty()) return false;
        var bindings = new LinkedHashMap<>(receiverBindings);
        var argumentTypes = new ArrayList<ArgumentTypes>();
        for (var entry : mapped) {
            var actual = entry.expression().getConeTypeOrNull();
            var formal = entry.parameter().getResolvedReturnType();
            if (actual == null || unresolvedContextType(actual)) return null;
            if (entry.parameter().isVararg()) {
                var element = FirTypeUtilsKt.arrayElementType(formal, true);
                if (element == null) return null;
                if (entry.packed()) {
                    argumentTypes.add(new ArgumentTypes(actual, formal));
                    var array = actual;
                    actual = FirTypeUtilsKt.arrayElementType(array, true);
                    if (actual == null) {
                        if (array instanceof ConeClassLikeType klass
                                && !klass.getLookupTag().getClassId().equals(StandardClassIds.INSTANCE.getArray())) return false;
                        return null;
                    }
                }
                formal = element;
            }
            if (!entry.packed()) argumentTypes.add(new ArgumentTypes(actual, formal));
            // Keep projected arguments and resolved lambdas for the final subtype check.
            // Only the invariant proof may supply bindings. The final subtype check also
            // checks container nullability.
            if (entry.trailingLambda() || !unresolvedContextType(formal)
                    || !(formal instanceof ConeClassLikeType shape)) continue;
            // Matching the pattern against itself identifies the same nested invariant
            // slots that must match the actual type. Other slots only constrain validation.
            var expected = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
            if (!collectInvariantReceiverBindings(context, shape, shape, variables, expected)) return null;
            if (expected.isEmpty()) continue;
            if (!(actual instanceof ConeClassLikeType actualClass)) return null;
            var candidates = correspondingReceivers(context, actualClass, formal);
            if (candidates.size() != 1) return null;
            var observed = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
            if (!collectInvariantReceiverBindings(context, formal, candidates.get(0), variables, observed)
                    || !observed.keySet().equals(expected.keySet())
                    || observed.values().stream().anyMatch(type -> unresolvedContextType(type)
                        || ConeTypeUtilsKt.contains(type, item -> item instanceof ConeCapturedType))) return null;
            for (var binding : observed.entrySet()) {
                var previous = bindings.putIfAbsent(binding.getKey(), binding.getValue());
                if (previous != null && !previous.equals(binding.getValue())) return false;
            }
        }
        if (bindings.size() != variables.size()) return null;
        var substitutor = ConeSubstitutorByMap.Companion.create(bindings, context.getSession(), false);
        if (!validReceiverBindings(context, receiver, symbol.getResolvedReceiverType(), bindings, substitutor)) return false;
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        for (var entry : argumentTypes) {
            var resolved = substitutor.substituteOrSelf(entry.formal());
            if (unresolvedContextType(resolved)) return null;
            if (!AbstractTypeChecker.INSTANCE.isSubtypeOf(types, entry.actual(), resolved, false)) return false;
        }
        return contextRequirementsAvailable(context, scope, requirements.stream().map(substitutor::substituteOrSelf).toList());
    }

    private record ArgumentTypes(ConeKotlinType actual, ConeKotlinType formal) {}
    private record MappedArgument(FirValueParameterSymbol parameter, FirExpression expression, boolean packed,
                                  boolean trailingLambda) {}
    private record ArgumentSyntax(Name name, boolean spread, boolean trailingLambda) {}

    // Null leaves an unsupported or unfinished call to the original completion path.
    // An empty mapping denotes a named call that cannot target this declaration.
    private static List<MappedArgument> mapCallArguments(
            FirNamedFunctionSymbol function, List<FirExpression> arguments, List<ArgumentSyntax> argumentSyntax) {
        var parameters = function.getValueParameterSymbols();
        if (parameters.size() > 8 || parameters.stream().filter(FirValueParameterSymbol::isVararg).count() > 1) return null;
        var mapped = new ArrayList<MappedArgument>();
        var assigned = new HashSet<FirValueParameterSymbol>();
        int nextPosition = 0;
        boolean reordered = false;
        for (int index = 0; index < arguments.size(); index++) {
            var argument = arguments.get(index);
            var syntax = argumentSyntax.get(index);
            var name = syntax.name();
            if (argument instanceof FirNamedArgumentExpression named) {
                if (!named.getName().equals(name) || named.isSpread() != syntax.spread()) return null;
                argument = named.getExpression();
            } else if (argument instanceof FirSpreadArgumentExpression spread) {
                if (!syntax.spread() || name != null) return null;
                argument = spread.getExpression();
            }
            if (argument instanceof FirWrappedArgumentExpression) return null;
            FirValueParameterSymbol parameter;
            if (syntax.trailingLambda()) {
                if (parameters.isEmpty()) return List.of();
                parameter = parameters.get(parameters.size() - 1);
                if (parameter.isVararg()) return List.of();
            } else if (name != null) {
                if (!function.getResolvedStatus().getHasStableParameterNames()) return null;
                parameter = parameters.stream().filter(item -> item.getName().equals(name)).findFirst().orElse(null);
                if (parameter == null) return List.of();
                if (nextPosition < parameters.size() && parameter == parameters.get(nextPosition)) nextPosition++;
                else reordered = true;
            } else {
                if (reordered || nextPosition >= parameters.size()) return null;
                parameter = parameters.get(nextPosition);
                // Positional elements keep filling this vararg. A named array can advance past it.
                if (!parameter.isVararg()) nextPosition++;
            }
            if (syntax.spread() && !parameter.isVararg()) return List.of();
            if (!assigned.add(parameter) && (!parameter.isVararg() || name != null)) return List.of();
            mapped.add(new MappedArgument(parameter, argument,
                    syntax.spread() || (parameter.isVararg() && name != null), syntax.trailingLambda()));
        }
        for (var parameter : parameters) {
            if (!assigned.contains(parameter) && !parameter.isVararg() && !parameter.getHasDefaultValue()) return null;
        }
        return mapped;
    }

    // The unresolved completion marker keeps argument expressions in FIR but can lose named
    // and spread wrappers. Pair them with the compiler's syntax nodes before mapping arguments.
    private static List<ArgumentSyntax> sourceArgumentSyntax(FirFunctionCall call) {
        var arguments = call.getArgumentList().getArguments();
        var callee = call.getCalleeReference().getSource();
        if (arguments.isEmpty() || arguments.size() > 8 || callee == null) return null;
        var tree = callee.getTreeStructure();
        var calleeNode = callee.getLighterASTNode();
        var node = calleeNode;
        for (int depth = 0; node != null && node.getTokenType() != KtNodeTypes.CALL_EXPRESSION && depth < 3; depth++) {
            node = tree.getParent(node);
        }
        if (node == null || node.getTokenType() != KtNodeTypes.CALL_EXPRESSION) return null;
        int offset = callee.getStartOffset() - tree.getStartOffset(calleeNode);
        return withSyntaxChildren(tree, node, children -> {
            var list = children.stream().filter(child -> child.getTokenType() == KtNodeTypes.VALUE_ARGUMENT_LIST)
                    .findFirst().orElse(null);
            var lambdas = children.stream().filter(child -> child.getTokenType() == KtNodeTypes.LAMBDA_ARGUMENT).toList();
            if (list == null || lambdas.size() > 1) return null;
            var trailingLambda = lambdas.isEmpty() ? null : lambdas.get(0);
            return withSyntaxChildren(tree, list, nodes -> readArgumentSyntax(tree, nodes, trailingLambda, arguments, offset));
        });
    }

    private static List<ArgumentSyntax> readArgumentSyntax(FlyweightCapableTreeStructure<LighterASTNode> tree,
                                                List<LighterASTNode> nodes, LighterASTNode trailingLambda,
                                                List<FirExpression> arguments, int offset) {
        var syntax = new ArrayList<LighterASTNode>();
        for (var node : nodes) {
            if (node.getTokenType() == KtNodeTypes.VALUE_ARGUMENT) syntax.add(node);
        }
        if (trailingLambda != null) syntax.add(trailingLambda);
        if (syntax.size() != arguments.size()) return null;
        var shapes = new ArrayList<ArgumentSyntax>();
        for (int index = 0; index < syntax.size(); index++) {
            var argument = syntax.get(index);
            var expression = arguments.get(index).getSource();
            if (expression == null || expression.getStartOffset() < offset + tree.getStartOffset(argument)
                    || expression.getEndOffset() > offset + tree.getEndOffset(argument)) return null;
            if (argument == trailingLambda) {
                if (!(arguments.get(index) instanceof FirAnonymousFunctionExpression lambda)
                        || !lambda.getAnonymousFunction().getHasExplicitParameterList()) return null;
                shapes.add(new ArgumentSyntax(null, false, true));
                continue;
            }
            var shape = withSyntaxChildren(tree, argument, children -> {
                Name name = null;
                boolean spread = false;
                for (var child : children) {
                    if (child.getTokenType() == KtTokens.MUL) {
                        if (spread) return null;
                        spread = true;
                    }
                    if (child.getTokenType() != KtNodeTypes.VALUE_ARGUMENT_NAME) continue;
                    var label = tree.toString(child).toString().strip();
                    if (name != null || !IDENTIFIER.matcher(label).matches()) return null;
                    name = Name.identifier(label);
                }
                return new ArgumentSyntax(name, spread, false);
            });
            if (shape == null) return null;
            shapes.add(shape);
        }
        return shapes;
    }

    private static <T> T withSyntaxChildren(FlyweightCapableTreeStructure<LighterASTNode> tree, LighterASTNode node,
                                            Function<List<LighterASTNode>, T> read) {
        var childrenRef = new Ref<LighterASTNode[]>();
        int count = tree.getChildren(node, childrenRef);
        var children = childrenRef.get();
        if (children == null) return read.apply(List.of());
        try {
            return read.apply(Arrays.asList(children).subList(0, count));
        } finally {
            tree.disposeChildren(children, count);
        }
    }

    private static boolean contextRequirementsAvailable(CheckerContext context, CallScope scope,
                                                        List<ConeKotlinType> requirements) {
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        for (var required : requirements) {
            if (unresolvedContextType(required)) return false;
            var resolved = required;
            boolean matched = false;
            for (var level : scope.contextGroups()) {
                long count = level.stream().filter(actual -> AbstractTypeChecker.INSTANCE.isSubtypeOf(types, actual, resolved, false))
                        .limit(2).count();
                if (count == 0) continue;
                if (count != 1) return false;
                matched = true;
                break;
            }
            if (!matched) return false;
        }
        return true;
    }

    private static boolean contextInfersExtension(CheckerContext context, CallScope scope, ConeClassLikeType receiver,
                                                  FirCallableSymbol<?> symbol, ConeKotlinType required) {
        var variables = symbol.getOwnTypeParameterSymbols();
        var fixed = invariantTypeVariables(context, required, variables);
        // A single invariant context can pin all type arguments without knowing the call's value arguments.
        if (fixed.isEmpty() || fixed.size() != variables.size()) return false;
        var shape = (ConeClassLikeType) required;
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        var checker = AbstractTypeChecker.INSTANCE;
        for (var level : scope.contextGroups()) {
            boolean matched = false;
            for (var implicit : level) {
                if (!(implicit instanceof ConeClassLikeType actual)) return false;
                for (var candidate : correspondingReceivers(context, actual, shape)) {
                    var bindings = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
                    if (!collectInvariantReceiverBindings(context, shape, candidate, variables, bindings)
                            || bindings.size() != variables.size()
                            || bindings.values().stream().anyMatch(CompletionRegistrar::unresolvedContextType)) return false;
                    var substitutor = ConeSubstitutorByMap.Companion.create(bindings, context.getSession(), false);
                    if (!checker.isSubtypeOf(types, actual, substitutor.substituteOrSelf(shape), false)
                            || !validReceiverBindings(context, receiver, symbol.getResolvedReceiverType(), bindings, substitutor)) continue;
                    if (matched) return false;
                    matched = true;
                }
            }
            if (matched) return true;
        }
        return false;
    }

    private static Set<FirTypeParameterSymbol> invariantTypeVariables(CheckerContext context, ConeKotlinType required,
                                                                          List<FirTypeParameterSymbol> variables) {
        if (!(required instanceof ConeClassLikeType shape) || ConeTypeUtilsKt.isMarkedOrFlexiblyNullable(shape)) return Set.of();
        var klass = ToSymbolUtilsKt.toClassSymbol(context, shape);
        if (klass == null) return Set.of();
        var formal = shape.getTypeArguments();
        var slots = klass.getTypeParameterSymbols();
        if (formal.length != slots.size()) return Set.of();
        var fixed = new HashSet<FirTypeParameterSymbol>();
        for (int index = 0; index < formal.length; index++) {
            if (slots.get(index).getVariance() != Variance.INVARIANT
                    || !(formal[index] instanceof ConeKotlinType type)) return Set.of();
            if (type instanceof ConeTypeParameterType variable && !ConeTypeUtilsKt.isMarkedOrFlexiblyNullable(type)
                    && variables.contains(variable.getLookupTag().getTypeParameterSymbol())) {
                fixed.add(variable.getLookupTag().getTypeParameterSymbol());
            } else if (unresolvedContextType(type)) return Set.of();
        }
        return fixed;
    }

    private static boolean contextsInferExtension(CheckerContext context, CallScope scope, ConeClassLikeType receiver,
                                                  FirCallableSymbol<?> symbol, List<ConeKotlinType> requirements,
                                                  List<ConeKotlinType> partiallyResolvedRequirements,
                                                  Map<FirTypeParameterSymbol, ConeKotlinType> receiverBindings) {
        var bindings = invariantContextBindings(context, scope, partiallyResolvedRequirements,
                symbol.getOwnTypeParameterSymbols(), receiverBindings);
        if (bindings == null) return false;
        var substitutor = ConeSubstitutorByMap.Companion.create(bindings, context.getSession(), false);
        return validReceiverBindings(context, receiver, symbol.getResolvedReceiverType(), bindings, substitutor)
                && contextRequirementsAvailable(context, scope, requirements.stream().map(substitutor::substituteOrSelf).toList());
    }

    private static Map<FirTypeParameterSymbol, ConeKotlinType> invariantContextBindings(
            CheckerContext context, CallScope scope, List<ConeKotlinType> requirements,
            List<FirTypeParameterSymbol> variables, Map<FirTypeParameterSymbol, ConeKotlinType> initialBindings) {
        var bindings = new LinkedHashMap<>(initialBindings);
        for (var requirement : requirements) {
            if (!unresolvedContextType(requirement)) continue;
            var fixed = invariantTypeVariables(context, requirement, variables);
            if (fixed.isEmpty()) return null;
            var candidate = uniqueContextBindings(context, scope, (ConeClassLikeType) requirement, variables, fixed);
            if (candidate == null) return null;
            for (var entry : candidate.entrySet()) {
                var previous = bindings.putIfAbsent(entry.getKey(), entry.getValue());
                if (previous != null && !previous.equals(entry.getValue())) return null;
            }
        }
        return bindings.size() == variables.size() ? bindings : null;
    }

    private static Map<FirTypeParameterSymbol, ConeKotlinType> uniqueContextBindings(CheckerContext context, CallScope scope,
                                                                                  ConeClassLikeType shape,
                                                                                  List<FirTypeParameterSymbol> variables,
                                                                                  Set<FirTypeParameterSymbol> fixed) {
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        Map<FirTypeParameterSymbol, ConeKotlinType> unique = null;
        // Resolve each generic requirement independently. Constraints that must disambiguate
        // competing values or select between different scopes need the compiler's call solver.
        for (var level : scope.contextGroups()) {
            for (var implicit : level) {
                if (!(implicit instanceof ConeClassLikeType actual)) return null;
                for (var candidate : correspondingReceivers(context, actual, shape)) {
                    var bindings = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
                    if (!collectInvariantReceiverBindings(context, shape, candidate, variables, bindings)
                            || !bindings.keySet().equals(fixed)
                            || bindings.values().stream().anyMatch(CompletionRegistrar::unresolvedContextType)) return null;
                    var substitutor = ConeSubstitutorByMap.Companion.create(bindings, context.getSession(), false);
                    if (!AbstractTypeChecker.INSTANCE.isSubtypeOf(types, actual, substitutor.substituteOrSelf(shape), false)) continue;
                    if (unique != null) return null;
                    unique = bindings;
                }
            }
        }
        return unique;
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
    }

    private static void collectNearestClassExtensions(CheckerContext context, ConeClassLikeType receiver,
                                                      List<Extension> candidates) {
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

    private static CallScope callScopeAtCall(CheckerContext context, FirFunctionCall call) {
        var source = call.getCalleeReference().getSource();
        if (source == null) return null;
        var extensions = FirExpressionResolutionExtensionKt.getExpressionResolutionExtensions(
                FirExtensionServiceKt.getExtensionService(context.getSession()));
        for (var extension : extensions) {
            if (extension instanceof DispatchScope dispatch && dispatch.snapshot != null
                    && dispatch.snapshot.selectorOffset() == source.getStartOffset()) {
                return dispatch.snapshot.scope();
            }
        }

        // FIR does not invoke expression-resolution extensions directly inside an init block.
        // Replay the enclosing declarations with FIR's own scope builders. The original pass
        // still supplies the explicit receiver type and any smart cast at the marker call.
        var declarations = context.getContainingDeclarations();
        if (declarations.size() < 3 || declarations.size() > 18
                || declarations.get(0) != context.getContainingFileSymbol()
                || !(declarations.get(declarations.size() - 1) instanceof FirAnonymousInitializerSymbol)) return null;
        var body = new BodyResolveContext(context.getReturnTypeCalculator(),
                new DataFlowAnalyzerContext(context.getSession()), false);
        return body.withFile(context.getContainingFileSymbol().getFir(), context,
                () -> initializerDispatchReceivers(context, body, declarations, 1, source.getStartOffset()));
    }

    private static CallScope initializerDispatchReceivers(
            CheckerContext context, BodyResolveContext body, List<FirBasedSymbol<?>> owners, int index, int offset) {
        if (index == owners.size()) return callScope(body.getImplicitValueStorage());
        var owner = owners.get(index);
        Function0<CallScope> next =
                () -> initializerDispatchReceivers(context, body, owners, index + 1, offset);
        var session = context.getSession();
        if (owner instanceof FirRegularClassSymbol klass) return body.forRegularClassBody(klass.getFir(), context, next);
        if (owner instanceof FirAnonymousObjectSymbol anonymous) return body.withAnonymousObject(anonymous.getFir(), context, next);
        if (owner instanceof FirAnonymousInitializerSymbol init) return body.withAnonymousInitializer(init.getFir(), session, next);
        if (owner instanceof FirNamedFunctionSymbol function &&
                (containsOffset(function.getBodySource(), offset) || function.getValueParameterSymbols().stream()
                        .anyMatch(parameter -> containsOffset(parameter.getDefaultValueSource(), offset)))) {
            return body.withNamedFunction(function.getFir(), session, () -> body.forFunctionBody(function.getFir(), context, next));
        }
        if (owner instanceof FirValueParameterSymbol parameter && parameter.getContainingDeclarationSymbol() == owners.get(index - 1)
                && containsOffset(parameter.getDefaultValueSource(), offset)) return next.invoke();
        if (owner instanceof FirAnonymousFunctionSymbol lambda && containsOffset(lambda.getBodySource(), offset)) {
            return body.withAnonymousFunction(lambda.getFir(), context, next);
        }
        if (owner instanceof FirConstructorSymbol constructor) {
            var declaration = constructor.getFir();
            if (containsOffset(constructor.getBodySource(), offset)) {
                return body.forConstructor(declaration, () -> body.forConstructorBody(declaration, session, next));
            }
            if (!(owners.get(index - 1) instanceof FirRegularClassSymbol klass)) return null;
            var delegated = declaration.getDelegatedConstructor();
            if (delegated != null && delegated.getArgumentList().getArguments().stream()
                    .anyMatch(argument -> containsOffset(argument.getSource(), offset))) {
                return body.forConstructor(declaration,
                        () -> body.forDelegatedConstructorCallChildren(declaration, klass.getFir(), context, next));
            }
            if (constructor.getValueParameterSymbols().stream().anyMatch(parameter -> containsOffset(parameter.getDefaultValueSource(), offset))) {
                return body.forConstructor(declaration, () -> body.forConstructorParameters(declaration, klass.getFir(), context, next));
            }
        }
        if (owner instanceof FirPropertySymbol property) {
            if (index + 1 < owners.size() && owners.get(index + 1) instanceof FirPropertyAccessorSymbol accessor
                    && accessor.getPropertySymbol() == property && containsOffset(accessor.getBodySource(), offset)) {
                return body.withProperty(property.getFir(), () ->
                        body.withPropertyAccessor(property.getFir(), accessor.getFir(), context, false,
                                () -> initializerDispatchReceivers(context, body, owners, index + 2, offset)));
            }
            var initializer = property.getFir().getInitializer();
            if (initializer != null && containsOffset(initializer.getSource(), offset)) {
                return body.withProperty(property.getFir(), () -> body.forPropertyInitializer(false, next));
            }
        }
        return null;
    }

    private static boolean containsOffset(KtSourceElement source, int offset) {
        return source != null && source.getStartOffset() <= offset && offset < source.getEndOffset();
    }

    private static void collectDispatchExtensions(CheckerContext context, ConeClassLikeType receiver,
                                                  List<DispatchReceiver> dispatch, List<Extension> candidates) {
        var occupiedMarkers = new HashSet<ClassId>();
        int priority = DISPATCH_PRIORITY;
        for (var implicit : dispatch) {
            var markers = dslMarkers(context, implicit);
            // A nearer receiver shadows the same DSL even when it has no relevant extension.
            if (markers.stream().anyMatch(occupiedMarkers::contains)) {
                occupiedMarkers.addAll(markers);
                continue;
            }
            occupiedMarkers.addAll(markers);
            var scope = ScopeUtilsKt.scope(context, implicit.type(),
                    context.getReturnTypeCalculator().getCallableCopyTypeCalculator(), FirResolvePhase.STATUS);
            if (scope == null) continue;
            int level = priority++;
            scope.getCallableNames().stream().filter(name -> !name.isSpecial())
                    .sorted(Comparator.comparing(Name::asString)).limit(512).forEach(name -> {
                        scope.processFunctionsByName(name, symbol -> addDispatchExtension(
                                context, receiver, implicit, symbol, level, candidates));
                        scope.processPropertiesByName(name, symbol -> addDispatchExtension(
                                context, receiver, implicit, symbol, level, candidates));
                    });
        }
    }

    private static Unit addDispatchExtension(CheckerContext context, ConeClassLikeType receiver,
                                             DispatchReceiver implicit, FirCallableSymbol<?> symbol,
                                             int priority, List<Extension> candidates) {
        if (isExtension(symbol) && receiverMatches(context, receiver, symbol)
                && FirVisibilityCheckerKt.isVisible(FirVisibilityCheckerKt.getVisibilityChecker(context.getSession()),
                        symbol, context.getSession(), context.getContainingFileSymbol(), context.getContainingDeclarations(),
                        implicit.expression(), false)) {
            candidates.add(new Extension(symbol, symbol.getName(), priority));
        }
        return Unit.INSTANCE;
    }

    private static Set<ClassId> dslMarkers(CheckerContext context, DispatchReceiver implicit) {
        var markers = new HashSet<ClassId>();
        var seen = new HashSet<ClassId>();
        collectDslMarkers(context, implicit.type(), markers, seen);
        var owner = implicit.owner() instanceof FirReceiverParameterSymbol parameter
                ? parameter.getContainingDeclarationSymbol() : implicit.owner();
        if (owner instanceof FirAnonymousFunctionSymbol lambda) {
            var expected = ClassMembersKt.getMatchingParameterFunctionType(lambda.getFir());
            if (expected != null) {
                addDslAnnotations(context, CustomAnnotationTypeAttributeKt.getCustomAnnotations(expected), markers);
                collectDslMarkers(context, FunctionalTypeUtilsKt.receiverType(expected, context.getSession()), markers, seen);
            }
        }
        return markers;
    }

    private static void collectDslMarkers(CheckerContext context, ConeKotlinType type,
                                          Set<ClassId> markers, Set<ClassId> seen) {
        if (type == null || type instanceof ConeErrorType) return;
        addDslAnnotations(context, CustomAnnotationTypeAttributeKt.getCustomAnnotations(type), markers);
        var expanded = TypeExpansionUtilsKt.fullyExpandedType(context, type);
        if (expanded != type) {
            addDslAnnotations(context, CustomAnnotationTypeAttributeKt.getCustomAnnotations(expanded), markers);
        }
        var klass = ToSymbolUtilsKt.toClassSymbol(context, expanded);
        if (klass == null || !seen.add(klass.getClassId())) return;
        addDslAnnotations(context, klass.getResolvedAnnotationsWithClassIds(), markers);
        for (var supertype : klass.getResolvedSuperTypes()) collectDslMarkers(context, supertype, markers, seen);
    }

    private static void addDslAnnotations(CheckerContext context, List<FirAnnotation> annotations,
                                          Set<ClassId> markers) {
        var session = context.getSession();
        var provider = FirSymbolProviderKt.getSymbolProvider(session);
        for (var annotation : annotations) {
            var id = FirAnnotationUtilsKt.toAnnotationClassIdSafe(annotation, session);
            if (id == null) continue;
            var symbol = provider.getClassLikeSymbolByClassId(id);
            if (symbol != null && FirAnnotationUtilsKt.hasAnnotation(symbol, StandardClassIds.Annotations.INSTANCE.getDslMarker(), session)) {
                markers.add(id);
            }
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
        for (var candidate : correspondingReceivers(context, actual, required)) {
            var inferred = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
            if (!collectTypeArguments(required, candidate, variables, inferred) || inferred.isEmpty()) continue;
            var substitutor = ConeSubstitutorByMap.Companion.create(inferred, context.getSession(), false);
            if (validReceiverBindings(context, actual, required, inferred, substitutor)) return true;
        }
        return false;
    }

    private static List<ConeClassLikeType> correspondingReceivers(CheckerContext context,
                                                                  ConeClassLikeType actual, ConeKotlinType required) {
        if (required instanceof ConeClassLikeType shape && !actual.getLookupTag().equals(shape.getLookupTag())) {
            var types = TypeComponentsKt.getTypeContext(context.getSession());
            var supertypes = types.fastCorrespondingSupertypes(actual, types.typeConstructor(shape));
            return supertypes == null ? List.of() : supertypes;
        }
        return List.of(actual);
    }

    private static boolean validReceiverBindings(CheckerContext context, ConeClassLikeType actual, ConeKotlinType required,
                                                 Map<FirTypeParameterSymbol, ConeKotlinType> inferred,
                                                 ConeSubstitutor substitutor) {
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        return AbstractTypeChecker.INSTANCE.isSubtypeOf(types, actual, substitutor.substituteOrSelf(required), false)
                && typeBindingsSatisfyBounds(context, inferred, substitutor);
    }

    private static boolean typeBindingsSatisfyBounds(CheckerContext context,
                                                      Map<FirTypeParameterSymbol, ConeKotlinType> bindings,
                                                      ConeSubstitutor substitutor) {
        var types = TypeComponentsKt.getTypeContext(context.getSession());
        var checker = AbstractTypeChecker.INSTANCE;
        return bindings.entrySet().stream().allMatch(entry -> entry.getKey().getResolvedBounds().stream()
                .map(bound -> substitutor.substituteOrSelf(bound.getConeType()))
                .allMatch(bound -> !(bound instanceof ConeErrorType)
                        && checker.isSubtypeOf(types, entry.getValue(), bound, false)));
    }

    private static boolean unresolvedContextType(ConeKotlinType type) {
        return ConeTypeUtilsKt.contains(type, item -> item instanceof ConeTypeParameterType || item instanceof ConeErrorType);
    }

    private static Map<FirTypeParameterSymbol, ConeKotlinType> invariantReceiverBindings(
            CheckerContext context, ConeClassLikeType actual, FirCallableSymbol<?> symbol) {
        var required = symbol.getResolvedReceiverType();
        var variables = symbol.getOwnTypeParameterSymbols();
        if (!(required instanceof ConeClassLikeType) || variables.isEmpty()) return Map.of();
        Map<FirTypeParameterSymbol, ConeKotlinType> unique = Map.of();
        for (var candidate : correspondingReceivers(context, actual, required)) {
            var inferred = new LinkedHashMap<FirTypeParameterSymbol, ConeKotlinType>();
            if (!collectInvariantReceiverBindings(context, required, candidate, variables, inferred) || inferred.isEmpty()
                    || inferred.values().stream().anyMatch(CompletionRegistrar::unresolvedContextType)) return Map.of();
            var substitutor = ConeSubstitutorByMap.Companion.create(inferred, context.getSession(), false);
            if (!validReceiverBindings(context, actual, required, inferred, substitutor)) continue;
            if (!unique.isEmpty() && !unique.equals(inferred)) return Map.of();
            unique = inferred;
        }
        return unique;
    }

    // Only invariant, unprojected receiver slots fix an unknown type before call arguments are known.
    // For example, List<T> leaves T open to widening, while Box<T> fixes T to its actual argument.
    private static boolean collectInvariantReceiverBindings(CheckerContext context,
                                                            ConeKotlinType pattern, ConeKotlinType actual,
                                                            List<FirTypeParameterSymbol> variables,
                                                            Map<FirTypeParameterSymbol, ConeKotlinType> inferred) {
        if (pattern instanceof ConeTypeParameterType variable && !ConeTypeUtilsKt.isMarkedOrFlexiblyNullable(pattern)) {
            var parameter = variable.getLookupTag().getTypeParameterSymbol();
            if (variables.contains(parameter)) {
                var previous = inferred.putIfAbsent(parameter, actual);
                return previous == null || previous.equals(actual);
            }
        }
        if (!(pattern instanceof ConeClassLikeType left) || !(actual instanceof ConeClassLikeType right)
                || !left.getLookupTag().equals(right.getLookupTag())) return true;
        var klass = ToSymbolUtilsKt.toClassSymbol(context, left);
        if (klass == null) return false;
        var slots = klass.getTypeParameterSymbols();
        var formal = left.getTypeArguments();
        var concrete = right.getTypeArguments();
        if (formal.length != slots.size() || concrete.length != slots.size()) return false;
        for (int index = 0; index < slots.size(); index++) {
            if (slots.get(index).getVariance() == Variance.INVARIANT
                    && formal[index] instanceof ConeKotlinType expected && concrete[index] instanceof ConeKotlinType observed
                    && !collectInvariantReceiverBindings(context, expected, observed, variables, inferred)) return false;
        }
        return true;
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

    private static String memberWireName(Name visibleName) {
        var name = visibleName.asString();
        return IDENTIFIER.matcher(name).matches() ? name
                : "~" + Base64.getUrlEncoder().encodeToString(name.getBytes(StandardCharsets.UTF_8));
    }

    private static void reportMember(CheckerContext context, FirCallableSymbol<?> symbol, Name visibleName, int kind) {
        if (LOOKUP == null && !IDENTIFIER.matcher(visibleName.asString()).matches()) return;
        var name = memberWireName(visibleName);
        boolean delegated = false;
        for (int depth = 0; ; depth++) {
            if (depth > 32) return;
            var original = ClassMembersKt.getOriginalForSubstitutionOverrideAttr(symbol.getFir());
            if (original != null && original.getSymbol() != symbol) {
                symbol = original.getSymbol();
                continue;
            }
            if (LOOKUP == null || (!COMPLETE_SOURCE_SCOPE && !SCOPED_INTERFACE_DELEGATE_LOOKUP)
                    || !ClassMembersKt.isDelegated(symbol)) break;
            if (ClassMembersKt.isIntersectionOverride(symbol)) return;
            var wrapper = ClassMembersKt.getDelegatedWrapperData(symbol);
            if (wrapper == null || wrapper.getWrapped().getSymbol() == symbol) return;
            symbol = wrapper.getWrapped().getSymbol();
            delegated = true;
        }
        if (delegated && !sourceInterfaceMember(context, symbol)) return;
        var fileName = "-";
        var line = 0;
        if (symbol.getOrigin().getFromSource() && symbol.getSource() != null) {
            var file = declarationFile(context, symbol);
            if (file != null && file.getSourceFile() != null && file.getSourceFileLinesMapping() != null) {
                var candidate = file.getSourceFile().getName();
                if (BUFFER.matcher(candidate).matches()) {
                    fileName = candidate;
                    line = file.getSourceFileLinesMapping().getLineByOffset(declarationNameOffset(symbol.getSource())) + 1;
                }
            }
        }
        if (delegated) {
            if (line <= 0) return;
            System.out.println("GODOT_K2_INTERFACE_DELEGATE_CANDIDATE");
        }
        System.out.println("GODOT_K2_MEMBER " + kind + " " + name + " " + fileName + " " + line);
    }

    private static boolean sourceInterfaceMember(CheckerContext context, FirCallableSymbol<?> symbol) {
        if (ClassMembersKt.isIntersectionOverride(symbol) || !symbol.getOrigin().getFromSource()) return false;
        var id = symbol.getCallableId().getClassId();
        var source = symbol.getSource();
        if (id == null || id.isLocal() || source == null || source.getKind() != KtRealSourceElementKind.INSTANCE) return false;
        var owner = FirSymbolProviderKt.getSymbolProvider(context.getSession()).getClassLikeSymbolByClassId(id);
        return owner instanceof FirRegularClassSymbol type && type.getClassKind() == ClassKind.INTERFACE
                && type.getOrigin().getFromSource();
    }

    private static FirFile declarationFile(CheckerContext context, FirCallableSymbol<?> symbol) {
        // Native FIR has no CallableId for a local property. The exact symbol is in the active file.
        if (symbol instanceof FirLocalPropertySymbol) {
            var source = symbol.getSource();
            if (source.getKind() != KtRealSourceElementKind.INSTANCE) return null;
            var element = source.getElementType();
            // Each named destructuring entry is a separate local property in FIR.
            return element == KtNodeTypes.PROPERTY || element == KtNodeTypes.DESTRUCTURING_DECLARATION_ENTRY
                    || (element == KtNodeTypes.VALUE_PARAMETER && isScopedLocalParameter(source))
                    ? context.getContainingFileSymbol().getFir() : null;
        }
        var id = symbol.getCallableId();
        if (id == null) return null;
        return id.isLocal() ? context.getContainingFileSymbol().getFir()
                : FirProviderKt.getFirProvider(context.getSession()).getFirCallableContainerFile(symbol);
    }

    private static boolean isScopedLocalParameter(KtSourceElement source) {
        var tree = source.getTreeStructure();
        var parent = tree.getParent(source.getLighterASTNode());
        if (parent == null) return false;
        // Kotlin lowers both authored bindings to local properties, even though their syntax is a parameter.
        if (parent.getTokenType() == KtNodeTypes.FOR) return true;
        if (parent.getTokenType() != KtNodeTypes.VALUE_PARAMETER_LIST) return false;
        var enclosing = tree.getParent(parent);
        return enclosing != null && enclosing.getTokenType() == KtNodeTypes.CATCH;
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
