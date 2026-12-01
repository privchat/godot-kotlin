import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashSet;
import java.util.List;
import java.util.Map;

import java.util.Set;
import org.jetbrains.kotlin.KtNodeTypes;
import org.jetbrains.kotlin.analysis.api.AnalyzeKt;
import org.jetbrains.kotlin.analysis.api.KaSession;
import org.jetbrains.kotlin.analysis.api.base.KaConstantValue;
import org.jetbrains.kotlin.analysis.api.components.KaSubtypingErrorTypePolicy;
import org.jetbrains.kotlin.analysis.api.components.KaDiagnosticCheckerFilter;
import org.jetbrains.kotlin.analysis.api.resolution.KaCompoundArrayAccessCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaCompoundAssignOperation;
import org.jetbrains.kotlin.analysis.api.resolution.KaCompoundUnaryOperation;
import org.jetbrains.kotlin.analysis.api.resolution.KaCompoundVariableAccessCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaDelegatedConstructorCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaExplicitReceiverValue;
import org.jetbrains.kotlin.analysis.api.resolution.KaFunctionCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaImplicitInvokeCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaImplicitReceiverValue;
import org.jetbrains.kotlin.analysis.api.resolution.KaPartiallyAppliedSymbol;
import org.jetbrains.kotlin.analysis.api.resolution.KaReceiverValue;
import org.jetbrains.kotlin.analysis.api.resolution.KaSimpleVariableAccess;
import org.jetbrains.kotlin.analysis.api.resolution.KaSimpleVariableAccessCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaSingleCall;
import org.jetbrains.kotlin.analysis.api.resolution.KaSmartCastedReceiverValue;
import org.jetbrains.kotlin.analysis.api.resolution.KaSuccessCallInfo;
import org.jetbrains.kotlin.analysis.api.signatures.KaVariableSignature;
import org.jetbrains.kotlin.analysis.api.symbols.KaCallableSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaConstructorSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaContextParameterSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaKotlinPropertySymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaFunctionSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaLocalVariableSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedClassSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaNamedFunctionSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaReceiverParameterSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaSymbolOrigin;
import org.jetbrains.kotlin.analysis.api.symbols.KaTypeAliasSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaTypeParameterSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.KaValueParameterSymbol;
import org.jetbrains.kotlin.analysis.api.symbols.markers.KaTypeParameterOwnerSymbol;
import org.jetbrains.kotlin.analysis.api.types.KaClassType;
import org.jetbrains.kotlin.analysis.api.types.KaFunctionType;
import org.jetbrains.kotlin.analysis.api.types.KaDefinitelyNotNullType;
import org.jetbrains.kotlin.analysis.api.types.KaIntersectionType;
import org.jetbrains.kotlin.analysis.api.types.KaTypeParameterType;
import org.jetbrains.kotlin.analysis.api.diagnostics.KaSeverity;
import org.jetbrains.kotlin.analysis.api.types.KaType;
import org.jetbrains.kotlin.analysis.api.types.KaTypeArgumentWithVariance;
import org.jetbrains.kotlin.com.intellij.openapi.util.TextRange;
import org.jetbrains.kotlin.com.intellij.psi.PsiElement;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.com.intellij.psi.tree.IElementType;
import org.jetbrains.kotlin.com.intellij.psi.tree.TokenSet;
import org.jetbrains.kotlin.lexer.KtTokens;
import org.jetbrains.kotlin.name.ClassId;
import org.jetbrains.kotlin.name.FqName;
import org.jetbrains.kotlin.psi.KtArrayAccessExpression;
import org.jetbrains.kotlin.psi.KtBinaryExpression;
import org.jetbrains.kotlin.psi.KtBinaryExpressionWithTypeRHS;
import org.jetbrains.kotlin.psi.KtBlockExpression;
import org.jetbrains.kotlin.psi.KtCallElement;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtCallableReferenceExpression;
import org.jetbrains.kotlin.psi.KtCatchClause;
import org.jetbrains.kotlin.psi.KtClass;
import org.jetbrains.kotlin.psi.KtClassBody;
import org.jetbrains.kotlin.psi.KtClassOrObject;
import org.jetbrains.kotlin.psi.KtConstantExpression;
import org.jetbrains.kotlin.psi.KtConstructor;
import org.jetbrains.kotlin.psi.KtConstructorDelegationCall;
import org.jetbrains.kotlin.psi.KtDotQualifiedExpression;
import org.jetbrains.kotlin.psi.KtExpression;
import org.jetbrains.kotlin.psi.KtFunctionLiteral;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtIfExpression;
import org.jetbrains.kotlin.psi.KtImportDirective;
import org.jetbrains.kotlin.psi.KtLabeledExpression;
import org.jetbrains.kotlin.psi.KtLambdaArgument;
import org.jetbrains.kotlin.psi.KtLambdaExpression;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedDeclaration;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtObjectDeclaration;
import org.jetbrains.kotlin.psi.KtParameter;
import org.jetbrains.kotlin.psi.KtParenthesizedExpression;
import org.jetbrains.kotlin.psi.KtPostfixExpression;
import org.jetbrains.kotlin.psi.KtPrefixExpression;
import org.jetbrains.kotlin.psi.KtPrimaryConstructor;
import org.jetbrains.kotlin.psi.KtProperty;
import org.jetbrains.kotlin.psi.KtPropertyAccessor;
import org.jetbrains.kotlin.psi.KtPropertyDelegate;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;
import org.jetbrains.kotlin.psi.KtReturnExpression;
import org.jetbrains.kotlin.psi.KtSafeQualifiedExpression;
import org.jetbrains.kotlin.psi.KtStringTemplateExpression;
import org.jetbrains.kotlin.psi.KtSuperExpression;
import org.jetbrains.kotlin.psi.KtSuperTypeCallEntry;
import org.jetbrains.kotlin.psi.KtThisExpression;
import org.jetbrains.kotlin.psi.KtTryExpression;
import org.jetbrains.kotlin.psi.KtUnaryExpression;
import org.jetbrains.kotlin.psi.KtNullableType;
import org.jetbrains.kotlin.psi.KtProjectionKind;
import org.jetbrains.kotlin.psi.KtUserType;
import org.jetbrains.kotlin.psi.KtValueArgument;
import org.jetbrains.kotlin.psi.KtValueArgumentList;
import org.jetbrains.kotlin.psi.KtValueArgumentName;
import org.jetbrains.kotlin.psi.KtWhenEntry;
import org.jetbrains.kotlin.psi.KtWhenExpression;
import org.jetbrains.kotlin.psi.ValueArgument;
import org.jetbrains.kotlin.types.Variance;

public final class NativeSourceLookup {
    // Bound both the supplied arguments and the declaration. K2 still proves each parameter mapping.
    private static final int ARGUMENT_CEILING = 16;
    private static final int MEMBER_RECEIVER_HOPS = 3;
    private static final TokenSet CALLABLE_ARITHMETIC_OPERATORS = TokenSet.create(
            KtTokens.PLUS, KtTokens.MINUS, KtTokens.MUL, KtTokens.DIV, KtTokens.PERC);
    private static final Map<IElementType, String> CALLABLE_ASSIGNMENT_OPERATORS = Map.of(
            KtTokens.PLUSEQ, "plusAssign", KtTokens.MINUSEQ, "minusAssign", KtTokens.MULTEQ, "timesAssign",
            KtTokens.DIVEQ, "divAssign", KtTokens.PERCEQ, "remAssign");
    private static final TokenSet CALLABLE_COMPARISON_OPERATORS = TokenSet.create(
            KtTokens.LT, KtTokens.LTEQ, KtTokens.GT, KtTokens.GTEQ);
    private static final Map<IElementType, String> CALLABLE_RANGE_OPERATORS = Map.of(
            KtTokens.RANGE, "rangeTo", KtTokens.RANGE_UNTIL, "rangeUntil");
    private static final Set<String> NUMERIC_WRITEBACK_OWNERS = Set.of("Byte", "Short", "Int", "Long", "Float", "Double");
    private static final Set<String> NULLABLE_LITERAL_TYPES = Set.of(
            "kotlin.String", "kotlin.Boolean", "kotlin.Char", "kotlin.Byte", "kotlin.Short",
            "kotlin.Int", "kotlin.Long", "kotlin.Float", "kotlin.Double");

    public static void main(String[] args) {
        try {
            String result;
            var otherSources = Arrays.stream(args, 5, args.length).map(Path::of).toList();
            try (var project = NativeAnalysisSession.open(Path.of(args[0]), otherSources,
                    Path.of(args[1]), Path.of(args[2]), true)) {
                result = lookup(project.file(), Integer.parseInt(args[3]), Integer.parseInt(args[4]), project.files());
            }
            System.out.print(result);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static String lookup(KtFile file, int start, int end, List<KtFile> files) {
        var leaf = file.findElementAt(start);
        if (leaf == null || !(leaf.getParent() instanceof KtNameReferenceExpression reference)
                || reference.getReferencedNameElement() != leaf
                || leaf.getTextRange().getEndOffset() != end || PsiTreeUtil.hasErrorElements(file)) return "";
        if (reference.getParent() instanceof KtValueArgumentName label
                && label.getReferenceExpression() == reference
                && label.getParent() instanceof KtValueArgument argument
                && argument.getArgumentName() == label
                && argument.getParent() instanceof KtValueArgumentList arguments
                && arguments.getParent() instanceof KtCallExpression call
                && call.getValueArgumentList() == arguments) {
            return AnalyzeKt.analyze(file, session -> namedArgumentLocation(session, file, files, call, argument, label));
        }
        if (reference.getParent() instanceof KtCallableReferenceExpression callable
                && callable.getCallableReference() == reference) {
            if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))) return "";
            return AnalyzeKt.analyze(file, session -> callableReferenceLocation(session, file, files, callable, leaf.getText()));
        }
        if (reference.getParent() instanceof KtQualifiedExpression property
                && property.getSelectorExpression() == reference) {
            return propertyLocation(file, files, (KtExpression) property, leaf.getText());
        }
        if (!(reference.getParent() instanceof KtCallExpression call) || call.getCalleeExpression() != reference) {
            return propertyLocation(file, files, reference, leaf.getText());
        }
        if ((call.getValueArgumentList() == null && call.getLambdaArguments().isEmpty())
                || call.getValueArguments().size() > ARGUMENT_CEILING || call.getLambdaArguments().size() > 1) return "";
        var qualified = call.getParent() instanceof KtQualifiedExpression parent && parent.getSelectorExpression() == call
                ? parent : null;
        if (qualified != null && !(qualified instanceof KtDotQualifiedExpression)
                && !(qualified instanceof KtSafeQualifiedExpression)) return "";
        var arguments = call.getValueArguments();
        if (arguments.stream().anyMatch(argument -> !isLiteral(argument.getArgumentExpression())
                && !(argument.getArgumentExpression() instanceof KtNameReferenceExpression)
                && !(argument.getArgumentExpression() instanceof KtCallExpression)
                && !(argument.getArgumentExpression() instanceof KtLambdaExpression)
                && nestedArgumentCall(argument.getArgumentExpression()) == null
                && !isQualifiedPropertyArgument(argument.getArgumentExpression())
                && !(argument.getArgumentExpression() instanceof KtArrayAccessExpression)
                && !isInterpolatedString(argument.getArgumentExpression())
                && !isComputedArgument(argument.getArgumentExpression()))) return "";
        var hasComputed = arguments.stream().anyMatch(argument -> isComputedArgument(argument.getArgumentExpression()));
        if (hasComputed && !"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))) return "";
        var hasLambda = arguments.stream().anyMatch(argument -> argument.getArgumentExpression() instanceof KtLambdaExpression);
        return AnalyzeKt.analyze(file, session -> {
            var resolved = session.resolveCall(call);
            if (resolved == null || !matchesExplicitTypeArguments(session, call, resolved)
                    || hasComputed && hasExpressionErrors(session, file, qualified == null ? call : (KtExpression) qualified)) return "";
            if (resolved instanceof KaImplicitInvokeCall invoke) {
                return functionValueLocation(session, file, files, invoke, call, qualified, reference);
            }
            if (resolved.getSignature().getSymbol() instanceof KaConstructorSymbol constructor) {
                return constructorLocation(session, file, files, call, qualified, resolved, constructor, leaf.getText());
            }
            if (!(resolved.getSignature().getSymbol() instanceof KaNamedFunctionSymbol symbol)
                    || !withinSignature(symbol) || !concreteTypeArguments(resolved, symbol.getTypeParameters())
                    || !matchesArguments(session, resolved, arguments)) return "";
            // K2 can select a suspend symbol at an illegal call site. A complete
            // source scope and diagnostic-free call are required before navigation.
            if (symbol.isSuspend() && (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                    || hasExpressionErrors(session, file, qualified == null ? call : (KtExpression) qualified))) return "";
            var applied = resolved.getPartiallyAppliedSymbol();
            var dispatch = applied.getDispatchReceiver();
            boolean member = dispatch != null && symbol.getReceiverParameter() == null;
            if (member && session.getIntersectionOverriddenSymbols(symbol).size() > 1) return "";
            var original = member ? session.getFakeOverrideOriginal(symbol) : symbol;
            if (member && original instanceof KaNamedFunctionSymbol generated
                    && generated.getOrigin() == KaSymbolOrigin.SOURCE_MEMBER_GENERATED
                    && generated.getName().asString().equals("copy")) {
                var use = qualified == null ? call : (KtExpression) qualified;
                return generatedCopyLocation(session, file, files, use, applied, generated, leaf.getText());
            }
            if (!(original instanceof KaNamedFunctionSymbol authored)
                    || !(authored.getPsi() instanceof KtNamedFunction declaration)
                    || !(declaration.getContainingFile() instanceof KtFile target)
                    || declaration.getNameIdentifier() == null) return "";
            var name = declaration.getNameIdentifier();
            var requestedName = leaf.getText();
            if (requestedName.startsWith("`")) {
                return qualified == null ? escapedCallLocation(session, file, files, resolved, symbol, declaration,
                        target, call, reference, requestedName) : "";
            }
            if (symbol.getReceiverParameter() != null) {
                return extensionLocation(session, file, files, qualified == null ? call : (KtExpression) qualified,
                        qualified, resolved.getPartiallyAppliedSymbol(),
                        symbol, declaration, declaration.isLocal(), target, requestedName, 1);
            }
            boolean contextual = !symbol.getContextParameters().isEmpty();
            if (contextual && (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                    || !matchesContextArguments(session, file, applied))) return "";
            var inspected = qualified != null && (member || contextual) ? (KtExpression) qualified : call;
            if ((member || contextual || hasLambda || !symbol.getTypeParameters().isEmpty())
                    && hasExpressionErrors(session, file, inspected)) return "";
            String fileName;
            if (member) {
                if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                        || !matchesMemberReceiver(session, file, files, inspected, applied)
                        || !(declaration.getParent() instanceof KtClassBody body)
                        || !(body.getParent() instanceof KtClassOrObject owner)) return "";
                var callable = authored.getCallableId();
                if (callable == null || callable.getClassId() == null
                        || !callable.getClassId().asSingleFqName().equals(owner.getFqName())
                        || !requestedName.equals(callable.getCallableName().asString()) || !requestedName.equals(name.getText())
                        || !files.contains(target) || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                        || target.getVirtualFile() == null) return "";
                fileName = target == file ? "buffer.kt" : Path.of(target.getVirtualFile().getPath()).getFileName().toString();
            } else if (qualified instanceof KtSafeQualifiedExpression) {
                return "";
            } else if (target == file && declaration.isLocal()) {
                if (qualified != null || !name.getText().equals(requestedName)) return "";
                fileName = "buffer.kt";
            } else {
                if (declaration.getParent() != target || target.getVirtualFile() == null || !files.contains(target)
                        || files.stream().anyMatch(PsiTreeUtil::hasErrorElements) || symbol.getCallableId() == null) return "";
                if (target == file && (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                        || hasExpressionErrors(session, file, qualified == null ? call : (KtExpression) qualified))) return "";
                var callable = symbol.getCallableId();
                var canonicalName = callable.getCallableName().asString();
                if (!name.getText().equals(canonicalName) && !name.getText().equals("`" + canonicalName + "`")) return "";
                if (qualified != null) {
                    if (!requestedName.equals(canonicalName)
                            || !qualified.getReceiverExpression().getText().equals(callable.getPackageName().asString())) return "";
                } else {
                    var visibleImports = file.getImportDirectives().stream()
                            .filter(directive -> requestedName.equals(visibleImportName(directive))).toList();
                    if (visibleImports.isEmpty()) {
                        // Unimported top-level overloads are visible throughout the package.
                        // Accept the resolved declaration only with every project source in scope.
                        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                                || !requestedName.equals(canonicalName)
                                || !file.getPackageFqName().equals(callable.getPackageName())
                                || file.getImportDirectives().stream().anyMatch(KtImportDirective::isAllUnder)
                                || hasExpressionErrors(session, file, call)) return "";
                    } else {
                        var exactImports = visibleImports.stream()
                                .filter(directive -> callable.asSingleFqName().equals(directive.getImportedFqName())).toList();
                        if (exactImports.size() != 1 || visibleImports.size() > 1
                                && visibleImports.stream().anyMatch(directive -> directive.getAliasName() != null)) return "";
                    }
                }
                fileName = target == file ? "buffer.kt" : Path.of(target.getVirtualFile().getPath()).getFileName().toString();
            }
            long line = 1 + target.getText().substring(0, name.getTextOffset()).chars().filter(c -> c == '\n').count();
            return "LOOKUP false false\n1 " + requestedName + " " + fileName + " " + line;
        });
    }

    private static String generatedCopyLocation(KaSession session, KtFile file, List<KtFile> files,
                                                 KtExpression use, KaPartiallyAppliedSymbol<?, ?> applied,
                                                 KaNamedFunctionSymbol copy, String requestedName) {
        if (!"copy".equals(requestedName) || !"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || !(copy.getPsi() instanceof KtPrimaryConstructor primary)
                || !(primary.getContainingClassOrObject() instanceof KtClass owner) || !owner.hasModifier(KtTokens.DATA_KEYWORD)
                || owner.getPrimaryConstructor() != primary || owner.getNameIdentifier() == null
                || !(owner.getContainingFile() instanceof KtFile target) || !files.contains(target)
                || target.getVirtualFile() == null || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                || !matchesMemberReceiver(session, file, files, use, applied)
                || hasExpressionErrors(session, file, use)) return "";

        var callable = copy.getCallableId();
        if (callable == null || callable.getClassId() == null
                || !callable.getClassId().asSingleFqName().equals(owner.getFqName())) return "";
        var generated = copy.getValueParameters();
        var source = primary.getValueParameters();
        if (generated.size() != source.size()) return "";
        for (int index = 0; index < source.size(); index++) {
            var authored = source.get(index);
            var parameter = generated.get(index);
            if (!authored.hasValOrVar() || parameter.getPsi() != authored || !parameter.getHasDefaultValue()
                    || !parameter.getName().asString().equals(authored.getName())) return "";
        }
        // A synthesized copy has no authored function declaration. Its source anchor is the data class.
        return sourceLookupRow(file, target, owner.getNameIdentifier(), requestedName, 1);
    }

    private static String functionValueLocation(KaSession session, KtFile file, List<KtFile> files,
                                                KaImplicitInvokeCall invoke, KtCallExpression call, KtQualifiedExpression qualified,
                                                KtNameReferenceExpression reference) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || !call.getLambdaArguments().isEmpty() || !call.getTypeArguments().isEmpty()
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)) return "";
        var applied = invoke.getPartiallyAppliedSymbol();
        if (!(applied.getDispatchReceiver() instanceof KaExplicitReceiverValue dispatch)
                || dispatch.getExpression() != reference || dispatch.isSafeNavigation()
                || !(dispatch.getType() instanceof KaFunctionType type) || !concreteType(type)
                || type.isSuspend() || type.getHasReceiver() || type.getHasContextReceivers()
                || applied.getExtensionReceiver() != null) return "";
        var invoked = invoke.getSignature().getSymbol().getCallableId();
        if (invoked == null || invoked.getClassId() == null || !invoked.getPackageName().asString().equals("kotlin")
                || !invoked.getClassId().getRelativeClassName().asString().equals("Function" + type.getArity())
                || !invoked.getCallableName().asString().equals("invoke")
                || !matchesArguments(session, invoke, call.getValueArguments())) return "";

        if (!(session.resolveToCall(reference) instanceof KaSuccessCallInfo success)
                || !(success.getCall() instanceof KaSimpleVariableAccessCall read)
                || !(read.getSimpleAccess() instanceof KaSimpleVariableAccess.Read)) return "";
        var binding = read.getPartiallyAppliedSymbol();
        var variable = binding.getSignature().getSymbol();
        if (binding.getExtensionReceiver() != null || !variable.equals(session.resolveSymbol(reference))
                || !session.semanticallyEquals(type, binding.getSignature().getReturnType(), KaSubtypingErrorTypePolicy.STRICT)) return "";
        var spelling = reference.getReferencedName();
        // K2 represents a member function value as an intrinsic invoke plus a separate property read.
        // Check the property's receiver and authored declaration before returning its location.
        if (binding.getDispatchReceiver() != null && variable instanceof KaKotlinPropertySymbol member) {
            return memberPropertyLocation(session, file, files, qualified == null ? call : (KtExpression) qualified,
                    binding, member, spelling);
        }
        if (qualified != null || binding.getDispatchReceiver() != null || hasExpressionErrors(session, file, call)
                || !(variable.getPsi() instanceof KtNamedDeclaration declaration)
                || !(declaration.getContainingFile() instanceof KtFile target)
                || !files.contains(target) || target.getVirtualFile() == null) return "";
        var name = declaration.getNameIdentifier();
        if (name == null) return "";
        if (variable instanceof KaValueParameterSymbol && declaration instanceof KtParameter parameter) {
            if (target != file || parameter.getOwnerFunction() == null || !spelling.equals(name.getText())) return "";
        } else if (variable instanceof KaLocalVariableSymbol && declaration instanceof KtProperty property) {
            if (target != file || !property.isLocal() || property.isVar() || property.hasDelegate()
                    || !spelling.equals(name.getText())) return "";
        } else if (variable instanceof KaKotlinPropertySymbol property && declaration instanceof KtProperty source) {
            var id = property.getCallableId();
            if (source.getParent() != target || source.isVar() || source.hasDelegate() || id == null || id.getClassId() != null
                    || !property.getContextParameters().isEmpty() || !name.getText().equals(id.getCallableName().asString())
                    || !referenceImportMatches(file, spelling, id.asSingleFqName(), id.getCallableName().asString())) return "";
        } else {
            return "";
        }
        return sourceLookupRow(file, target, name, spelling, 4);
    }

    private static String namedArgumentLocation(KaSession session, KtFile file, List<KtFile> files,
                                                KtCallExpression call, KtValueArgument argument, KtValueArgumentName label) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || !(call.getCalleeExpression() instanceof KtNameReferenceExpression callee)
                || call.getLambdaArguments().size() > 1 || call.getValueArguments().size() > ARGUMENT_CEILING
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)) return "";
        var qualified = call.getParent() instanceof KtQualifiedExpression parent && parent.getSelectorExpression() == call
                ? parent : null;
        if (qualified != null && !(qualified instanceof KtDotQualifiedExpression)
                && !(qualified instanceof KtSafeQualifiedExpression)) return "";
        var inspected = qualified == null ? call : (KtExpression) qualified;
        var resolved = session.resolveCall(call);
        if (resolved == null || !matchesExplicitTypeArguments(session, call, resolved)) return "";
        var applied = resolved.getPartiallyAppliedSymbol();
        var symbol = resolved.getSignature().getSymbol();
        if (!(symbol instanceof KaConstructorSymbol || symbol instanceof KaNamedFunctionSymbol)
                || !(symbol instanceof KaTypeParameterOwnerSymbol generic)
                || !withinSignature(symbol) || !matchesContextArguments(session, file, applied)
                || !concreteTypeArguments(resolved, generic.getTypeParameters())
                || !matchesArguments(session, resolved, call.getValueArguments())
                || hasExpressionErrors(session, file, inspected)) return "";

        var declaration = symbol.getPsi();
        if (symbol instanceof KaNamedFunctionSymbol function && applied.getExtensionReceiver() != null) {
            if (!(declaration instanceof KtNamedFunction source) || source.getNameIdentifier() == null
                    || extensionLocation(session, file, files, inspected, qualified, applied, function, source,
                            source.isLocal(), source.getContainingKtFile(), callee.getText(), 1).isEmpty()) return "";
        } else if (symbol instanceof KaNamedFunctionSymbol function && applied.getDispatchReceiver() != null) {
            if (!matchesMemberReceiver(session, file, files, inspected, applied)
                    || session.getIntersectionOverriddenSymbols(function).size() > 1
                    || !(session.getFakeOverrideOriginal(function) instanceof KaNamedFunctionSymbol original)) return "";
            declaration = original.getPsi();
        } else if ((qualified != null || applied.getDispatchReceiver() != null || applied.getExtensionReceiver() != null)
                && (!(symbol instanceof KaConstructorSymbol constructor)
                    || !matchesInnerConstructorReceiver(session, file, files, inspected, applied, constructor, callee.getText()))) {
            return "";
        }

        // The named wrapper is absent from K2's mapping. Use the exact value expression
        // instead of looking for the same name in the declaration's parameter list.
        var mapped = resolved.getValueArgumentMapping().get(argument.getArgumentExpression());
        if (mapped == null || !label.getAsName().equals(mapped.getSymbol().getName())
                || !(mapped.getSymbol().getPsi() instanceof KtParameter parameter)
                || !(parameter.getContainingFile() instanceof KtFile target) || !files.contains(target)
                || target.getVirtualFile() == null || parameter.getNameIdentifier() == null) return "";
        var owner = parameter.getOwnerFunction();
        if (owner == null || owner != declaration
                && !(symbol instanceof KaConstructorSymbol constructor && constructor.isPrimary()
                    && owner instanceof KtPrimaryConstructor primary && primary.getContainingClassOrObject() == declaration)) return "";

        var name = label.getReferenceExpression().getText();
        return name.equals(parameter.getNameIdentifier().getText())
                ? sourceLookupRow(file, target, parameter.getNameIdentifier(), name, 0) : "";
    }

    private static String escapedCallLocation(KaSession session, KtFile file, List<KtFile> files,
                                              KaFunctionCall<?> resolved, KaNamedFunctionSymbol symbol,
                                              KtNamedFunction declaration, KtFile target, KtCallExpression call,
                                              KtNameReferenceExpression reference, String spelling) {
        // Leave receiver, local, and incomplete-scope escaped names to the exact compiler fallback.
        var applied = resolved.getPartiallyAppliedSymbol();
        var id = symbol.getCallableId();
        var name = declaration.getNameIdentifier();
        String requested = reference.getReferencedName();
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || applied.getDispatchReceiver() != null || applied.getExtensionReceiver() != null
                || !symbol.getContextParameters().isEmpty() || id == null || id.getClassId() != null
                || target == file || declaration.getParent() != target || !files.contains(target)
                || target.getVirtualFile() == null || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                || name == null || !spelling.equals("`" + requested + "`") || !spelling.equals(name.getText())
                || !requested.equals(id.getCallableName().asString())
                || hasExpressionErrors(session, file, call)) return "";
        var imports = file.getImportDirectives().stream()
                .filter(directive -> requested.equals(visibleImportName(directive))).toList();
        if (imports.size() != 1 || !id.asSingleFqName().equals(imports.get(0).getImportedFqName())) return "";
        String encoded = "~" + Base64.getUrlEncoder().encodeToString(requested.getBytes(StandardCharsets.UTF_8));
        return sourceLookupRow(file, target, name, encoded, 1);
    }

    private record CallableReferenceContext(KaType expected, TextRange scope) {}

    private static CallableReferenceContext callableReferenceContext(KaSession session, KtExpression expression,
                                                                     KtCallableReferenceExpression reference) {
        var expected = session.getExpectedType(expression);
        var parent = expression.getParent();
        if (parent instanceof KtCallExpression invocation && invocation.getCalleeExpression() == expression) {
            return invokedReferenceContext(session, invocation, expression, reference, invocation);
        }
        if (parent instanceof KtQualifiedExpression qualified && qualified.getReceiverExpression() == expression
                && qualified.getSelectorExpression() instanceof KtCallExpression invocation
                && invocation.getCalleeExpression() instanceof KtNameReferenceExpression name
                && name.getReferencedName().equals("invoke")) {
            return invokedReferenceContext(session, invocation, expression, reference, qualified);
        }
        if (parent instanceof KtProperty property && property.getInitializer() == expression
                && property.getTypeReference() != null) {
            return new CallableReferenceContext(session.getType(property.getTypeReference()), property.getTextRange());
        }
        if (parent instanceof KtParameter parameter && parameter.getDefaultValue() == expression
                && (parameter.getOwnerFunction() instanceof KtNamedFunction
                        || parameter.getOwnerFunction() instanceof KtConstructor<?>)
                && parameter.getTypeReference() != null) {
            return new CallableReferenceContext(session.getType(parameter.getTypeReference()), parameter.getTextRange());
        }
        if (parent instanceof KtNamedFunction function && function.getBodyExpression() == expression
                && function.getTypeReference() != null) {
            return new CallableReferenceContext(session.getType(function.getTypeReference()), function.getTextRange());
        }
        if (parent instanceof KtPropertyAccessor accessor && accessor.getBodyExpression() == expression) {
            return callableGetterContext(session, accessor);
        }
        if (parent instanceof KtReturnExpression returned && returned.getReturnedExpression() == expression
                && returned.getTargetLabel() == null) {
            var target = session.getTargetSymbol(returned);
            if (target != null && target.getPsi() instanceof KtPropertyAccessor accessor
                    && accessor.getBodyExpression() != null && PsiTreeUtil.isAncestor(accessor.getBodyExpression(), returned, true)) {
                return callableGetterContext(session, accessor);
            }
            if (target instanceof KaNamedFunctionSymbol functionSymbol
                    && functionSymbol.getPsi() instanceof KtNamedFunction function && function.getBodyExpression() != null
                    && PsiTreeUtil.isAncestor(function.getBodyExpression(), returned, true)
                    && function.getTypeReference() != null) {
                return new CallableReferenceContext(functionSymbol.getReturnType(), returned.getTextRange());
            }
        }
        if (parent instanceof KtBinaryExpression assignment && assignment.getRight() == expression
                && assignment.getOperationToken() == KtTokens.EQ
                && session.resolveToCall(assignment) instanceof KaSuccessCallInfo success) {
            if (assignment.getLeft() instanceof KtArrayAccessExpression indexed
                    && success.getCall() instanceof KaFunctionCall<?> setter) {
                return indexedCallableValueContext(session, setter, indexed, assignment, expression, reference, expected);
            }
            if (success.getCall() instanceof KaSimpleVariableAccessCall access
                    && access.getSimpleAccess() instanceof KaSimpleVariableAccess.Write write
                    && write.getValue() != null && PsiTreeUtil.isAncestor(expression, write.getValue(), false)) {
                var type = access.getPartiallyAppliedSymbol().getSignature().getReturnType();
                if (concreteType(type) && (expected == null || session.semanticallyEquals(type, expected, KaSubtypingErrorTypePolicy.STRICT))) {
                    return new CallableReferenceContext(type, assignment.getTextRange());
                }
            }
        }
        if (parent != null && parent.getParent() instanceof KtArrayAccessExpression indexed
                && indexed.getIndicesNode() == parent && indexed.getIndexExpressions().contains(expression)) {
            return indexedCallableArgumentContext(session, indexed, expression, reference, expected);
        }
        if (parent instanceof KtBinaryExpression membership && membership.getLeft() == expression
                && (membership.getOperationToken() == KtTokens.IN_KEYWORD || membership.getOperationToken() == KtTokens.NOT_IN)
                && session.resolveCall(membership) instanceof KaFunctionCall<?> contains
                && matchesSingleArgumentOperator(contains, membership.getRight(), "contains")) {
            return callableArgumentContext(session, contains, expression, reference, expected, membership);
        }
        if (parent instanceof KtBinaryExpression binary && binary.getRight() == expression) {
            var token = binary.getOperationToken();
            var rangeOperator = CALLABLE_RANGE_OPERATORS.get(token);
            if (rangeOperator != null
                    && session.resolveCall(binary) instanceof KaFunctionCall<?> range
                    && matchesSingleArgumentOperator(range, binary.getLeft(), rangeOperator)) {
                return callableArgumentContext(session, range, expression, reference, expected, binary);
            }
            if (CALLABLE_COMPARISON_OPERATORS.contains(token)
                    && session.resolveCall(binary) instanceof KaFunctionCall<?> compare
                    && matchesSingleArgumentOperator(compare, binary.getLeft(), "compareTo")) {
                return callableArgumentContext(session, compare, expression, reference, expected, binary);
            }
            var assignmentOperator = CALLABLE_ASSIGNMENT_OPERATORS.get(token);
            if (assignmentOperator != null
                    && session.resolveCall(binary) instanceof KaFunctionCall<?> assignment
                    && matchesSingleArgumentOperator(assignment, binary.getLeft(), assignmentOperator)) {
                return callableArgumentContext(session, assignment, expression, reference, expected, binary);
            }
            boolean infix = token == KtTokens.IDENTIFIER;
            if ((infix || CALLABLE_ARITHMETIC_OPERATORS.contains(token))
                    && session.resolveCall(binary) instanceof KaFunctionCall<?> call
                    && (infix || call.getSignature().getSymbol() instanceof KaNamedFunctionSymbol operator && operator.isOperator())) {
                return callableArgumentContext(session, call, expression, reference, expected, binary);
            }
        }
        if (parent instanceof KtValueArgument argument && argument.getArgumentExpression() == expression) {
            if (argument.getParent() instanceof KtValueArgumentList arguments
                    && arguments.getParent() instanceof KtCallElement delegated && delegated.getValueArgumentList() == arguments
                    && (delegated instanceof KtSuperTypeCallEntry || delegated instanceof KtConstructorDelegationCall)) {
                return delegatedConstructorReferenceContext(session, delegated, expression, reference, expected);
            }
            var call = callableArgumentCall(argument);
            if (call == null || call.getValueArguments().size() > ARGUMENT_CEILING) return null;
            var qualified = call.getParent() instanceof KtQualifiedExpression owner && owner.getSelectorExpression() == call
                    ? owner : call;
            return callableArgumentContext(session, session.resolveCall(call), expression, reference, expected, qualified);
        }
        return null;
    }

    private static CallableReferenceContext delegatedConstructorReferenceContext(
            KaSession session, KtCallElement syntax, KtExpression value,
            KtCallableReferenceExpression reference, KaType expected) {
        var arguments = syntax.getValueArguments();
        if (arguments.size() > ARGUMENT_CEILING || !syntax.getLambdaArguments().isEmpty()
                || !(session.resolveToCall(syntax) instanceof KaSuccessCallInfo success)
                || !(success.getCall() instanceof KaDelegatedConstructorCall delegated)) return null;
        boolean toThis = syntax instanceof KtConstructorDelegationCall call && call.isCallToThis();
        if (syntax instanceof KtConstructorDelegationCall call && call.isImplicit()
                || (delegated.getKind() == KaDelegatedConstructorCall.Kind.THIS_CALL) != toThis) return null;
        var symbol = delegated.getSignature().getSymbol();
        if (!withinSignature(symbol) || !symbol.getContextParameters().isEmpty()
                || delegated.getExtensionReceiver() != null || !delegated.getContextArguments().isEmpty()
                || !concreteTypeArguments(delegated, symbol.getTypeParameters())
                || !matchesArguments(session, delegated, arguments, value)) return null;
        var mapping = delegated.getValueArgumentMapping();
        var parameter = mapping.getOrDefault(value, mapping.get(reference));
        if (parameter == null || parameter.getSymbol().isVararg() || !concreteType(parameter.getReturnType())
                || expected != null && !session.semanticallyEquals(parameter.getReturnType(), expected,
                        KaSubtypingErrorTypePolicy.STRICT)) return null;
        // The reference's function type and diagnostics are checked with the full delegation range by the caller.
        return new CallableReferenceContext(parameter.getReturnType(), syntax.getTextRange());
    }

    private static CallableReferenceContext invokedReferenceContext(KaSession session, KtCallExpression invocation,
                                                                    KtExpression callee, KtCallableReferenceExpression reference,
                                                                    KtExpression scope) {
        var referenceType = session.getExpressionType(reference);
        // PSI includes trailing lambdas in the value-argument list and the resolved parameter mapping.
        var arguments = invocation.getValueArguments();
        if (!concreteType(referenceType) || arguments.size() > ARGUMENT_CEILING
                || !invocation.getTypeArguments().isEmpty()) return null;
        boolean implicit = scope == invocation;
        var invoke = session.resolveCall(invocation);
        if (invoke == null || (invoke instanceof KaImplicitInvokeCall) != implicit || invoke.getExtensionReceiver() != null
                || !(invoke.getDispatchReceiver() instanceof KaExplicitReceiverValue receiver)
                || (implicit ? receiver.getExpression() != callee : !PsiTreeUtil.isAncestor(callee, receiver.getExpression(), false))
                || receiver.isSafeNavigation() != (scope instanceof KtSafeQualifiedExpression)
                || !(receiver.getType() instanceof KaFunctionType type) || !type.isReflectType()
                || !concreteType(type) || !session.semanticallyEquals(type, referenceType, KaSubtypingErrorTypePolicy.STRICT)) return null;
        var symbol = invoke.getSignature().getSymbol().getCallableId();
        if (symbol == null || !type.getClassId().equals(symbol.getClassId())
                || !symbol.getPackageName().asString().equals("kotlin.reflect")
                || !symbol.getCallableName().asString().equals("invoke")
                || !matchesArguments(session, invoke, arguments)) return null;
        return new CallableReferenceContext(type, scope.getTextRange());
    }

    private static CallableReferenceContext indexedCallableArgumentContext(KaSession session, KtArrayAccessExpression indexed,
                                                                           KtExpression expression, KtCallableReferenceExpression reference,
                                                                           KaType expected) {
        if (indexed.getIndexExpressions().size() > ARGUMENT_CEILING) return null;
        KtExpression call = indexed;
        if (indexed.getParent() instanceof KtBinaryExpression assignment && assignment.getLeft() == indexed
                && KtTokens.ALL_ASSIGNMENTS.contains(assignment.getOperationToken())) call = assignment;
        if (indexed.getParent() instanceof KtUnaryExpression unary && unary.getBaseExpression() == indexed
                && (unary.getOperationToken() == KtTokens.PLUSPLUS || unary.getOperationToken() == KtTokens.MINUSMINUS)) call = unary;
        if (!(session.resolveToCall(call) instanceof KaSuccessCallInfo success)) return null;
        if (success.getCall() instanceof KaCompoundArrayAccessCall compound) {
            var indices = indexed.getIndexExpressions();
            var slot = indices.indexOf(expression);
            var getter = compound.getGetterCall();
            var setter = compound.getSetterCall();
            if (slot < 0 || !indices.equals(compound.getIndexArguments())
                    || !matchesIndexedOperatorReceiver(getter, indexed, "get")
                    || !matchesIndexedOperatorReceiver(setter, indexed, "set")) return null;
            var parameters = setter.getSignature().getValueParameters();
            // The synthesized setter map can associate an index with its final value parameter.
            // With exact positional arity and no varargs, the substituted setter signature proves the index slot.
            if (parameters.size() != indices.size() + 1 || parameters.stream().anyMatch(parameter -> parameter.getSymbol().isVararg())) return null;
            var read = callableArgumentContext(session, getter, expression, reference, expected, call);
            var writeType = parameters.get(slot).getReturnType();
            return read != null && concreteType(writeType)
                    && session.semanticallyEquals(read.expected(), writeType, KaSubtypingErrorTypePolicy.STRICT) ? read : null;
        }
        if (!(success.getCall() instanceof KaFunctionCall<?> resolved)
                || !matchesIndexedOperatorReceiver(resolved, indexed, call == indexed ? "get" : "set")) return null;
        return callableArgumentContext(session, resolved, expression, reference, expected, call);
    }

    private static CallableReferenceContext indexedCallableValueContext(KaSession session, KaFunctionCall<?> setter,
                                                                        KtArrayAccessExpression indexed, KtBinaryExpression assignment,
                                                                        KtExpression expression, KtCallableReferenceExpression reference,
                                                                        KaType expected) {
        var indices = indexed.getIndexExpressions();
        var parameters = setter.getSignature().getValueParameters();
        var mapping = setter.getValueArgumentMapping();
        if (indices.isEmpty() || indices.size() >= ARGUMENT_CEILING || parameters.size() != indices.size() + 1
                || mapping.size() != parameters.size() || !matchesIndexedOperatorReceiver(setter, indexed, "set")
                || parameters.stream().anyMatch(parameter -> parameter.getSymbol().isVararg())) return null;
        for (int slot = 0; slot < indices.size(); slot++) {
            var index = indices.get(slot);
            var argument = mapping.get(index);
            var actual = session.getExpressionType(index);
            if (argument == null || !argument.getSymbol().equals(parameters.get(slot).getSymbol())
                    || !concreteType(actual) || !concreteType(argument.getReturnType())
                    || !session.isSubtypeOf(actual, argument.getReturnType(), KaSubtypingErrorTypePolicy.STRICT)) return null;
        }
        var value = mapping.getOrDefault(expression, mapping.get(reference));
        if (value == null || !value.getSymbol().equals(parameters.get(indices.size()).getSymbol())) return null;
        return callableArgumentContext(session, setter, expression, reference, expected, assignment);
    }

    private static boolean matchesIndexedOperatorReceiver(KaFunctionCall<?> resolved, KtArrayAccessExpression indexed,
                                                          String name) {
        return matchesOperatorReceiver(resolved, indexed.getArrayExpression(), name);
    }

    private static boolean matchesSingleArgumentOperator(KaFunctionCall<?> resolved, KtExpression receiver, String name) {
        var parameters = resolved.getSignature().getValueParameters();
        return matchesOperatorReceiver(resolved, receiver, name)
                && resolved.getValueArgumentMapping().size() == 1
                && parameters.size() == 1 && !parameters.get(0).getSymbol().isVararg();
    }

    private static boolean matchesOperatorReceiver(KaFunctionCall<?> resolved, KtExpression receiverExpression, String name) {
        if (!(resolved.getSignature().getSymbol() instanceof KaNamedFunctionSymbol operator)
                || !operator.isOperator() || !operator.getName().asString().equals(name)) return false;
        var applied = resolved.getPartiallyAppliedSymbol();
        var receiver = applied.getExtensionReceiver() == null ? applied.getDispatchReceiver() : applied.getExtensionReceiver();
        return receiver instanceof KaExplicitReceiverValue explicit && explicit.getExpression() == receiverExpression
                && !explicit.isSafeNavigation() && concreteType(explicit.getType());
    }

    private static CallableReferenceContext callableArgumentContext(KaSession session, KaFunctionCall<?> resolved,
                                                                    KtExpression expression, KtCallableReferenceExpression reference,
                                                                    KaType expected, KtExpression call) {
        if (resolved == null) return null;
        var mapping = resolved.getValueArgumentMapping();
        var mapped = mapping.getOrDefault(expression, mapping.get(reference));
        if (mapped == null && expression instanceof KtLabeledExpression label) mapped = mapping.get(label.getBaseExpression());
        if (mapped == null || !concreteType(mapped.getReturnType())
                || expected != null && !session.semanticallyEquals(mapped.getReturnType(), expected, KaSubtypingErrorTypePolicy.STRICT)) return null;
        var property = delegatedProperty(session, call);
        var scope = property == null ? call : property;
        return new CallableReferenceContext(mapped.getReturnType(), scope.getTextRange());
    }

    private static KtProperty delegatedProperty(KaSession session, KtExpression value) {
        // The getValue contract can fail on the property even when its factory call resolves.
        for (int depth = 0; depth <= 8; depth++) {
            if (value.getParent() instanceof KtPropertyDelegate delegate && delegate.getExpression() == value
                    && delegate.getParent() instanceof KtProperty property && property.getDelegate() == delegate) return property;
            var outer = enclosingCallableReferenceValue(session, value);
            if (outer == null || outer instanceof KtLambdaExpression) return null;
            value = outer;
        }
        return null;
    }

    private static CallableReferenceContext callableGetterContext(KaSession session, KtPropertyAccessor getter) {
        var property = getter.getProperty();
        if (!getter.isGetter() || property.getGetter() != getter || property.getTypeReference() == null) return null;
        var type = session.getFullyExpandedType(session.getType(property.getTypeReference()));
        return new CallableReferenceContext(type, property.getTextRange());
    }

    private static KtCallExpression callableArgumentCall(KtValueArgument argument) {
        var parent = argument.getParent();
        if (argument instanceof KtLambdaArgument trailing && parent instanceof KtCallExpression call
                && call.getLambdaArguments().size() == 1 && call.getLambdaArguments().get(0) == trailing) return call;
        if (parent instanceof KtValueArgumentList arguments && arguments.getParent() instanceof KtCallExpression call
                && call.getValueArgumentList() == arguments) return call;
        return null;
    }

    private static KtExpression enclosingCallableReferenceValue(KaSession session, KtExpression expression) {
        var parent = expression.getParent();
        if (parent instanceof KtParenthesizedExpression group && group.getExpression() == expression) return group;
        if (parent instanceof KtLabeledExpression labeled && labeled.getBaseExpression() == expression) return labeled;
        if (parent instanceof KtBinaryExpression choice && choice.getOperationToken() == KtTokens.ELVIS
                && (choice.getLeft() == expression || choice.getRight() == expression)) return choice;
        if (parent instanceof KtReturnExpression returned && returned.getReturnedExpression() == expression
                && returned.getTargetLabel() != null) {
            var target = session.getTargetSymbol(returned);
            if (target != null && target.getPsi() instanceof KtFunctionLiteral literal
                    && literal.getParent() instanceof KtLambdaExpression lambda
                    && PsiTreeUtil.isAncestor(literal, returned, true)) return lambda;
            return null;
        }
        if (parent instanceof KtBlockExpression block) {
            var statements = block.getStatements();
            if (statements.isEmpty() || statements.get(statements.size() - 1) != expression) return null;
            expression = block;
            parent = block.getParent();
        }
        if (parent instanceof KtFunctionLiteral literal && literal.getBodyExpression() == expression
                && literal.getParent() instanceof KtLambdaExpression lambda) return lambda;
        if (parent instanceof KtWhenEntry entry && entry.getExpression() == expression
                && entry.getParent() instanceof KtWhenExpression choice) return choice;
        if (parent instanceof KtTryExpression attempt && attempt.getTryBlock() == expression) return attempt;
        if (parent instanceof KtCatchClause caught && caught.getCatchBody() == expression
                && caught.getParent() instanceof KtTryExpression attempt) return attempt;
        if (parent != null && parent.getParent() instanceof KtIfExpression choice
                && (choice.getThen() == expression || choice.getElse() == expression)) return choice;
        return null;
    }

    private static String callableReferenceLocation(KaSession session, KtFile file, List<KtFile> files,
                                                    KtCallableReferenceExpression expression, String requestedName) {
        KtExpression contextual = expression;
        int encloses = 0;
        int lambdaResults = 0;
        KtExpression outer;
        while ((outer = enclosingCallableReferenceValue(session, contextual)) != null) {
            if (++encloses > 8) return "";
            if (outer instanceof KtLambdaExpression) lambdaResults++;
            contextual = outer;
        }
        var context = callableReferenceContext(session, contextual, expression);
        if (context == null) return "";
        // Resolve explicit type aliases and nullable function syntax before checking the callable shape.
        var expectedType = session.getFullyExpandedType(context.expected());
        for (int result = 0; result < lambdaResults; result++) {
            if (!(expectedType instanceof KaFunctionType lambda) || !concreteType(lambda)
                    || lambda.getHasContextReceivers() || receiverInclusiveArity(lambda) > ARGUMENT_CEILING) return "";
            expectedType = session.getFullyExpandedType(lambda.getReturnType());
        }
        var actualType = session.getExpressionType(expression);
        // K2 compares the callable's first argument with an explicit function receiver.
        // A receiver annotation on the expected function type is not a separate overload.
        if (!(expectedType instanceof KaFunctionType expected)
                || expected.getHasContextReceivers()
                || receiverInclusiveArity(expected) > ARGUMENT_CEILING || !concreteType(expected) || !concreteType(actualType)
                || !session.isSubtypeOf(actualType, expected, KaSubtypingErrorTypePolicy.STRICT)) return "";
        if (hasExpressionErrors(session, file, context.scope())) return "";
        var resolved = session.resolveCall(expression);
        if (resolved == null) return "";
        var symbol = resolved.getSignature().getSymbol();
        if (!symbol.getContextParameters().isEmpty() || !resolved.getContextArguments().isEmpty()) return "";
        var receiver = expression.getReceiverExpression();
        if (symbol instanceof KaConstructorSymbol constructor) {
            if (expected.isSuspend() || receiver != null || resolved.getDispatchReceiver() != null
                    || resolved.getExtensionReceiver() != null
                    || !withinSignature(constructor)
                    || !concreteTypeArguments(resolved, constructor.getTypeParameters())) return "";
            return constructorSourceLocation(file, files, null, constructor, requestedName, false);
        }

        if (symbol.getOrigin() == KaSymbolOrigin.INTERSECTION_OVERRIDE
                || session.getIntersectionOverriddenSymbols(symbol).size() > 1) return "";
        // Fake members on the subclass retain the resolved signature. Open the
        // declaration on the original owner, including a single delegated contract.
        var original = session.getFakeOverrideOriginal(symbol);
        if (symbol.getOrigin() == KaSymbolOrigin.DELEGATED) {
            var overridden = session.getDirectlyOverriddenSymbols(symbol).iterator();
            if (!overridden.hasNext() || !session.getFakeOverrideOriginal(overridden.next()).equals(original)
                    || overridden.hasNext()) return "";
        }

        KtNamedDeclaration declaration;
        int kind;
        if (symbol instanceof KaNamedFunctionSymbol function && function.isSuspend() == expected.isSuspend()
                && withinSignature(function) && concreteTypeArguments(resolved, function.getTypeParameters())
                && original.getPsi() instanceof KtNamedFunction source) {
            declaration = source;
            kind = 1;
        } else if (!expected.isSuspend() && symbol instanceof KaKotlinPropertySymbol property
                && property.getTypeParameters().isEmpty()
                && original.getPsi() instanceof KtNamedDeclaration source
                && (source instanceof KtProperty || source instanceof KtParameter parameter && parameter.hasValOrVar())) {
            declaration = source;
            kind = 4;
        } else {
            return "";
        }

        var name = declaration.getNameIdentifier();
        var id = original.getCallableId();
        var selectedId = symbol.getCallableId();
        if (name == null || id == null || selectedId == null || !selectedId.getCallableName().equals(id.getCallableName())
                || !(declaration.getContainingFile() instanceof KtFile target)
                || !files.contains(target) || target.getVirtualFile() == null
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)) return "";
        var canonical = id.getCallableName().asString();
        if (!name.getText().equals(canonical) && !name.getText().equals("`" + canonical + "`")) return "";
        var dispatch = resolved.getDispatchReceiver();
        var extension = resolved.getExtensionReceiver();
        if (receiver == null) {
            if (dispatch != null || extension != null || declaration.getParent() != target
                    || !referenceImportMatches(file, requestedName, id.asSingleFqName(), canonical)) return "";
        } else if (symbol.getReceiverParameter() != null) {
            if (dispatch != null || id.getClassId() != null || declaration.getParent() != target
                    || !referenceImportMatches(file, requestedName, id.asSingleFqName(), canonical)) return "";
            KaType receiverType;
            if (extension instanceof KaExplicitReceiverValue explicit
                    && sameGroupedReceiver(explicit.getExpression(), receiver) && !explicit.isSafeNavigation()
                    && exactReceiverPath(session, receiver)) {
                receiverType = explicit.getType();
            } else if (extension == null && actualType instanceof KaFunctionType functionType
                    && functionType.getReceiverType() instanceof KaClassType unbound
                    // K2 models Type::extension with no applied receiver. Its
                    // resulting reflection type exposes the compiler's receiver.
                    && matchesUnboundClassifier(session, receiver, unbound)) {
                receiverType = unbound;
            } else {
                return "";
            }
            var required = resolved.getSignature().getReceiverType();
            if (!concreteType(receiverType) || !concreteType(required)
                    || !session.isSubtypeOf(receiverType, required, KaSubtypingErrorTypePolicy.STRICT)) return "";
        } else {
            var owner = memberDeclarationOwner(declaration);
            if (extension != null || id.getClassId() == null || owner == null
                    || !id.getClassId().asSingleFqName().equals(owner.getFqName())
                    || !requestedName.equals(canonical)) return "";
            if (dispatch instanceof KaExplicitReceiverValue explicit) {
                if (!sameGroupedReceiver(explicit.getExpression(), receiver) || explicit.isSafeNavigation()
                        || !concreteType(explicit.getType()) || !exactReceiverPath(session, receiver)
                        || !session.isSubtypeOf(explicit.getType(), id.getClassId(), KaSubtypingErrorTypePolicy.STRICT)) return "";
            } else if (dispatch != null || !matchesUnboundMemberReference(session, receiver, actualType, expected, symbol, id.getClassId())) {
                return "";
            }
        }
        return sourceLookupRow(file, target, name, requestedName, kind);
    }

    private static int receiverInclusiveArity(KaFunctionType type) {
        return type.getArity() + (type.getHasReceiver() ? 1 : 0);
    }

    private static boolean matchesUnboundMemberReference(KaSession session, KtExpression qualifier,
                                                          KaType actualType, KaFunctionType expected,
                                                          KaCallableSymbol symbol, ClassId owner) {
        if (!(actualType instanceof KaClassType reflected) || receiverInclusiveArity(expected) == 0) return false;
        var firstInput = expected.getHasReceiver() ? expected.getReceiverType() : expected.getParameterTypes().get(0);
        var reflectiveName = reflected.getClassId().asSingleFqName().asString();
        int arity;
        if (symbol instanceof KaNamedFunctionSymbol function) {
            arity = function.getValueParameters().size() + 1;
            var reflectionFamily = function.isSuspend() ? "kotlin.reflect.KSuspendFunction" : "kotlin.reflect.KFunction";
            if (!reflectiveName.equals(reflectionFamily + arity)) return false;
        } else {
            arity = 1;
            if (!reflectiveName.equals("kotlin.reflect.KProperty1")
                    && !reflectiveName.equals("kotlin.reflect.KMutableProperty1")) return false;
        }
        // For ordinary unbound members Kotlin encodes the class as the first reflection argument,
        // not as an extension receiver. The typed use can expose that input as a receiver
        // or as its first value parameter.
        return reflected.getTypeArguments().size() == arity + 1 && receiverInclusiveArity(expected) == arity
                && reflected.getTypeArguments().get(0) instanceof KaTypeArgumentWithVariance first
                && session.getFullyExpandedType(first.getType()) instanceof KaClassType receiver && concreteType(receiver)
                && session.isSubtypeOf(receiver, owner, KaSubtypingErrorTypePolicy.STRICT)
                && matchesUnboundClassifier(session, qualifier, receiver)
                && session.semanticallyEquals(receiver, firstInput, KaSubtypingErrorTypePolicy.STRICT);
    }

    private static boolean matchesUnboundClassifier(KaSession session, KtExpression qualifier, KaClassType receiver) {
        if (qualifier.getTextLength() > 256) return false;
        KtExpression terminal = qualifier instanceof KtDotQualifiedExpression qualified
                ? qualified.getSelectorExpression() : qualifier;
        if (!(terminal instanceof KtNameReferenceExpression reference)) return false;
        // Accept classifier paths only. A computed, property or safe-navigation qualifier
        // must follow the separately proved bound-value path, even if the final name matches.
        var path = qualifier;
        int segments = 0;
        while (path instanceof KtDotQualifiedExpression qualified) {
            if (++segments > 8 || !(qualified.getSelectorExpression() instanceof KtNameReferenceExpression)) return false;
            path = qualified.getReceiverExpression();
        }
        if (!(path instanceof KtNameReferenceExpression)) return false;
        var classifier = session.resolveSymbol(reference);
        if (classifier instanceof KaNamedClassSymbol declared) return receiver.getClassId().equals(declared.getClassId());
        if (!(classifier instanceof KaTypeAliasSymbol alias) || !alias.getTypeParameters().isEmpty()) return false;
        var expanded = session.getFullyExpandedType(alias.getExpandedType());
        return concreteType(expanded) && session.semanticallyEquals(receiver, expanded, KaSubtypingErrorTypePolicy.STRICT);
    }

    private static boolean referenceImportMatches(KtFile file, String visibleName,
                                                   FqName target, String canonical) {
        var imports = file.getImportDirectives().stream()
                .filter(directive -> visibleName.equals(visibleImportName(directive))).toList();
        return imports.isEmpty() ? visibleName.equals(canonical) && target.parent().equals(file.getPackageFqName())
                : imports.size() == 1 && target.equals(imports.get(0).getImportedFqName());
    }

    private static String propertyLocation(KtFile file, List<KtFile> files, KtExpression property, String requestedName) {
        var operation = propertyMutation(property);
        if (operation != null) {
            return AnalyzeKt.analyze(file, session -> propertyWriteLocation(session, file, files, property, operation, requestedName));
        }
        return AnalyzeKt.analyze(file, session -> property instanceof KtQualifiedExpression qualified
                ? qualifiedPropertyLocation(session, file, files, qualified, requestedName)
                : barePropertyLocation(session, file, files, property, requestedName));
    }

    private static KtExpression propertyMutation(KtExpression expression) {
        while (expression.getParent() instanceof KtParenthesizedExpression parent
                && parent.getExpression() == expression) {
            expression = parent;
        }
        if (expression.getParent() instanceof KtBinaryExpression binary && binary.getLeft() == expression
                && KtTokens.ALL_ASSIGNMENTS.contains(binary.getOperationToken())) return binary;
        if (expression.getParent() instanceof KtUnaryExpression unary && unary.getBaseExpression() == expression
                && (unary.getOperationToken() == KtTokens.PLUSPLUS || unary.getOperationToken() == KtTokens.MINUSMINUS)) return unary;
        return null;
    }

    private static String propertyWriteLocation(KaSession session, KtFile file, List<KtFile> files,
                                                 KtExpression target, KtExpression operation, String requestedName) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                || !(session.resolveToCall(operation) instanceof KaSuccessCallInfo success)
                || hasExpressionErrors(session, file, operation)) return "";
        // Resolve the whole write. Resolving only the target can silently return the read half
        // of a compound operation, or miss the assignment's inaccessible setter or type error.
        KaPartiallyAppliedSymbol<?, ?> applied;
        if (operation instanceof KtBinaryExpression assignment && assignment.getOperationToken() == KtTokens.EQ
                && assignment.getRight() != null
                && success.getCall() instanceof KaSimpleVariableAccessCall access
                && access.getSimpleAccess() instanceof KaSimpleVariableAccess.Write write
                && write.getValue() == assignment.getRight()) {
            applied = access.getPartiallyAppliedSymbol();
        } else if (success.getCall() instanceof KaCompoundVariableAccessCall compound
                && builtinPropertyWriteback(operation, compound)) {
            applied = compound.getVariablePartiallyAppliedSymbol();
        } else {
            return "";
        }
        if (!(applied.getSignature().getSymbol() instanceof KaKotlinPropertySymbol symbol)
                || symbol.getSetter() == null || symbol.isDelegatedProperty()) return "";
        if (applied.getExtensionReceiver() != null) {
            return authoredExtensionPropertyLocation(session, file, files, target, applied, symbol, requestedName, true);
        }
        if (target instanceof KtQualifiedExpression) {
            return memberPropertyLocation(session, file, files, target, applied, symbol, requestedName);
        }
        return unqualifiedPropertyLocation(session, file, files, target, applied, symbol, requestedName);
    }

    private static boolean builtinPropertyWriteback(KtExpression expression, KaCompoundVariableAccessCall compound) {
        var operation = compound.getCompoundOperation();
        var operator = operation.getOperationCall().getSignature().getSymbol().getCallableId();
        if (operator == null || operator.getClassId() == null || !operator.getPackageName().asString().equals("kotlin")
                || !NUMERIC_WRITEBACK_OWNERS.contains(operator.getClassId().getRelativeClassName().asString())) return false;
        if (expression instanceof KtBinaryExpression binary && operation instanceof KaCompoundAssignOperation assign) {
            return binary.getOperationToken() != KtTokens.EQ && binary.getRight() != null && assign.getOperand() == binary.getRight();
        }
        if (!(expression instanceof KtUnaryExpression unary) || !(operation instanceof KaCompoundUnaryOperation update)) return false;
        var kind = unary.getOperationToken() == KtTokens.PLUSPLUS
                ? KaCompoundUnaryOperation.Kind.INC : KaCompoundUnaryOperation.Kind.DEC;
        var order = unary instanceof KtPrefixExpression
                ? KaCompoundUnaryOperation.Precedence.PREFIX : KaCompoundUnaryOperation.Precedence.POSTFIX;
        return update.getKind() == kind && update.getPrecedence() == order;
    }

    private static String barePropertyLocation(KaSession session, KtFile file, List<KtFile> files,
                                                KtExpression reference, String requestedName) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || !(session.resolveToCall(reference) instanceof KaSuccessCallInfo success)
                || !(success.getCall() instanceof KaSimpleVariableAccessCall access)
                || !(access.getSimpleAccess() instanceof KaSimpleVariableAccess.Read)) return "";
        var applied = access.getPartiallyAppliedSymbol();
        if (!(applied.getSignature().getSymbol() instanceof KaKotlinPropertySymbol symbol)) return "";
        return applied.getExtensionReceiver() == null
                ? unqualifiedPropertyLocation(session, file, files, reference, applied, symbol, requestedName)
                : authoredExtensionPropertyLocation(session, file, files, reference, applied, symbol, requestedName, false);
    }

    private static String unqualifiedPropertyLocation(KaSession session, KtFile file, List<KtFile> files,
                                                      KtExpression reference, KaPartiallyAppliedSymbol<?, ?> applied,
                                                      KaKotlinPropertySymbol symbol, String requestedName) {
        if (applied.getDispatchReceiver() != null) {
            return memberPropertyLocation(session, file, files, reference, applied, symbol, requestedName);
        }
        if (!symbol.getContextParameters().isEmpty()
                || !(symbol.getPsi() instanceof KtProperty declaration)
                || !(declaration.getParent() instanceof KtFile target)
                || !files.contains(target) || target.getVirtualFile() == null
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                || declaration.getNameIdentifier() == null
                || hasExpressionErrors(session, file, reference)) return "";
        var id = symbol.getCallableId();
        if (id == null || id.getClassId() != null) return "";
        var name = declaration.getNameIdentifier();
        var canonical = id.getCallableName().asString();
        if (!canonical.equals(name.getText())
                || !referenceImportMatches(file, requestedName, id.asSingleFqName(), canonical)) return "";
        return sourceLookupRow(file, target, name, requestedName, 4);
    }

    private static String qualifiedPropertyLocation(KaSession session, KtFile file, List<KtFile> files,
                                                    KtQualifiedExpression qualified, String requestedName) {
        if (!(session.resolveToCall(qualified) instanceof KaSuccessCallInfo success)
                || !(success.getCall() instanceof KaSimpleVariableAccessCall access)
                || !(access.getSimpleAccess() instanceof KaSimpleVariableAccess.Read)) return "";
        var applied = access.getPartiallyAppliedSymbol();
        if (!(applied.getSignature().getSymbol() instanceof KaKotlinPropertySymbol symbol)) return "";
        if (symbol.getReceiverParameter() == null) {
            return memberPropertyLocation(session, file, files, (KtExpression) qualified, applied, symbol, requestedName);
        }
        return authoredExtensionPropertyLocation(session, file, files, (KtExpression) qualified, applied, symbol, requestedName, false);
    }

    private static String authoredExtensionPropertyLocation(KaSession session, KtFile file, List<KtFile> files,
                                                            KtExpression use, KaPartiallyAppliedSymbol<?, ?> applied,
                                                            KaKotlinPropertySymbol symbol, String requestedName, boolean write) {
        if (!(symbol.getPsi() instanceof KtProperty declaration)
                || !(declaration.getContainingFile() instanceof KtFile target)
                || declaration.getNameIdentifier() == null || declaration.getGetter() == null
                || symbol.getGetter() == null || symbol.getGetter().getPsi() != declaration.getGetter()) return "";
        if (write && (declaration.getSetter() == null || symbol.getSetter() == null
                || symbol.getSetter().getPsi() != declaration.getSetter())) return "";
        var qualified = use instanceof KtQualifiedExpression receiver ? receiver : null;
        return extensionLocation(session, file, files, use, qualified, applied, symbol, declaration,
                declaration.isLocal(), target, requestedName, 4);
    }

    private static String memberPropertyLocation(KaSession session, KtFile file, List<KtFile> files,
                                                 KtExpression expression, KaPartiallyAppliedSymbol<?, ?> applied,
                                                 KaKotlinPropertySymbol symbol, String requestedName) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || applied.getExtensionReceiver() != null || !symbol.getContextParameters().isEmpty()
                || !matchesMemberReceiver(session, file, files, expression, applied)
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                || hasExpressionErrors(session, file, expression)) return "";

        // The member K2 sees through an inherited receiver may be a fake
        // override. Follow it only to an authored declaration with a unique owner.
        if (session.getIntersectionOverriddenSymbols(symbol).size() > 1
                || !(session.getFakeOverrideOriginal(symbol) instanceof KaKotlinPropertySymbol original)
                || !(original.getPsi() instanceof KtNamedDeclaration declaration)
                || !(declaration.getContainingFile() instanceof KtFile target)
                || !files.contains(target) || target.getVirtualFile() == null) return "";
        var id = original.getCallableId();
        var name = declaration.getNameIdentifier();
        if (id == null || id.getClassId() == null || name == null
                || !requestedName.equals(id.getCallableName().asString())
                || !requestedName.equals(name.getText())) return "";

        var owner = memberDeclarationOwner(declaration);
        return owner != null && id.getClassId().asSingleFqName().equals(owner.getFqName())
                ? sourceLookupRow(file, target, name, requestedName, 4) : "";
    }

    private static KtClassOrObject memberDeclarationOwner(KtNamedDeclaration declaration) {
        if (declaration.getParent() instanceof KtClassBody body
                && body.getParent() instanceof KtClassOrObject owner) return owner;
        if (declaration instanceof KtParameter parameter && parameter.hasValOrVar()
                && parameter.getOwnerFunction() instanceof KtPrimaryConstructor constructor) {
            return constructor.getContainingClassOrObject();
        }
        return null;
    }

    private static boolean matchesMemberReceiver(KaSession session, KtFile file, List<KtFile> files,
                                                         KtExpression expression, KaPartiallyAppliedSymbol<?, ?> applied) {
        var dispatch = applied.getDispatchReceiver();
        if (dispatch == null) return false;
        var dispatchType = dispatch.getType();
        if (expression instanceof KtQualifiedExpression qualified) {
            var receiver = qualified.getReceiverExpression();
            var original = dispatch instanceof KaSmartCastedReceiverValue smart ? smart.getOriginal() : dispatch;
            if (!(original instanceof KaExplicitReceiverValue explicit) || explicit.getExpression() != receiver
                    || explicit.isSafeNavigation() != (qualified instanceof KtSafeQualifiedExpression)) return false;
            if (dispatch != original) {
                var cast = session.getSmartCastInfo(receiver);
                var strict = KaSubtypingErrorTypePolicy.STRICT;
                if (cast == null || !cast.isStable()
                        || !session.semanticallyEquals(cast.getOriginalType(), explicit.getType(), strict)
                        || !session.semanticallyEquals(cast.getSmartCastType(), dispatchType, strict)) return false;
            }
            if (dispatchType instanceof KaClassType type) {
                if (!concreteType(type)) return false;
                if (receiver instanceof KtSuperExpression base) {
                    return !explicit.isSafeNavigation() && matchesSuperReceiver(session, base, type);
                }
                return exactReceiverPath(session, receiver) || !explicit.isSafeNavigation()
                        && exactQualifiedSingleton(session, files, receiver, type);
            }
            return exactReceiverPath(session, receiver)
                    && matchesBoundDispatch(session, dispatchType, explicit, dispatch != original, applied);
        }
        if (!(dispatchType instanceof KaClassType type) || !concreteType(type)) return false;
        // A bare member must have an authored lexical receiver. An arbitrary DSL receiver
        // cannot prove the enclosing declaration that supplied it.
        if (exactLexicalExtensionReceiver(session, file, expression, dispatch)) return true;
        return dispatch instanceof KaImplicitReceiverValue implicit
                && implicit.getSymbol() instanceof KaNamedClassSymbol lexical
                && type.getClassId().equals(lexical.getClassId())
                && lexical.getPsi() instanceof KtClassOrObject owner && owner.getContainingFile() == file
                && PsiTreeUtil.isAncestor(owner, expression, true);
    }

    private static boolean matchesBoundDispatch(KaSession session, KaType type, KaExplicitReceiverValue dispatch,
                                                boolean stableSmartCast, KaPartiallyAppliedSymbol<?, ?> applied) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))) return false;
        var actual = session.getExpressionType(dispatch.getExpression());
        if (actual == null) return false;

        var strict = KaSubtypingErrorTypePolicy.STRICT;
        var bareType = type instanceof KaDefinitelyNotNullType nonnull ? nonnull.getOriginal() : type;
        if (!stableSmartCast && !session.semanticallyEquals(actual, type, strict)
                && (!dispatch.isSafeNavigation() || !session.semanticallyEquals(actual, bareType, strict))) return false;
        List<KaType> bounds;
        if (bareType instanceof KaTypeParameterType parameter) {
            bounds = parameter.getSymbol().getUpperBounds();
        } else if (bareType instanceof KaIntersectionType intersection) {
            bounds = intersection.getConjuncts();
        } else {
            return false;
        }
        var callable = applied.getSignature().getSymbol().getCallableId();
        if (callable == null || callable.getClassId() == null || bounds.isEmpty() || bounds.size() > 4
                || bounds.stream().anyMatch(bound -> !concreteType(bound))) return false;
        var owner = callable.getClassId();
        // Inherited members may be declared above the immediate bound.
        int inspected = 0;
        for (var bound : bounds) {
            if (((KaClassType) bound).getClassId().equals(owner)) return true;
            var supertypes = session.getAllSupertypes(bound).iterator();
            while (supertypes.hasNext() && inspected++ < 64) {
                if (supertypes.next() instanceof KaClassType parent && parent.getClassId().equals(owner)) return true;
            }
        }
        return false;
    }

    private static boolean exactQualifiedSingleton(KaSession session, List<KtFile> files,
                                                   KtExpression receiver, KaClassType dispatch) {
        if (!(receiver instanceof KtDotQualifiedExpression qualified)
                || !(qualified.getSelectorExpression() instanceof KtNameReferenceExpression reference)
                || !(session.resolveSymbol(reference) instanceof KaNamedClassSymbol singleton)
                || !dispatch.getClassId().equals(singleton.getClassId())
                || !(singleton.getPsi() instanceof KtObjectDeclaration declaration)
                || !(declaration.getContainingFile() instanceof KtFile target) || !files.contains(target)
                || !(session.getExpressionType(receiver) instanceof KaClassType receiverType)
                || !concreteType(receiverType) || !dispatch.getClassId().equals(receiverType.getClassId())) return false;

        // Only name qualifiers, never another call, safecall or property chain masquerading as a scope.
        KtExpression path = receiver;
        int selectors = 0;
        while (path instanceof KtDotQualifiedExpression part) {
            if (++selectors > 8 || !(part.getSelectorExpression() instanceof KtNameReferenceExpression)) return false;
            path = part.getReceiverExpression();
        }
        return path instanceof KtNameReferenceExpression;
    }

    private static boolean matchesSuperReceiver(KaSession session, KtSuperExpression receiver, KaClassType dispatch) {
        if (receiver.getTargetLabel() != null) return false;
        var qualifier = receiver.getSuperTypeQualifier();
        return qualifier == null || session.getType(qualifier) instanceof KaClassType named
                && concreteType(named) && named.getClassId().equals(dispatch.getClassId());
    }

    private static KtExpression groupedReceiver(KtExpression receiver) {
        // Parentheses preserve the receiver's value and resolution. Do not treat
        // casts, operators or arbitrary blocks as transparent wrappers.
        for (int depth = 0; receiver instanceof KtParenthesizedExpression group; depth++) {
            if (depth == MEMBER_RECEIVER_HOPS) return null;
            receiver = group.getExpression();
        }
        return receiver;
    }

    private static boolean sameGroupedReceiver(KtExpression actual, KtExpression authored) {
        var inner = groupedReceiver(authored);
        return inner != null && groupedReceiver(actual) == inner;
    }

    private static boolean exactReceiverPath(KaSession session, KtExpression receiver) {
        for (int hops = 0; ; hops++) {
            receiver = groupedReceiver(receiver);
            if (receiver == null) return false;
            if (!(receiver instanceof KtQualifiedExpression qualified)
                    || !(qualified.getSelectorExpression() instanceof KtNameReferenceExpression)) break;
            if (hops == MEMBER_RECEIVER_HOPS
                    || !(session.resolveToCall(receiver) instanceof KaSuccessCallInfo success)
                    || !(success.getCall() instanceof KaSimpleVariableAccessCall access)
                    || !(access.getSimpleAccess() instanceof KaSimpleVariableAccess.Read)) return false;
            var applied = access.getPartiallyAppliedSymbol();
            if (!(applied.getSignature().getSymbol() instanceof KaKotlinPropertySymbol property)
                    || !property.getContextParameters().isEmpty() || applied.getExtensionReceiver() != null
                    || !(applied.getDispatchReceiver() instanceof KaExplicitReceiverValue explicit)
                    || !sameGroupedReceiver(explicit.getExpression(), qualified.getReceiverExpression())
                    || explicit.isSafeNavigation() != (qualified instanceof KtSafeQualifiedExpression)
                    || !(explicit.getType() instanceof KaClassType type) || !concreteType(type)) return false;
            receiver = qualified.getReceiverExpression();
        }
        return receiver instanceof KtNameReferenceExpression || receiver instanceof KtThisExpression
                || exactCallReceiver(session, receiver);
    }

    private static boolean exactCallReceiver(KaSession session, KtExpression receiver) {
        var call = nestedArgumentCall(receiver);
        if (call == null || !"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || hasExpressionErrors(session, receiver.getContainingKtFile(), receiver)) return false;
        var resolved = session.resolveCall(call);
        if (resolved == null || !matchesExplicitTypeArguments(session, call, resolved)
                || !matchesArguments(session, resolved, call.getValueArguments())) return false;
        var symbol = resolved.getSignature().getSymbol();
        if (!(symbol instanceof KaConstructorSymbol || symbol instanceof KaNamedFunctionSymbol function && !function.isSuspend())
                || !(symbol instanceof KaTypeParameterOwnerSymbol generic)
                || !withinSignature(symbol) || !concreteTypeArguments(resolved, generic.getTypeParameters())
                || !symbol.getContextParameters().isEmpty()) return false;

        var applied = resolved.getPartiallyAppliedSymbol();
        var binding = applied.getExtensionReceiver() != null ? applied.getExtensionReceiver() : applied.getDispatchReceiver();
        var result = resolved.getSignature().getReturnType();
        if (!concreteType(result)) return false;
        if (receiver instanceof KtQualifiedExpression qualified) {
            var qualifier = qualified.getReceiverExpression();
            var safe = qualified instanceof KtSafeQualifiedExpression;
            if (binding instanceof KaExplicitReceiverValue explicit) {
                if (explicit.getExpression() != qualifier || explicit.isSafeNavigation() != safe
                        || !concreteType(explicit.getType())) return false;
            } else {
                if (binding != null || safe) return false;
                if (symbol instanceof KaConstructorSymbol constructor) {
                    var owner = constructor.getContainingClassId();
                    if (owner == null || owner.isLocal()) return false;
                    var enclosing = owner.getOuterClassId();
                    if (!(qualifier instanceof KtNameReferenceExpression name
                            && session.resolveSymbol(name) instanceof KaNamedClassSymbol klass
                            && klass.getClassId().equals(enclosing))
                            && !owner.asSingleFqName().parent().asString().equals(qualifier.getText())) return false;
                } else if (symbol.getCallableId() == null
                        || !symbol.getCallableId().getPackageName().asString().equals(qualifier.getText())) return false;
            }
            if (safe) result = session.withNullability(result, true);
        } else if (binding != null) {
            return false;
        }
        var actual = session.getExpressionType(receiver);
        return concreteType(actual) && session.semanticallyEquals(actual, result, KaSubtypingErrorTypePolicy.STRICT);
    }

    private static boolean exactLexicalExtensionReceiver(KaSession session, KtFile file, KtExpression use,
                                                         KaReceiverValue receiver) {
        if (!(receiver instanceof KaImplicitReceiverValue implicit)
                || !(implicit.getSymbol() instanceof KaReceiverParameterSymbol parameter)
                || !(parameter.getOwningCallableSymbol().getPsi() instanceof KtNamedFunction owner)
                || owner.getContainingKtFile() != file || owner.getReceiverTypeReference() == null
                || owner.getBodyExpression() == null || !PsiTreeUtil.isAncestor(owner.getBodyExpression(), use, false)) return false;
        var declared = session.getType(owner.getReceiverTypeReference());
        return concreteType(declared) && concreteType(implicit.getType())
                && session.semanticallyEquals(implicit.getType(), declared, KaSubtypingErrorTypePolicy.STRICT);
    }

    private static String extensionLocation(KaSession session, KtFile file, List<KtFile> files, KtExpression use,
                                            KtQualifiedExpression qualified, KaPartiallyAppliedSymbol<?, ?> applied,
                                            KaCallableSymbol symbol, KtNamedDeclaration declaration, boolean local,
                                            KtFile target, String requestedName, int kind) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || !files.contains(target) || target.getVirtualFile() == null
                || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)
                || !matchesContextArguments(session, file, applied)
                || hasExpressionErrors(session, file, use)) return "";
        var binding = applied.getExtensionReceiver();
        KaType receiver;
        if (qualified == null) {
            if (!exactLexicalExtensionReceiver(session, file, use, binding)) return "";
            receiver = binding.getType();
        } else {
            if (!exactReceiverPath(session, qualified.getReceiverExpression())
                    || !(binding instanceof KaExplicitReceiverValue explicit)
                    || explicit.getExpression() != qualified.getReceiverExpression()
                    || explicit.isSafeNavigation() != (qualified instanceof KtSafeQualifiedExpression)) return "";
            receiver = explicit.isSafeNavigation() ? session.withNullability(explicit.getType(), false) : explicit.getType();
        }
        var required = applied.getSignature().getReceiverType();
        if (!concreteType(receiver) || !concreteType(required)
                || !session.isSubtypeOf(receiver, required, KaSubtypingErrorTypePolicy.STRICT)) return "";

        var name = declaration.getNameIdentifier();
        var id = symbol.getCallableId();
        var dispatch = applied.getDispatchReceiver();
        if (dispatch != null) {
            if (!(dispatch instanceof KaImplicitReceiverValue implicit)
                    || !(implicit.getSymbol() instanceof KaNamedClassSymbol owner)
                    || id == null || id.getClassId() == null || !id.getClassId().equals(owner.getClassId())
                    || !(declaration.getParent() instanceof KtClassBody body)) return "";
            if (!requestedName.equals(name.getText())) {
                // Imported object extensions retain the singleton as their implicit dispatch receiver.
                // A different spelling must be the unique explicit import of that exact authored member.
                var canonical = id.getCallableName().asString();
                if (!(body.getParent() instanceof KtObjectDeclaration singleton) || owner.getPsi() != singleton
                        || !id.getClassId().asSingleFqName().equals(singleton.getFqName())
                        || !canonical.equals(name.getText())
                        || !referenceImportMatches(file, requestedName, id.asSingleFqName(), canonical)) return "";
            }
        } else if (local) {
            if (target != file || !requestedName.equals(name.getText())) return "";
        } else {
            if (declaration.getParent() != target || id == null || id.getClassId() != null) return "";
            var canonical = id.getCallableName().asString();
            if (!name.getText().equals(canonical) && !name.getText().equals("`" + canonical + "`")) return "";
            var imports = file.getImportDirectives().stream()
                    .filter(directive -> requestedName.equals(visibleImportName(directive))).toList();
            if (imports.isEmpty()) {
                if (!requestedName.equals(canonical) || !id.getPackageName().equals(file.getPackageFqName())) return "";
            } else if (imports.size() != 1 || !id.asSingleFqName().equals(imports.get(0).getImportedFqName())) {
                return "";
            }
        }
        var fileName = target == file ? "buffer.kt" : Path.of(target.getVirtualFile().getPath()).getFileName().toString();
        long line = 1 + target.getText().substring(0, name.getTextOffset()).chars().filter(c -> c == '\n').count();
        return "LOOKUP false false\n" + kind + " " + requestedName + " " + fileName + " " + line;
    }

    private static boolean matchesContextArguments(KaSession session, KtFile file, KaPartiallyAppliedSymbol<?, ?> applied) {
        // The resolved signature substitutes inferred type arguments. Match its
        // ordered slots to the exact values supplied by K2, with source identity.
        var signature = applied.getSignature();
        var parameters = signature.getContextParameters();
        var supplied = applied.getContextArguments();
        if (parameters.size() > 8 || parameters.size() != signature.getSymbol().getContextParameters().size()
                || supplied.size() != parameters.size()) return false;
        for (int index = 0; index < parameters.size(); index++) {
            if (!(supplied.get(index) instanceof KaImplicitReceiverValue receiver)
                    || !(receiver.getSymbol() instanceof KaContextParameterSymbol parameter)
                    || !(parameter.getPsi() instanceof KtParameter source) || source.getContainingFile() != file) return false;
            var actual = receiver.getType();
            var required = parameters.get(index).getReturnType();
            if (!concreteType(actual) || !concreteType(required)
                    || !session.isSubtypeOf(actual, required, KaSubtypingErrorTypePolicy.STRICT)) return false;
        }
        return true;
    }

    private static String constructorLocation(KaSession session, KtFile file, List<KtFile> files,
                                              KtCallExpression call, KtQualifiedExpression qualified, KaFunctionCall<?> resolved,
                                              KaConstructorSymbol constructor, String requestedName) {
        // The host may use a buffer-only module for local functions. A class
        // constructor requires the entire authorized source slice.
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || !withinSignature(constructor) || !concreteTypeArguments(resolved, constructor.getTypeParameters())
                || !matchesArguments(session, resolved, call.getValueArguments())) return "";
        var inspected = qualified == null ? call : (KtExpression) qualified;
        if (hasExpressionErrors(session, file, inspected)) return "";
        var applied = resolved.getPartiallyAppliedSymbol();
        if (applied.getExtensionReceiver() != null) return "";
        boolean inner = applied.getDispatchReceiver() != null;
        if (inner && !matchesInnerConstructorReceiver(session, file, files, inspected, applied, constructor, requestedName)) return "";
        return constructorSourceLocation(file, files, qualified, constructor, requestedName, inner);
    }

    private static boolean matchesInnerConstructorReceiver(KaSession session, KtFile file, List<KtFile> files,
                                                           KtExpression use, KaPartiallyAppliedSymbol<?, ?> applied,
                                                           KaConstructorSymbol constructor, String requestedName) {
        var id = constructor.getContainingClassId();
        var dispatch = applied.getDispatchReceiver();
        var declaration = constructor.getPsi();
        var innerClass = declaration instanceof KtConstructor<?> syntax ? syntax.getContainingClassOrObject() : declaration;
        if (id == null || id.isLocal() || id.getOuterClassId() == null || applied.getExtensionReceiver() != null
                || dispatch == null || !(dispatch.getType() instanceof KaClassType type) || !concreteType(type)
                || !(innerClass instanceof KtClass inner) || !inner.isInner()
                || !id.asSingleFqName().equals(inner.getFqName()) || !requestedName.equals(id.getShortClassName().asString())
                || !(inner.getParent() instanceof KtClassBody body)
                || !(body.getParent() instanceof KtClassOrObject outer)
                || !id.getOuterClassId().asSingleFqName().equals(outer.getFqName())) return false;

        // An inner constructor requires an actual enclosing object, which may have a derived type.
        // The syntax and receiver still have to agree on safe navigation and lexical ownership.
        var required = use instanceof KtSafeQualifiedExpression ? session.withNullability(type, false) : type;
        return session.isSubtypeOf(required, id.getOuterClassId(), KaSubtypingErrorTypePolicy.STRICT)
                && matchesMemberReceiver(session, file, files, use, applied);
    }

    private static String constructorSourceLocation(KtFile file, List<KtFile> files, KtQualifiedExpression qualified,
                                                    KaConstructorSymbol constructor, String requestedName, boolean inner) {
        var id = constructor.getContainingClassId();
        if (id == null || id.isLocal()) return "";

        var declaration = constructor.getPsi();
        KtClass owner;
        PsiElement anchor;
        if (declaration instanceof KtConstructor<?> syntax
                && syntax.getContainingClassOrObject() instanceof KtClass klass) {
            owner = klass;
            anchor = syntax.getConstructorKeyword();
            if (constructor.isPrimary() && anchor == null) anchor = owner.getNameIdentifier();
        } else if (constructor.isPrimary() && declaration instanceof KtClass klass
                && klass.getPrimaryConstructor() == null) {
            owner = klass;
            anchor = owner.getNameIdentifier();
        } else {
            return "";
        }
        if (anchor == null || owner.isInner() != inner || !id.asSingleFqName().equals(owner.getFqName())
                || !(owner.getContainingFile() instanceof KtFile target) || !files.contains(target)
                || target.getVirtualFile() == null || files.stream().anyMatch(PsiTreeUtil::hasErrorElements)) return "";

        var canonicalName = id.getShortClassName().asString();
        if (inner) return sourceLookupRow(file, target, anchor, requestedName, 1);
        var explicitImports = file.getImportDirectives().stream()
                .filter(directive -> requestedName.equals(visibleImportName(directive))).toList();
        if (qualified != null) {
            if (!(qualified instanceof KtDotQualifiedExpression) || !requestedName.equals(canonicalName)
                    || !qualified.getReceiverExpression().getText().equals(id.asSingleFqName().parent().asString())) return "";
        } else if (explicitImports.isEmpty()) {
            if (id.isNestedClass() || !id.getPackageFqName().equals(file.getPackageFqName())
                    || !requestedName.equals(canonicalName)) return "";
        } else if (explicitImports.size() != 1 || !id.asSingleFqName().equals(explicitImports.get(0).getImportedFqName())) {
            return "";
        }
        return sourceLookupRow(file, target, anchor, requestedName, 1);
    }

    private static String sourceLookupRow(KtFile file, KtFile target, PsiElement anchor, String requestedName, int kind) {
        var fileName = target == file ? "buffer.kt" : Path.of(target.getVirtualFile().getPath()).getFileName().toString();
        long line = 1 + target.getText().substring(0, anchor.getTextOffset()).chars().filter(c -> c == '\n').count();
        return "LOOKUP false false\n" + kind + " " + requestedName + " " + fileName + " " + line;
    }

    private static boolean hasExpressionErrors(KaSession session, KtFile file, KtExpression expression) {
        return hasExpressionErrors(session, file, expression.getTextRange());
    }

    private static boolean hasExpressionErrors(KaSession session, KtFile file,
                                                TextRange range) {
        return session.collectDiagnostics(file, KaDiagnosticCheckerFilter.ONLY_COMMON_CHECKERS)
                .stream().anyMatch(diagnostic -> diagnostic.getSeverity() == KaSeverity.ERROR
                        && diagnostic.getTextRanges().stream().anyMatch(range::intersects));
    }

    private static boolean matchesExplicitTypeArguments(KaSession session, KtCallExpression syntax, KaFunctionCall<?> call) {
        var arguments = syntax.getTypeArguments();
        if (arguments.isEmpty()) return true;
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || syntax.getValueArgumentList() == null || syntax.getTypeArgumentList().getTextLength() > 256
                || arguments.size() > 4) return false;
        if (!(call.getSignature().getSymbol() instanceof KaTypeParameterOwnerSymbol owner)) return false;
        var parameters = owner.getTypeParameters();
        if (parameters.size() != arguments.size()) return false;
        for (int index = 0; index < arguments.size(); index++) {
            var argument = arguments.get(index);
            var reference = argument.getTypeReference();
            if (argument.getProjectionKind() != KtProjectionKind.NONE || reference == null) return false;
            var element = reference.getTypeElement();
            if (element instanceof KtNullableType nullable) element = nullable.getInnerType();
            if (!(element instanceof KtUserType named)) return false;
            for (var segment = named; segment != null; segment = segment.getQualifier()) {
                if (segment.getReferencedName() == null || segment.getReferencedName().equals("_")
                        || !segment.getTypeArguments().isEmpty()) return false;
            }
            var explicit = session.getType(reference);
            var resolved = call.getTypeArgumentsMapping().get(parameters.get(index));
            if (!concreteType(explicit) || !concreteType(resolved)
                    || !session.semanticallyEquals(explicit, resolved, KaSubtypingErrorTypePolicy.STRICT)) return false;
        }
        return true;
    }

    private static boolean concreteTypeArguments(KaSingleCall<?, ?> call, List<KaTypeParameterSymbol> parameters) {
        var inferred = call.getTypeArgumentsMapping();
        return inferred.size() == parameters.size() && parameters.stream()
                .allMatch(parameter -> concreteType(inferred.get(parameter)));
    }

    private static boolean concreteType(KaType type) {
        return type instanceof KaClassType classType && classType.getTypeArguments().stream().allMatch(argument ->
                argument instanceof KaTypeArgumentWithVariance projection && concreteType(projection.getType()));
    }

    /** Every supplied argument has an exact K2 mapping, including omitted defaults and a single vararg slot. */
    private static boolean withinSignature(KaFunctionSymbol symbol) {
        var parameters = symbol.getValueParameters();
        return parameters.size() <= ARGUMENT_CEILING
                && parameters.stream().filter(KaValueParameterSymbol::isVararg).count() <= 1;
    }

    private static String visibleImportName(KtImportDirective directive) {
        var imported = directive.getImportedFqName();
        if (imported == null || directive.isAllUnder()) return null;
        var alias = directive.getAliasName();
        return alias == null ? imported.shortName().asString() : alias;
    }

    private static boolean isLiteral(KtExpression expression) {
        if (expression instanceof KtPrefixExpression prefix) {
            var operator = prefix.getOperationToken();
            if (operator != KtTokens.PLUS && operator != KtTokens.MINUS
                    || !(prefix.getBaseExpression() instanceof KtConstantExpression constant)) return false;
            var token = constant.getNode().getElementType();
            return token == KtNodeTypes.INTEGER_CONSTANT || token == KtNodeTypes.FLOAT_CONSTANT;
        }
        if (expression instanceof KtConstantExpression constant) {
            var token = constant.getNode().getElementType();
            return token == KtNodeTypes.INTEGER_CONSTANT || token == KtNodeTypes.BOOLEAN_CONSTANT
                    || token == KtNodeTypes.FLOAT_CONSTANT || token == KtNodeTypes.CHARACTER_CONSTANT
                    || token == KtNodeTypes.NULL;
        }
        return expression instanceof KtStringTemplateExpression string && !string.hasInterpolation();
    }

    private static boolean isInterpolatedString(KtExpression expression) {
        return expression instanceof KtStringTemplateExpression template
                && expression.getTextLength() <= 256 && template.hasInterpolation();
    }

    private static boolean isComputedArgument(KtExpression expression) {
        return (expression instanceof KtBinaryExpression || expression instanceof KtParenthesizedExpression
                || expression instanceof KtIfExpression || expression instanceof KtWhenExpression
                || isExplicitReadArgument(expression))
                && expression.getTextLength() <= 256 && isComputedOperand(expression, 8);
    }

    private static boolean isExplicitReadArgument(KtExpression expression) {
        if (expression instanceof KtBinaryExpressionWithTypeRHS cast) {
            var token = cast.getOperationReference().getReferencedNameElementType();
            return cast.getLeft() != null && cast.getRight() != null
                    && (token == KtTokens.AS_KEYWORD || token == KtTokens.AS_SAFE);
        }
        if (expression instanceof KtPostfixExpression assertion) {
            return assertion.getOperationToken() == KtTokens.EXCLEXCL && assertion.getBaseExpression() != null;
        }
        return expression instanceof KtTryExpression attempt && attempt.getCatchClauses().size() <= 4
                && (!attempt.getCatchClauses().isEmpty() || attempt.getFinallyBlock() != null);
    }

    private static boolean isComputedOperand(KtExpression expression, int remaining) {
        if (remaining == 0 || expression == null) return false;
        // The surrounding lookup requires concrete argument types and checks the full expression diagnostics.
        if (isLiteral(expression) || isExplicitReadArgument(expression)) return true;
        if (expression instanceof KtParenthesizedExpression parentheses) {
            return isComputedOperand(parentheses.getExpression(), remaining - 1);
        }
        if (expression instanceof KtIfExpression conditional) {
            return conditional.getCondition() != null && conditional.getThen() != null && conditional.getElse() != null;
        }
        if (expression instanceof KtWhenExpression cases) {
            // Complete-scope K2 analysis proves exhaustiveness and the types of branch results.
            var entries = cases.getEntries();
            return !entries.isEmpty() && entries.size() <= 8 && entries.stream().allMatch(entry ->
                    entry.getExpression() != null && entry.getConditions().length <= 8
                            && (entry.isElse() || entry.getConditions().length > 0));
        }
        if (!(expression instanceof KtBinaryExpression binary)) return false;
        var operator = binary.getOperationToken();
        if (operator == KtTokens.ELVIS) {
            // K2 proves the resulting type, including nullable reads and a Nothing fallback.
            return binary.getLeft() != null && binary.getRight() != null;
        }
        if (operator != KtTokens.PLUS && operator != KtTokens.MINUS && operator != KtTokens.MUL
                && operator != KtTokens.DIV && operator != KtTokens.PERC) return false;
        return isComputedOperand(binary.getLeft(), remaining - 1)
                && isComputedOperand(binary.getRight(), remaining - 1);
    }

    private static boolean matchesArguments(KaSession session, KaFunctionCall<?> call, List<KtValueArgument> arguments) {
        return matchesArguments(session, call, arguments, null);
    }

    private static boolean matchesArguments(KaSession session, KaFunctionCall<?> call,
                                            List<? extends ValueArgument> arguments, KtExpression deferredValue) {
        var mapping = call.getValueArgumentMapping();
        if (mapping.size() != arguments.size()) return false;
        var seen = new HashSet<KaValueParameterSymbol>();
        for (var argument : arguments) {
            var expression = argument.getArgumentExpression();
            var parameter = mapping.get(expression);
            var label = argument.getArgumentName();
            if (parameter == null) return false;
            var symbol = parameter.getSymbol();
            boolean spread = argument.getSpreadElement() != null;
            if (label != null && !label.getAsName().equals(symbol.getName())) return false;
            boolean arrayArgument = symbol.isVararg() && (spread || label != null);
            if (spread && !arrayArgument) return false;
            if (arrayArgument && mapping.values().stream().filter(mapped -> mapped.getSymbol().equals(symbol)).count() != 1) {
                return false;
            }
            if ((!seen.add(symbol) && !symbol.isVararg())
                    || (deferredValue == null || expression != deferredValue)
                        && !matchesArgumentType(session, parameter, expression, arrayArgument)) return false;
        }
        return call.getSignature().getValueParameters().stream().allMatch(parameter ->
                seen.contains(parameter.getSymbol())
                        // K2 fills an omitted vararg with an empty array, so no element mapping is left to prove.
                        || parameter.getSymbol().isVararg()
                        || parameter.getSymbol().getHasDefaultValue());
    }

    private static boolean matchesArgumentType(KaSession session, KaVariableSignature<KaValueParameterSymbol> parameter,
                                               KtExpression expression, boolean arrayArgument) {
        if (expression instanceof KtLambdaExpression) {
            if (arrayArgument || !(parameter.getReturnType() instanceof KaFunctionType expected)
                    || expected.isSuspend() || expected.getHasReceiver() || expected.getHasContextReceivers()) return false;
            return session.getExpressionType(expression) instanceof KaFunctionType actual
                    && session.isSubtypeOf(actual, expected, KaSubtypingErrorTypePolicy.STRICT);
        }
        if (!arrayArgument && isInterpolatedString(expression)) {
            var expected = parameter.getReturnType();
            return concreteType(expected) && session.isStringType(expected) && !session.isNullable(expected)
                    && matchesReadArgumentType(session, parameter, expression, expected);
        }
        if (!arrayArgument && isComputedArgument(expression)) {
            var actual = session.getExpressionType(expression);
            var expected = parameter.getReturnType();
            return "1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                    && concreteType(actual) && concreteType(expected)
                    && session.semanticallyEquals(actual, expected, KaSubtypingErrorTypePolicy.STRICT);
        }
        if (!arrayArgument) {
            var nested = nestedArgumentCall(expression);
            if (nested != null) return matchesNestedCallArgument(session, parameter, expression, nested);
            if (isQualifiedPropertyArgument(expression)) return matchesQualifiedPropertyArgument(session, parameter, expression);
            if (expression instanceof KtArrayAccessExpression indexed) return matchesIndexedReadArgument(session, parameter, indexed);
        }
        var literal = expression;
        if (expression instanceof KtNameReferenceExpression reference) {
            var input = session.resolveSymbol(reference);
            if (!arrayArgument && input instanceof KaValueParameterSymbol caller
                    && caller.getPsi() instanceof KtParameter declaration
                    && declaration.getOwnerFunction() != null && declaration.getContainingKtFile() == reference.getContainingKtFile()) {
                return matchesReadArgumentType(session, parameter, reference, caller.getReturnType());
            }
            if (!(input instanceof KaLocalVariableSymbol variable)
                    || !(variable.getPsi() instanceof KtProperty property) || !property.isLocal() || property.isVar()
                    || property.getContainingFile() != expression.getContainingFile()) return false;
            literal = property.getInitializer();
            if (arrayArgument) {
                var elementType = parameter.getReturnType();
                if (literal == null || session.isNullable(elementType)
                        || arrayFactoryName(session, elementType) == null) return false;
                var expressionType = session.getExpressionType(expression);
                // K2 can retain the declared type when the initializer is invalid.
                var initializerType = session.getExpressionType(literal);
                var arrayType = session.getVarargArrayType(parameter.getSymbol());
                var strict = KaSubtypingErrorTypePolicy.STRICT;
                return initializerType != null && matchesArrayType(session, arrayType, expressionType, elementType)
                        && session.semanticallyEquals(expressionType, variable.getReturnType(), strict)
                        && session.semanticallyEquals(expressionType, initializerType, strict);
            }
            if (literal != null && !isLiteral(literal)) {
                if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                        || literal.getTextLength() > 256
                        || hasExpressionErrors(session, property.getContainingKtFile(), property)) return false;
                var initialized = session.getExpressionType(literal);
                var declared = variable.getReturnType();
                // Resolve both ends of the read. Kotlin may retain the annotation even
                // when the initializer is erroneous or the read needs a smart cast.
                return concreteType(initialized) && concreteType(declared)
                        && session.isSubtypeOf(initialized, declared, KaSubtypingErrorTypePolicy.STRICT)
                        && matchesReadArgumentType(session, parameter, reference, declared);
            }
            if (!isLiteral(literal) || !matchesLiteralType(session, variable.getReturnType(), literal)) return false;
        } else if (arrayArgument) {
            return expression instanceof KtCallExpression factory && matchesArrayFactory(session, parameter, factory);
        }
        var expressionType = session.getExpressionType(expression);
        // A positional vararg signature exposes the element type.
        var parameterType = parameter.getReturnType();
        if (isNullLiteral(literal)) {
            return expressionType != null && matchesLiteralType(session, parameterType, literal)
                    && session.isSubtypeOf(expressionType, parameterType, KaSubtypingErrorTypePolicy.STRICT);
        }
        return matchesLiteralType(session, expressionType, literal)
                && session.semanticallyEquals(expressionType, parameterType, KaSubtypingErrorTypePolicy.STRICT);
    }

    private static boolean matchesIndexedReadArgument(KaSession session,
                                                        KaVariableSignature<KaValueParameterSymbol> parameter,
                                                        KtArrayAccessExpression indexed) {
        var receiver = indexed.getArrayExpression();
        var indices = indexed.getIndexExpressions();
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || indexed.getTextLength() > 256 || receiver == null || indices.isEmpty() || indices.size() > 4
                || !exactReceiverPath(session, receiver)
                || !(session.resolveToCall(indexed) instanceof KaSuccessCallInfo success)
                || !(success.getCall() instanceof KaFunctionCall<?> get)
                || !(get.getSignature().getSymbol() instanceof KaNamedFunctionSymbol operator)
                || !operator.isOperator() || operator.isSuspend() || !operator.getName().asString().equals("get")
                || !operator.getContextParameters().isEmpty() || !withinSignature(operator)
                || !concreteTypeArguments(get, operator.getTypeParameters())) return false;
        var applied = get.getPartiallyAppliedSymbol();
        var binding = applied.getExtensionReceiver() != null ? applied.getExtensionReceiver() : applied.getDispatchReceiver();
        if (!(binding instanceof KaExplicitReceiverValue explicit) || explicit.getExpression() != receiver
                || explicit.isSafeNavigation() || !concreteType(explicit.getType())) return false;

        var mapping = get.getValueArgumentMapping();
        if (mapping.size() != indices.size()) return false;
        for (var index : indices) {
            var mapped = mapping.get(index);
            var actual = session.getExpressionType(index);
            if (mapped == null || mapped.getSymbol().isVararg() || !concreteType(actual)
                    || !concreteType(mapped.getReturnType())
                    || !session.isSubtypeOf(actual, mapped.getReturnType(), KaSubtypingErrorTypePolicy.STRICT)) return false;
        }
        return matchesReadArgumentType(session, parameter, indexed, get.getSignature().getReturnType());
    }

    private static boolean isQualifiedPropertyArgument(KtExpression expression) {
        return expression instanceof KtQualifiedExpression qualified && expression.getTextLength() <= 256
                && qualified.getSelectorExpression() instanceof KtNameReferenceExpression;
    }

    private static boolean matchesQualifiedPropertyArgument(KaSession session,
                                                             KaVariableSignature<KaValueParameterSymbol> parameter,
                                                             KtExpression expression) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE")) || !exactReceiverPath(session, expression)
                || !(session.resolveToCall(expression) instanceof KaSuccessCallInfo success)
                || !(success.getCall() instanceof KaSimpleVariableAccessCall access)) return false;
        var signature = access.getPartiallyAppliedSymbol().getSignature();
        var result = signature.getReturnType();
        if (expression instanceof KtSafeQualifiedExpression) {
            if (!concreteType(result)) return false;
            result = session.withNullability(result, true);
        }
        return matchesReadArgumentType(session, parameter, expression, result);
    }

    private static boolean matchesReadArgumentType(KaSession session, KaVariableSignature<KaValueParameterSymbol> parameter,
                                                   KtExpression expression, KaType declaredType) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))
                || hasExpressionErrors(session, expression.getContainingKtFile(), expression)) return false;
        var actual = session.getExpressionType(expression);
        var expected = parameter.getReturnType();
        var strict = KaSubtypingErrorTypePolicy.STRICT;
        if (!concreteType(actual) || !concreteType(expected) || !concreteType(declaredType)
                || !session.semanticallyEquals(actual, expected, strict)) return false;
        if (session.semanticallyEquals(actual, declaredType, strict)) return true;
        var cast = session.getSmartCastInfo(expression);
        return cast != null && cast.isStable()
                && session.semanticallyEquals(cast.getOriginalType(), declaredType, strict)
                && session.semanticallyEquals(cast.getSmartCastType(), actual, strict)
                && session.isSubtypeOf(actual, declaredType, strict);
    }

    private static KtCallExpression nestedArgumentCall(KtExpression expression) {
        if (expression == null || expression.getTextLength() > 256) return null;
        KtCallExpression call;
        if (expression instanceof KtCallExpression direct) {
            call = direct;
        } else if (expression instanceof KtQualifiedExpression qualified
                && (qualified instanceof KtDotQualifiedExpression || qualified instanceof KtSafeQualifiedExpression)
                && qualified.getReceiverExpression() instanceof KtNameReferenceExpression
                && qualified.getSelectorExpression() instanceof KtCallExpression member) {
            call = member;
        } else {
            return null;
        }
        return call.getCalleeExpression() instanceof KtNameReferenceExpression && call.getValueArgumentList() != null
                && call.getValueArguments().size() <= 8 && call.getLambdaArguments().isEmpty() ? call : null;
    }

    private static boolean matchesNestedCallArgument(KaSession session,
                                                     KaVariableSignature<KaValueParameterSymbol> parameter,
                                                     KtExpression expression, KtCallExpression call) {
        if (!"1".equals(System.getenv("GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE"))) return false;
        var nested = session.resolveCall(call);
        if (nested == null || !matchesExplicitTypeArguments(session, call, nested)
                || hasExpressionErrors(session, expression.getContainingKtFile(), expression)) return false;
        var type = session.getExpressionType(expression);
        var expected = parameter.getReturnType();
        var result = nested.getSignature().getReturnType();
        if (expression instanceof KtSafeQualifiedExpression safe) {
            var applied = nested.getPartiallyAppliedSymbol();
            var receiver = applied.getExtensionReceiver() != null ? applied.getExtensionReceiver() : applied.getDispatchReceiver();
            if (!(receiver instanceof KaExplicitReceiverValue explicit) || !explicit.isSafeNavigation()
                    || explicit.getExpression() != safe.getReceiverExpression() || !concreteType(result)) return false;
            result = session.withNullability(result, true);
        }
        var strict = KaSubtypingErrorTypePolicy.STRICT;
        return concreteType(type) && concreteType(expected)
                && session.semanticallyEquals(type, result, strict)
                && session.semanticallyEquals(type, expected, strict);
    }

    /** Prove direct stdlib factories without allowing arbitrary computed arguments into the standalone resolver. */
    private static boolean matchesArrayFactory(KaSession session, KaVariableSignature<KaValueParameterSymbol> parameter,
                                               KtCallExpression factory) {
        var arguments = factory.getValueArguments();
        if (arguments.size() > ARGUMENT_CEILING || !factory.getLambdaArguments().isEmpty()) return false;

        var elementType = parameter.getReturnType();
        if (session.isNullable(elementType)) return false;
        var expectedName = arrayFactoryName(session, elementType);
        if (expectedName == null || (!factory.getTypeArguments().isEmpty()
                && !(session.isStringType(elementType) && factory.getTypeArguments().size() == 1
                     && arguments.isEmpty()))) return false;
        var call = session.resolveCall(factory);
        if (call == null || !(call.getSignature().getSymbol() instanceof KaNamedFunctionSymbol symbol)
                || symbol.getCallableId() == null || symbol.getPsi() != null) return false;
        var factoryName = symbol.getCallableId().asSingleFqName().asString();
        if (!factoryName.equals(expectedName)
                && !(session.isStringType(elementType) && arguments.isEmpty() && factoryName.equals("kotlin.emptyArray"))) {
            return false;
        }

        var expectedArray = session.getVarargArrayType(parameter.getSymbol());
        var actualArray = session.getExpressionType(factory);
        var strict = KaSubtypingErrorTypePolicy.STRICT;
        if (!matchesArrayType(session, expectedArray, actualArray, elementType)) return false;
        var mapping = call.getValueArgumentMapping();
        if (mapping.size() != arguments.size()) return false;
        for (var argument : arguments) {
            var expression = argument.getArgumentExpression();
            if (argument.getArgumentName() != null || argument.getSpreadElement() != null || !isLiteral(expression)
                    || !mapping.containsKey(expression)) return false;
            var type = session.getExpressionType(expression);
            if (!matchesLiteralType(session, type, expression) || !session.semanticallyEquals(type, elementType, strict)) {
                return false;
            }
        }
        return true;
    }

    private static String arrayFactoryName(KaSession session, KaType type) {
        if (session.isStringType(type)) return "kotlin.arrayOf";
        if (session.isBooleanType(type)) return "kotlin.booleanArrayOf";
        if (session.isCharType(type)) return "kotlin.charArrayOf";
        if (session.isByteType(type)) return "kotlin.byteArrayOf";
        if (session.isShortType(type)) return "kotlin.shortArrayOf";
        if (session.isIntType(type)) return "kotlin.intArrayOf";
        if (session.isLongType(type)) return "kotlin.longArrayOf";
        if (session.isFloatType(type)) return "kotlin.floatArrayOf";
        if (session.isDoubleType(type)) return "kotlin.doubleArrayOf";
        return null;
    }

    /** Array<String> is accepted as a vararg array even when K2 describes the slot as Array<out String>. */
    private static boolean matchesArrayType(KaSession session, KaType expected, KaType actual, KaType element) {
        if (expected == null || actual == null || session.isNullable(expected) || session.isNullable(actual)) {
            return false;
        }
        var strict = KaSubtypingErrorTypePolicy.STRICT;
        if (!session.isStringType(element)) return session.semanticallyEquals(expected, actual, strict);
        if (!(actual instanceof KaClassType array)
                || !array.getClassId().asSingleFqName().asString().equals("kotlin.Array")
                || array.getTypeArguments().size() != 1
                || !(array.getTypeArguments().get(0) instanceof KaTypeArgumentWithVariance argument)
                || argument.getVariance() != Variance.INVARIANT) return false;
        return session.semanticallyEquals(argument.getType(), element, strict)
                && session.isSubtypeOf(actual, expected, strict);
    }

    private static boolean isNullLiteral(KtExpression expression) {
        return expression instanceof KtConstantExpression constant
                && constant.getNode().getElementType() == KtNodeTypes.NULL;
    }

    private static boolean matchesLiteralType(KaSession session, KaType type, KtExpression literal) {
        if (type == null) return false;
        if (isNullLiteral(literal)) {
            return session.isNullable(type) && type instanceof KaClassType cls
                    && NULLABLE_LITERAL_TYPES.contains(cls.getClassId().asSingleFqName().asString());
        }
        if (session.isNullable(type)) return false;
        var base = literal instanceof KtPrefixExpression prefix ? prefix.getBaseExpression() : literal;
        if (base instanceof KtStringTemplateExpression) return session.isStringType(type);
        if (!(base instanceof KtConstantExpression constant)) return false;
        if (constant.getNode().getElementType() == KtNodeTypes.BOOLEAN_CONSTANT) return session.isBooleanType(type);
        if (constant.getNode().getElementType() == KtNodeTypes.CHARACTER_CONSTANT) {
            return session.isCharType(type) && validCharacterLiteral(constant.getText());
        }
        var text = constant.getText();
        if (constant.getNode().getElementType() == KtNodeTypes.FLOAT_CONSTANT) {
            var number = text.replace("_", "");
            boolean single = number.endsWith("f") || number.endsWith("F");
            return single ? session.isFloatType(type) && Float.isFinite(Float.parseFloat(number))
                    : session.isDoubleType(type) && Double.isFinite(Double.parseDouble(number));
        }
        if (text.endsWith("L")) return session.isLongType(type);
        if (session.isIntType(type)) return true;
        if (!session.isLongType(type) && !session.isByteType(type) && !session.isShortType(type)) return false;
        var value = session.evaluate(literal);
        return session.isLongType(type) && value instanceof KaConstantValue.LongValue
                || session.isByteType(type) && value instanceof KaConstantValue.ByteValue
                || session.isShortType(type) && value instanceof KaConstantValue.ShortValue;
    }

    private static boolean validCharacterLiteral(String text) {
        if (text.length() < 3 || text.charAt(0) != '\'' || text.charAt(text.length() - 1) != '\'') return false;
        var body = text.substring(1, text.length() - 1);
        if (body.length() == 1) return "'\\\r\n".indexOf(body.charAt(0)) < 0;
        return body.length() == 2 && body.charAt(0) == '\\' && "tbnr'\"\\$".indexOf(body.charAt(1)) >= 0
                || body.length() == 6 && body.startsWith("\\u") && body.substring(2).matches("[0-9a-fA-F]{4}");
    }
}
