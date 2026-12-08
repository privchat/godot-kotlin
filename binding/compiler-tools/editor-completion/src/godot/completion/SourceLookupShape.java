package godot.completion;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Pattern;

import org.jetbrains.kotlin.cli.FrontendConfigurationKeysKt;
import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles;
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment;
import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.com.intellij.psi.PsiElement;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.com.intellij.psi.tree.IElementType;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.lexer.KtTokens;
import org.jetbrains.kotlin.psi.KtArrayAccessExpression;
import org.jetbrains.kotlin.psi.KtBinaryExpression;
import org.jetbrains.kotlin.psi.KtBinaryExpressionWithTypeRHS;
import org.jetbrains.kotlin.psi.KtBlockExpression;
import org.jetbrains.kotlin.psi.KtBlockStringTemplateEntry;
import org.jetbrains.kotlin.psi.KtBreakExpression;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtCallableReferenceExpression;
import org.jetbrains.kotlin.psi.KtCatchClause;
import org.jetbrains.kotlin.psi.KtClass;
import org.jetbrains.kotlin.psi.KtClassBody;
import org.jetbrains.kotlin.psi.KtClassInitializer;
import org.jetbrains.kotlin.psi.KtConstantExpression;
import org.jetbrains.kotlin.psi.KtConstructor;
import org.jetbrains.kotlin.psi.KtContinueExpression;
import org.jetbrains.kotlin.psi.KtDelegatedSuperTypeEntry;
import org.jetbrains.kotlin.psi.KtDestructuringDeclaration;
import org.jetbrains.kotlin.psi.KtDoWhileExpression;
import org.jetbrains.kotlin.psi.KtDotQualifiedExpression;
import org.jetbrains.kotlin.psi.KtExpression;
import org.jetbrains.kotlin.psi.KtExpressionWithLabel;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtForExpression;
import org.jetbrains.kotlin.psi.KtFunctionType;
import org.jetbrains.kotlin.psi.KtIfExpression;
import org.jetbrains.kotlin.psi.KtIsExpression;
import org.jetbrains.kotlin.psi.KtLambdaExpression;
import org.jetbrains.kotlin.psi.KtLoopExpression;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedDeclaration;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtNullableType;
import org.jetbrains.kotlin.psi.KtParameter;
import org.jetbrains.kotlin.psi.KtParenthesizedExpression;
import org.jetbrains.kotlin.psi.KtPostfixExpression;
import org.jetbrains.kotlin.psi.KtPrefixExpression;
import org.jetbrains.kotlin.psi.KtProjectionKind;
import org.jetbrains.kotlin.psi.KtProperty;
import org.jetbrains.kotlin.psi.KtPropertyAccessor;
import org.jetbrains.kotlin.psi.KtPsiFactory;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;
import org.jetbrains.kotlin.psi.KtReturnExpression;
import org.jetbrains.kotlin.psi.KtSafeQualifiedExpression;
import org.jetbrains.kotlin.psi.KtSecondaryConstructor;
import org.jetbrains.kotlin.psi.KtSimpleNameStringTemplateEntry;
import org.jetbrains.kotlin.psi.KtStringTemplateExpression;
import org.jetbrains.kotlin.psi.KtSuperExpression;
import org.jetbrains.kotlin.psi.KtSuperTypeCallEntry;
import org.jetbrains.kotlin.psi.KtSuperTypeEntry;
import org.jetbrains.kotlin.psi.KtThisExpression;
import org.jetbrains.kotlin.psi.KtThrowExpression;
import org.jetbrains.kotlin.psi.KtTryExpression;
import org.jetbrains.kotlin.psi.KtTypeElement;
import org.jetbrains.kotlin.psi.KtTypeReference;
import org.jetbrains.kotlin.psi.KtUnaryExpression;
import org.jetbrains.kotlin.psi.KtValueArgument;
import org.jetbrains.kotlin.psi.KtValueArgumentList;
import org.jetbrains.kotlin.psi.KtUserType;
import org.jetbrains.kotlin.psi.KtWhenConditionInRange;
import org.jetbrains.kotlin.psi.KtWhenConditionIsPattern;
import org.jetbrains.kotlin.psi.KtWhenConditionWithExpression;
import org.jetbrains.kotlin.psi.KtWhenEntry;
import org.jetbrains.kotlin.psi.KtWhenExpression;
import org.jetbrains.kotlin.psi.KtWhileExpressionBase;
import org.jetbrains.kotlin.psi.ValueArgument;

/** Extracts a bounded authored use shape. Only the subsequent compiler run can resolve it. */
public final class SourceLookupShape {
    private static final int MAX_ENVELOPE = 16_384;
    private static final int MAX_REFERENCES = 256;
    private static final int MAX_TEMPLATE_INTERPOLATIONS = 16;
    private static final Pattern SIMPLE_NAME = Pattern.compile("[A-Za-z_][A-Za-z_0-9]*");
    private static final Pattern IMPORT_PATH = Pattern.compile("[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)+");

    private SourceLookupShape() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 3) return;
        Path input = Path.of(args[0]);
        if (Files.size(input) > 256_000) return;
        String text = Files.readString(input);
        int start = Integer.parseInt(args[1]);
        int end = Integer.parseInt(args[2]);
        if (start < 0 || end <= start || end > text.length()) return;
        var disposable = Disposer.newDisposable("Godot Kotlin lookup shape");
        try {
            var configuration = new CompilerConfiguration();
            FrontendConfigurationKeysKt.setExtensionsStorage(configuration, new CompilerPluginRegistrar.ExtensionStorage());
            var env = KotlinCoreEnvironment.createForProduction(disposable, configuration,
                    EnvironmentConfigFiles.NATIVE_CONFIG_FILES);
            var file = new KtPsiFactory(env.getProject()).createFile("buffer.kt", text);
            if (file.getText().equals(text)) System.out.print(shape(file, start, end));
        } finally {
            Disposer.dispose(disposable);
        }
    }

    private static String shape(KtFile file, int start, int end) {
        var leaf = file.findElementAt(start);
        if (leaf == null || !(leaf.getParent() instanceof KtNameReferenceExpression reference)
                || reference.getReferencedNameElement() != leaf || leaf.getTextOffset() != start
                || leaf.getTextRange().getEndOffset() != end || PsiTreeUtil.hasErrorElements(file)) return "";
        String visibleName = leaf.getText();
        if (!SIMPLE_NAME.matcher(visibleName).matches()) return "";

        boolean insideTemplate = PsiTreeUtil.getParentOfType(reference, KtSimpleNameStringTemplateEntry.class,
                KtBlockStringTemplateEntry.class) != null;
        var call = reference.getParent() instanceof KtCallExpression candidate && candidate.getCalleeExpression() == reference
                ? candidate : null;
        boolean isCall = call != null;
        boolean isSelector = reference.getParent() instanceof KtQualifiedExpression scope
                && scope.getSelectorExpression() == reference;
        boolean isType = isTypeSegment(reference);
        boolean aliasUse = isCall && file.getImportDirectives().stream()
                .anyMatch(directive -> visibleName.equals(directive.getAliasName()));
        var top = PsiTreeUtil.findFirstParent(reference, node -> node.getParent() == file);
        PsiElement envelope;
        boolean templateReceiverCall = insideTemplate && call != null
                && call.getParent() instanceof KtQualifiedExpression qualified && qualified.getSelectorExpression() == call
                && qualified.getReceiverExpression() instanceof KtParenthesizedExpression group
                && (group.getExpression() instanceof KtBinaryExpressionWithTypeRHS
                    || group.getExpression() instanceof KtWhenExpression);
        // Use the authored receiver proof for template property reads and calls on cast or when results.
        boolean lexicalFirst = isType || templateReceiverCall || (insideTemplate && isSelector && !isCall)
                || PsiTreeUtil.getParentOfType(reference, KtIfExpression.class, KtWhenExpression.class) != null;
        FunctionScope lexical = lexicalFirst ? FunctionScope.forUse(file, reference) : null;
        if (lexical != null) {
            envelope = lexical.envelope;
        } else if ((insideTemplate || aliasUse) && top instanceof KtProperty property && property.getDelegateExpression() == null
                && property.getReceiverTypeReference() == null && property.getContextParameters().isEmpty()) {
            envelope = property.getInitializer();
        } else if ((insideTemplate || aliasUse) && top instanceof KtNamedFunction function && !function.hasBlockBody()
                && function.getReceiverTypeReference() == null && function.getValueParameters().isEmpty()
                && function.getTypeParameters().isEmpty() && function.getContextParameters().isEmpty()) {
            envelope = function.getBodyExpression();
        } else {
            if (lexicalFirst) return "";
            lexical = FunctionScope.forUse(file, reference);
            if (lexical == null) return "";
            envelope = lexical.envelope;
        }
        var containingLambda = PsiTreeUtil.getParentOfType(reference, KtLambdaExpression.class, true, KtFile.class);
        boolean authoredCallback = lexical != null && !lexical.authoredLambdas.isEmpty();
        if (((isType || !isCall && isSelector) && lexical == null)
                || envelope == null || envelope.getTextLength() > MAX_ENVELOPE
                || !PsiTreeUtil.isAncestor(envelope, reference, false)
                || (containingLambda != null && (lexical == null
                    || (!lexical.authoredLambdas.contains(containingLambda)
                        && !lexical.lazyLambdas.contains(containingLambda))))) return "";

        var references = PsiTreeUtil.findChildrenOfType(envelope, KtNameReferenceExpression.class);
        if (references.size() > MAX_REFERENCES) return "";
        for (var candidate : references) {
            String name = candidate.getReferencedNameElement().getText();
            if (!SIMPLE_NAME.matcher(name).matches()) return "";
        }
        String target = "";
        var aliases = new ArrayList<String>();
        var aliasNames = new TreeSet<String>();
        for (var directive : file.getImportDirectives()) {
            String alias = directive.getAliasName();
            // An operator alias can participate even when the authored expression never spells it.
            // Keep every explicit alias so the host proves both ordinary and implicit candidates.
            if (alias == null) continue;
            var path = directive.getImportedFqName();
            if (!SIMPLE_NAME.matcher(alias).matches() || path == null
                    || !IMPORT_PATH.matcher(path.asString()).matches() || directive.isAllUnder()
                    || !aliasNames.add(alias) || aliases.size() >= 4) return "";
            long visibleImports = file.getImportDirectives().stream().filter(item -> {
                var imported = item.getImportedFqName();
                if (imported == null || item.isAllUnder()) return false;
                return alias.equals(item.getAliasName() == null ? imported.shortName().asString() : item.getAliasName());
            }).count();
            if (visibleImports != 1) return "";
            aliases.add(alias + "\t" + path.asString());
            if (!isType && alias.equals(visibleName)) target = path.asString();
        }
        if (!insideTemplate && lexical == null && target.isEmpty()) return "";
        var binding = lexical == null || isSelector ? null
                : isType ? lexical.selectedTypeBinding : lexical.selectedBinding;
        if (binding != null && binding.namedFunction()) {
            var localScope = lexical;
            long declarations = PsiTreeUtil.findChildrenOfType(envelope, KtNamedFunction.class).stream()
                    .filter(function -> visibleName.equals(function.getName()) && function.getNameIdentifier() != null
                            && localScope.lineOf(function.getNameIdentifier()) == binding.line()).count();
            if (declarations != 1) return "";
        }
        if (binding != null) target = "";
        var range = envelope.getTextRange();
        String scopeKind = insideTemplate ? "template" : lexical != null ? "lexical" : "alias";
        String useKind = isType ? "type" : lexical != null && lexical.write ? "write"
                : lexical != null && lexical.referenceArgument ? "reference"
                : !isCall ? "read" : binding == null || binding.namedFunction() ? "call" : "invoke";
        StringBuilder out = new StringBuilder("PSI1\t").append(start).append('\t').append(end).append('\t')
                .append(range.getStartOffset()).append('\t').append(range.getEndOffset()).append('\t')
                .append(useKind).append('\t').append(visibleName).append('\t')
                .append(scopeKind).append('\t').append(target).append('\n');
        for (String alias : aliases) out.append("ALIAS\t").append(alias).append('\n');
        if (lexical != null) {
            out.append("LEXICAL\t").append(binding == null ? 0 : binding.line()).append('\t');
            if (lexical.owner != null) out.append(file.getPackageFqName().asString()).append('\t').append(lexical.owner.getName());
            else out.append('\t');
            out.append('\n');
            if (lexical.effects) out.append("EFFECTS\n");
            if (lexical.inheritance) out.append("INHERITANCE\n");
            if (lexical.initialization) out.append("INITIALIZATION\n");
            if (lexical.genericOwner()) out.append("GENERIC_OWNER\n");
            if (lexical.delegated) out.append("DELEGATED\n");
            if (lexical.delegatedOwner) out.append("DELEGATED_OWNER\n");
            if (lexical.receiverChain) out.append("RECEIVER_CHAIN\n");
            if (lexical.boundValueReceiver && useKind.equals("call")) out.append("BOUND_VALUE_RECEIVER\n");
            if (authoredCallback) {
                out.append("AUTHORED_CALLBACK\n");
                if (containingLambda != null && lexical.authoredLambdas.contains(containingLambda))
                    out.append("CALLBACK_BODY\n");
            }
            if (lexical.namedLocalScope) out.append("NAMED_LOCAL_SCOPE\n");
            if (lexical.destructuredScope) out.append("DESTRUCTURED_SCOPE\n");
            if (lexical.inferredLocalScope) out.append("INFERRED_LOCAL_SCOPE\n");
            if (lexical.catchScope) out.append("CATCH_SCOPE\n");
            for (String root : lexical.chainImports) out.append("CHAIN_IMPORT\t").append(root).append('\n');
            for (String factory : lexical.packageFactories) out.append("PACKAGE_FACTORY\t").append(factory).append('\n');
            for (String factory : lexical.qualifiedFactories) out.append("QUALIFIED_FACTORY\t").append(factory).append('\n');
            for (String lazy : lexical.lazyCalls) out.append("LAZY\t").append(lazy).append('\n');
            for (String name : lexical.names) out.append("NAME\t").append(name).append('\n');
            for (String qualifier : lexical.qualifiers) out.append("QUAL\t").append(qualifier).append('\n');
        }
        return out.toString();
    }

    private static boolean isTypeSegment(KtNameReferenceExpression reference) {
        return reference.getParent() instanceof KtUserType type && type.getReferenceExpression() == reference;
    }

    private record Binding(int line, boolean receiverFunction, boolean namedFunction, boolean requiresReceiverProof) {}

    /** PSI nodes supply the lexical environment; this witness never resolves a symbol. */
    private static final class FunctionScope {
        private final KtClass owner;
        private final KtFile file;
        private final KtNameReferenceExpression use;
        private final ArrayDeque<TreeMap<String, Binding>> frames = new ArrayDeque<>();
        private final TreeSet<String> names = new TreeSet<>();
        private final TreeSet<String> qualifiers = new TreeSet<>();
        private final TreeMap<String, Binding> ownerTypes = new TreeMap<>();
        private final TreeSet<String> chainImports = new TreeSet<>();
        private final TreeSet<String> packageFactories = new TreeSet<>();
        private final TreeSet<String> qualifiedFactories = new TreeSet<>();
        private final TreeSet<String> activeReceiverFactories = new TreeSet<>();
        private final TreeSet<String> lazyCalls = new TreeSet<>();
        private final ArrayList<KtLambdaExpression> lazyLambdas = new ArrayList<>();
        private final ArrayList<KtLambdaExpression> authoredLambdas = new ArrayList<>();
        private int visited;
        private int typesVisited;
        private boolean visitedUse;
        private boolean effects;
        private boolean inheritance;
        private boolean initialization;
        private boolean delegated;
        private boolean delegatedOwner;
        private boolean delegateValue;
        private boolean receiverChain;
        private boolean boundValueReceiver;
        private boolean referenceArgument;
        private boolean authoredLambdaBody;
        private String authoredLambdaLabel;
        private boolean namedLocalScope;
        private boolean destructuredScope;
        private boolean inferredLocalScope;
        private boolean catchScope;
        private int localFunctionDepth;
        private boolean write;
        private boolean instanceReceiver;
        private String topLevelExtensionLabel;
        private Binding selectedBinding;
        private Binding selectedTypeBinding;
        private PsiElement envelope;

        private FunctionScope(KtClass owner, KtFile file, KtNameReferenceExpression use) {
            this.owner = owner;
            this.file = file;
            this.use = use;
            this.instanceReceiver = owner != null;
            frames.push(new TreeMap<>());
        }

        static FunctionScope forUse(KtFile file, KtNameReferenceExpression use) {
            var function = PsiTreeUtil.getParentOfType(use, KtNamedFunction.class, true, KtFile.class);
            if (function == null) return forInitialization(file, use);
            var selectedFunction = function;
            int localDepth = 0;
            while (function.getParent() instanceof KtBlockExpression block) {
                if (++localDepth > 2) return null;
                function = PsiTreeUtil.getParentOfType(block, KtNamedFunction.class, true, KtFile.class);
                if (function == null) return null;
            }
            if (localDepth > 0 && (isTypeSegment(use) || selectedFunction.getBodyExpression() == null
                    || !PsiTreeUtil.isAncestor(selectedFunction.getBodyExpression(), use, false))) return null;
            var extensionReceiver = function.getReceiverTypeReference();
            if (!function.getContextReceivers().isEmpty() || !function.getTypeParameters().isEmpty()
                    || function.getValueParameters().size() > 16 || function.getContextParameters().size() > 8) return null;
            if (extensionReceiver != null && (function.getParent() != file || localDepth != 0)) return null;

            KtClass owner = null;
            if (function.getParent() != file) {
                if (!(function.getParent() instanceof KtClassBody body) || !(body.getParent() instanceof KtClass type)
                        || !authoredOwner(file, type)) return null;
                owner = type;
            }
            var body = function.getBodyExpression();
            PsiElement envelope = isTypeSegment(use) ? function : body;
            if (body == null || function.getTextLength() > MAX_ENVELOPE
                    || !PsiTreeUtil.isAncestor(envelope, use, false)) return null;
            var scope = new FunctionScope(owner, file, use);
            scope.namedLocalScope = localDepth > 0;
            scope.effects = function.hasModifier(KtTokens.SUSPEND_KEYWORD) || !function.getContextParameters().isEmpty();
            if (owner != null && !scope.ownerSignature()) return null;
            if (extensionReceiver != null) {
                if (function.getName() == null || !scope.type(extensionReceiver)) return null;
                // Retain the written receiver for FIR dispatch of unqualified and explicit calls.
                // Any context argument types join the same closure below.
                scope.topLevelExtensionLabel = function.getName();
                scope.receiverChain = true;
            }
            if (function.getTypeReference() != null && !scope.type(function.getTypeReference())) return null;
            for (var parameter : function.getContextParameters()) {
                if (!authoredContext(parameter)) return null;
                var name = parameter.getNameIdentifier();
                var type = parameter.getTypeReference();
                // An anonymous slot contributes to implicit context resolution without introducing a lexical name.
                boolean complete = "_".equals(name.getText()) ? scope.type(type) : scope.bind(name, type);
                if (!complete) return null;
            }
            for (var parameter : function.getValueParameters()) {
                if (parameter.isVarArg() || parameter.hasDefaultValue()
                        || !scope.bind(parameter.getNameIdentifier(), parameter.getTypeReference())) return null;
            }
            scope.envelope = envelope;
            if (!scope.expression(body, false, 0) || !scope.visitedUse) return null;
            return scope;
        }

        private static boolean authoredOwner(KtFile file, KtClass type) {
            return type.getParent() == file && !type.isInterface() && type.getName() != null
                    && SIMPLE_NAME.matcher(type.getName()).matches() && !type.hasModifier(KtTokens.INNER_KEYWORD)
                    && !type.hasModifier(KtTokens.DATA_KEYWORD) && type.getContextReceivers().isEmpty();
        }

        private static FunctionScope forInitialization(KtFile file, KtNameReferenceExpression use) {
            var container = PsiTreeUtil.findFirstParent(use, node -> node instanceof KtConstructor<?>
                    || node instanceof KtSuperTypeCallEntry || node instanceof KtDelegatedSuperTypeEntry
                    || node instanceof KtClassInitializer
                    || node instanceof KtProperty property
                        && (property.getParent() == file || property.getParent() instanceof KtClassBody));
            if (container == null) return forOwnerBound(file, use);
            if (container.getTextLength() > MAX_ENVELOPE) return null;
            var owner = PsiTreeUtil.getParentOfType(container, KtClass.class, true, KtFile.class);
            boolean authored = owner == null ? container.getParent() == file : authoredOwner(file, owner);
            if (!authored) return null;
            var scope = new FunctionScope(owner, file, use);
            scope.initialization = true;
            if (owner != null && !scope.ownerSignature()) return null;

            if (container instanceof KtConstructor<?> constructor) {
                if (constructor.getContainingClassOrObject() != owner) return null;
                scope.instanceReceiver = false;
                return scope.constructorUse(constructor) ? scope : null;
            }
            var accessor = container instanceof KtProperty
                    ? PsiTreeUtil.getParentOfType(use, KtPropertyAccessor.class, true, KtProperty.class) : null;
            var accessorBody = accessor == null ? null : accessor.getBodyExpression();
            boolean inAccessor = containsUse(accessorBody, use);
            // Unlike a property initializer, an accessor cannot see non-property
            // primary constructor parameters. FIR resolves actual members of the owner.
            if (owner != null && !inAccessor && !scope.bindParameters(owner.getPrimaryConstructorParameters())) return null;
            if (container instanceof KtSuperTypeCallEntry parent) {
                if (owner == null || !owner.getSuperTypeListEntries().contains(parent)) return null;
                scope.instanceReceiver = false;
                var annotation = parent.getTypeReference();
                if (scope.genericOwner() && containsUse(annotation, use)) {
                    return scope.typeUse(annotation) ? scope : null;
                }
                return scope.delegationUse(parent, parent.getValueArguments()) ? scope : null;
            }
            if (container instanceof KtDelegatedSuperTypeEntry parent) {
                if (owner == null || !owner.getSuperTypeListEntries().contains(parent)) return null;
                scope.instanceReceiver = false;
                var declared = parent.getTypeReference();
                if (containsUse(declared, use)) return scope.typeUse(declared) ? scope : null;
                return scope.initializerUse(parent.getDelegateExpression()) ? scope : null;
            }
            if (container instanceof KtClassInitializer initializer) {
                return initializer.getContainingDeclaration() == owner && scope.initializerUse(initializer.getBody())
                        ? scope : null;
            }
            if (!(container instanceof KtProperty property) || property.getReceiverTypeReference() != null
                    || !property.getContextParameters().isEmpty()) return null;
            var declared = property.getTypeReference();
            var delegate = property.getDelegateExpression();
            if (delegate != null) scope.delegateOperators(property);
            if ((scope.genericOwner() || delegate != null) && containsUse(declared, use)) {
                return scope.typeUse(declared) ? scope : null;
            }
            if (declared != null && !scope.type(declared)) return null;
            if (delegate != null) {
                scope.envelope = delegate;
                return containsUse(delegate, use) && scope.delegatedExpression(delegate, 0) && scope.visitedUse
                        ? scope : null;
            }
            if (inAccessor && accessor.isSetter() && !scope.bindSetterParameter(accessor.getParameter(), declared))
                return null;
            return scope.initializerUse(inAccessor ? accessorBody : property.getInitializer()) ? scope : null;
        }

        private boolean bindSetterParameter(KtParameter parameter, KtTypeReference propertyType) {
            if (parameter == null || parameter.isVarArg() || parameter.hasDefaultValue()) return false;
            var declared = parameter.getTypeReference();
            var type = declared == null ? propertyType : declared;
            // An untyped setter parameter takes the property's type. FIR infers that
            // type from the authored initializer when neither declaration spells it.
            return type == null ? bindName(parameter.getNameIdentifier()) : bind(parameter.getNameIdentifier(), type);
        }

        private static boolean containsUse(PsiElement scope, KtNameReferenceExpression use) {
            return scope != null && PsiTreeUtil.isAncestor(scope, use, false);
        }

        private static FunctionScope forOwnerBound(KtFile file, KtNameReferenceExpression use) {
            if (!isTypeSegment(use)) return null;
            var owner = PsiTreeUtil.getParentOfType(use, KtClass.class, true, KtFile.class);
            if (owner == null || !authoredOwner(file, owner)) return null;
            for (var parameter : owner.getTypeParameters()) {
                var bound = parameter.getExtendsBound();
                if (containsUse(bound, use)) return forOwnerBound(file, owner, use, bound);
            }
            for (var constraint : owner.getTypeConstraints()) {
                var bound = constraint.getBoundTypeReference();
                if (containsUse(bound, use)) return forOwnerBound(file, owner, use, bound);
            }
            return null;
        }

        private static FunctionScope forOwnerBound(KtFile file, KtClass owner, KtNameReferenceExpression use,
                KtTypeReference bound) {
            var scope = new FunctionScope(owner, file, use);
            return scope.ownerSignature() && scope.genericOwner() && scope.typeUse(bound) ? scope : null;
        }

        private boolean typeUse(KtTypeReference reference) {
            envelope = reference;
            return type(reference) && visitedUse;
        }

        private boolean constructorUse(KtConstructor<?> constructor) {
            var parameters = constructor.getValueParameters();
            if (parameters.size() > 16) return false;
            // Kotlin exposes only earlier parameters inside a default.
            for (var parameter : parameters) {
                var declared = parameter.getTypeReference();
                if (genericOwner() && containsUse(declared, use)) return typeUse(declared);
                var value = parameter.getDefaultValue();
                if (containsUse(value, use)) {
                    return !parameter.isVarArg() && type(parameter.getTypeReference()) && initializerUse(value);
                }
                if (!bindParameter(parameter)) return false;
            }
            if (!(constructor instanceof KtSecondaryConstructor secondary) || secondary.hasImplicitDelegationCall()) {
                return false;
            }
            var call = secondary.getDelegationCallOrNull();
            return call != null && call.getLambdaArguments().isEmpty() && delegationUse(call, call.getValueArguments());
        }

        private boolean bindParameter(KtParameter parameter) {
            return !parameter.isVarArg() && bind(parameter.getNameIdentifier(), parameter.getTypeReference());
        }

        private boolean bindParameters(List<KtParameter> parameters) {
            if (parameters.size() > 16) return false;
            for (var parameter : parameters) {
                if (!bindParameter(parameter)) return false;
            }
            return true;
        }

        private boolean initializerUse(KtExpression value) {
            envelope = value;
            return value != null && PsiTreeUtil.isAncestor(value, use, false)
                    && expression(value, false, 0) && visitedUse;
        }

        private boolean delegationUse(PsiElement call, List<? extends ValueArgument> arguments) {
            if (!PsiTreeUtil.isAncestor(call, use, false) || arguments.size() > 16) return false;
            envelope = call;
            for (var argument : arguments) {
                if (argument.getSpreadElement() != null || !expression(argument.getArgumentExpression(), false, 0)) {
                    return false;
                }
            }
            return visitedUse;
        }

        private static boolean authoredContext(KtParameter parameter) {
            var name = parameter.getNameIdentifier();
            return parameter.isContextParameter() && name != null && SIMPLE_NAME.matcher(name.getText()).matches()
                    && !parameter.hasDefaultValue() && !parameter.isVarArg();
        }

        private boolean genericOwner() {
            return !ownerTypes.isEmpty();
        }

        private boolean ownerSignature() {
            var parameters = owner.getTypeParameters();
            var constraints = owner.getTypeConstraints();
            if (parameters.size() > 8 || constraints.size() > 16) return false;
            for (var parameter : parameters) {
                var name = parameter.getNameIdentifier();
                if (name == null || !SIMPLE_NAME.matcher(name.getText()).matches()
                        || !parameter.getAnnotationEntries().isEmpty() || parameter.hasModifier(KtTokens.REIFIED_KEYWORD)
                        || ownerTypes.putIfAbsent(name.getText(), new Binding(lineOf(name), false, false, false)) != null) return false;
            }
            for (var parameter : parameters) {
                var bound = parameter.getExtendsBound();
                if (bound != null && !type(bound)) return false;
            }
            for (var constraint : constraints) {
                var subject = constraint.getSubjectTypeParameterName();
                if (subject == null || !ownerTypes.containsKey(subject.getReferencedName())
                        || !constraint.getAnnotationEntries().isEmpty() || !type(constraint.getBoundTypeReference())) return false;
            }
            return ownerParents() && ownerMembers();
        }

        private boolean ownerParents() {
            var parents = owner.getSuperTypeListEntries();
            if (parents.size() > 8) return false;
            inheritance = !parents.isEmpty();
            delegatedOwner = parents.stream().anyMatch(parent -> parent instanceof KtDelegatedSuperTypeEntry);
            for (var parent : parents) {
                if (parent instanceof KtSuperTypeCallEntry call) {
                    if (!call.getLambdaArguments().isEmpty() || call.getValueArguments().size() > 16) return false;
                    if (!initialization && !genericOwner() && !delegatedOwner && !call.getValueArguments().isEmpty()
                            && !parentConstructorHeader(call)) return false;
                } else if (parent instanceof KtDelegatedSuperTypeEntry delegate) {
                    if (!delegateHeader(delegate)) return false;
                } else if (!(parent instanceof KtSuperTypeEntry)) {
                    return false;
                }
                if (!type(parent.getTypeReference())) return false;
            }
            return true;
        }

        private boolean parentConstructorHeader(KtSuperTypeCallEntry call) {
            var parameters = owner.getPrimaryConstructorParameters();
            if (parameters.size() > 16) return false;
            // Parent arguments bind primary parameters, never the instance or its members.
            // A default can see earlier parameters, so add a binding only after its expression.
            frames.push(new TreeMap<>());
            boolean hadReceiver = instanceReceiver;
            instanceReceiver = false;
            try {
                for (var parameter : parameters) {
                    var value = parameter.getDefaultValue();
                    if (value != null && !expression(value, false, 0)) return false;
                    if (!bindParameter(parameter)) return false;
                }
                for (var argument : call.getValueArguments()) {
                    if (argument.getSpreadElement() != null
                            || !expression(argument.getArgumentExpression(), false, 0)) return false;
                }
                return true;
            } finally {
                instanceReceiver = hadReceiver;
                frames.pop();
            }
        }

        private boolean delegateHeader(KtDelegatedSuperTypeEntry delegate) {
            frames.push(new TreeMap<>());
            boolean hadReceiver = instanceReceiver;
            instanceReceiver = false;
            try {
                return bindParameters(owner.getPrimaryConstructorParameters())
                        && expression(delegate.getDelegateExpression(), false, 0);
            } finally {
                instanceReceiver = hadReceiver;
                frames.pop();
            }
        }

        private boolean ownerMembers() {
            if (owner.getDeclarations().size() > 32) return false;
            for (var declaration : owner.getDeclarations()) {
                if (declaration instanceof KtNamedFunction member) {
                    if (member.getReceiverTypeReference() != null || !member.getTypeParameters().isEmpty()
                            || !member.getContextReceivers().isEmpty() || member.getContextParameters().size() > 8
                            || member.getValueParameters().size() > 16) return false;
                    for (var parameter : member.getContextParameters()) {
                        if (!authoredContext(parameter) || !type(parameter.getTypeReference())) return false;
                    }
                    for (var param : member.getValueParameters()) {
                        if (param.isVarArg() || param.hasDefaultValue() || !type(param.getTypeReference())) return false;
                    }
                    var result = member.getTypeReference();
                    if (result == null ? !inferredMemberResult(member) : !type(result)) return false;
                } else if (declaration instanceof KtProperty property) {
                    if (property.getReceiverTypeReference() != null || !property.getContextParameters().isEmpty()) {
                        return false;
                    }
                    var declared = property.getTypeReference();
                    var value = property.getDelegateExpression();
                    if (declared != null && !type(declared)) return false;
                    if (value != null) {
                        delegateOperators(property);
                        if (declared == null && !memberDelegateValue(value)) return false;
                    } else if (declared == null && !inferredMemberProperty(property)) {
                        return false;
                    }
                } else if ((initialization || genericOwner() || delegatedOwner) && declaration instanceof KtSecondaryConstructor secondary) {
                    var parameters = secondary.getValueParameters();
                    if (parameters.size() > 16) return false;
                    for (var parameter : parameters) {
                        if (parameter.isVarArg() || !type(parameter.getTypeReference())) return false;
                    }
                } else if (!((initialization || genericOwner() || delegatedOwner) && declaration instanceof KtClassInitializer)) {
                    return false;
                }
            }
            return true;
        }

        private boolean inferredMemberProperty(KtProperty property) {
            var initializer = property.getInitializer();
            var getter = property.getGetter();
            if (property.isVar() ? initializer == null || getter != null : property.getSetter() != null) return false;
            if (getter != null) {
                if (initializer != null || getter.hasBlockBody()) return false;
                initializer = getter.getBodyExpression();
            }
            // Keep the initializer or expression-bodied getter in the same dependency proof.
            // FIR determines the inferred receiver type, including a possible inherited member.
            return initializer != null && initializer.getTextLength() <= MAX_ENVELOPE
                    && (containsUse(initializer, use) || expression(initializer, false, 0));
        }

        private boolean inferredMemberResult(KtNamedFunction member) {
            var body = member.getBodyExpression();
            // A block body declares Unit. The active member's expression gets
            // its own scope walk; a sibling's inferred result needs its own parameters.
            if (body instanceof KtBlockExpression) return true;
            if (body == null || body.getTextLength() > MAX_ENVELOPE) return false;
            if (PsiTreeUtil.isAncestor(body, use, false)) return true;

            frames.push(new TreeMap<>());
            try {
                for (var parameter : member.getContextParameters()) {
                    var name = parameter.getNameIdentifier();
                    if (!"_".equals(name.getText()) && !bind(name, parameter.getTypeReference())) return false;
                }
                return bindParameters(member.getValueParameters()) && expression(body, false, 0);
            } finally {
                frames.pop();
            }
        }

        private boolean bind(PsiElement name, KtTypeReference type) {
            if (!type(type)) return false;
            boolean receiverFunction = typeElement(type) instanceof KtFunctionType function
                    && function.getReceiverTypeReference() != null;
            return bindName(name, receiverFunction);
        }

        private boolean bindName(PsiElement name) {
            return bindName(name, false);
        }

        private boolean bindName(PsiElement name, boolean receiverFunction) {
            return bindName(name, receiverFunction, false);
        }

        private boolean bindName(PsiElement name, boolean receiverFunction, boolean namedFunction) {
            boolean delegated = name != null && name.getParent() instanceof KtProperty property
                && property.getDelegateExpression() != null;
            return bindName(name, receiverFunction, namedFunction, delegated);
        }

        private boolean bindName(PsiElement name, boolean receiverFunction, boolean namedFunction,
                                 boolean requiresReceiverProof) {
            if (name == null || !SIMPLE_NAME.matcher(name.getText()).matches()) return false;
            return frames.peek().putIfAbsent(name.getText(),
                    new Binding(lineOf(name), receiverFunction, namedFunction, requiresReceiverProof)) == null;
        }

        private int lineOf(PsiElement declaration) {
            return 1 + (int) file.getText().substring(0, declaration.getTextOffset()).chars().filter(ch -> ch == '\n').count();
        }

        private Binding binding(String name) {
            for (var frame : frames) {
                var bound = frame.get(name);
                if (bound != null) return bound;
            }
            return null;
        }

        private boolean block(KtBlockExpression block, int depth) {
            frames.push(new TreeMap<>());
            try {
                return statements(block, depth);
            } finally {
                frames.pop();
            }
        }

        private boolean statements(KtBlockExpression block, int depth) {
            var statements = block.getStatements();
            if (statements.size() > 16) return false;
            for (var statement : statements) {
                if (statement instanceof KtProperty property) {
                    if (!local(property, depth, false)) return false;
                } else if (statement instanceof KtDestructuringDeclaration declaration) {
                    if (!expression(declaration.getInitializer(), false, depth) || !destructure(declaration)) return false;
                } else if (statement instanceof KtNamedFunction function) {
                    namedLocalScope = true;
                    if (!localFunction(function, depth)) return false;
                } else if (!expression(statement, false, depth)) {
                    return false;
                }
            }
            return true;
        }

        private boolean localFunction(KtNamedFunction function, int depth) {
            var body = function.getBodyExpression();
            var result = function.getTypeReference();
            var name = function.getNameIdentifier();
            var parameters = function.getValueParameters();
            if (localFunctionDepth >= 2 || body == null || name == null
                    || !SIMPLE_NAME.matcher(name.getText()).matches() || function.getModifierList() != null
                    || function.getReceiverTypeReference() != null || !function.getTypeParameters().isEmpty()
                    || !function.getContextReceivers().isEmpty() || !function.getContextParameters().isEmpty()
                    || parameters.size() > 16) return false;
            // An expression body contributes its inferred result's dependencies during the normal walk.
            // FIR must still resolve that result within the proved scope.
            if (result == null ? function.hasBlockBody() : !type(result)) return false;

            frames.push(new TreeMap<>());
            ++localFunctionDepth;
            try {
                for (var parameter : parameters) {
                    if (parameter.isVarArg() || parameter.hasDefaultValue() || !parameter.getAnnotationEntries().isEmpty()
                            || !bind(parameter.getNameIdentifier(), parameter.getTypeReference())) return false;
                }
                if (!expression(body, false, depth + 1)) return false;
            } finally {
                --localFunctionDepth;
                frames.pop();
            }
            // A later sibling can capture this declaration. Its parameters and locals never escape.
            return bindName(name, false, true);
        }

        private boolean destructure(KtDestructuringDeclaration declaration) {
            var entries = declaration.getEntries();
            if (declaration.isVar() || declaration.getLPar() == null || declaration.getRPar() == null
                    || declaration.getModifierList() != null
                    || declaration.getTypeReference() != null || entries.isEmpty() || entries.size() > 8) return false;
            for (int index = 0; index < entries.size(); ++index) {
                var entry = entries.get(index);
                var name = entry.getNameIdentifier();
                var type = entry.getTypeReference();
                if (name == null || entry.hasInitializer() || entry.getModifierList() != null
                        || entry.getOwnValOrVarKeyword() != null) return false;
                // Native K2 checks componentN even for an ignored slot, although it binds no value.
                names.add("component" + (index + 1));
                if ("_".equals(name.getText())) {
                    if (type != null) return false;
                    continue;
                }
                if (type == null ? !bindName(name) : !bind(name, type)) return false;
            }
            destructuredScope = true;
            return true;
        }

        private boolean forLoop(KtForExpression loop, int depth) {
            var parameter = loop.getLoopParameter();
            if (parameter == null || !expression(loop.getLoopRange(), false, depth)) return false;

            // The compiler introduces these calls even though the source only writes `in`.
            names.add("iterator");
            names.add("hasNext");
            names.add("next");
            frames.push(new TreeMap<>());
            try {
                var destructuring = loop.getDestructuringDeclaration();
                if (destructuring != null) {
                    return destructure(destructuring) && expression(loop.getBody(), false, depth);
                }
                var declared = parameter.getTypeReference();
                boolean bound = declared == null ? bindName(parameter.getNameIdentifier())
                        : bind(parameter.getNameIdentifier(), declared);
                return bound && expression(loop.getBody(), false, depth);
            } finally {
                frames.pop();
            }
        }

        private boolean whileLoop(KtWhileExpressionBase loop, int depth) {
            var body = loop.getBody();
            var condition = loop.getCondition();
            if (!(loop instanceof KtDoWhileExpression)) {
                return expression(condition, false, depth) && expression(body, false, depth);
            }
            if (!(body instanceof KtBlockExpression blockBody)) {
                return expression(body, false, depth) && expression(condition, false, depth);
            }
            // Kotlin exposes direct do-block declarations to the trailing condition.
            frames.push(new TreeMap<>());
            try {
                return statements(blockBody, depth) && expression(condition, false, depth);
            } finally {
                frames.pop();
            }
        }

        private boolean memberDelegateValue(KtExpression value) {
            frames.push(new TreeMap<>());
            try {
                return bindParameters(owner.getPrimaryConstructorParameters()) && delegatedExpression(value, 0);
            } finally {
                frames.pop();
            }
        }

        private boolean delegatedExpression(KtExpression value, int depth) {
            boolean wasDelegateValue = delegateValue;
            delegateValue = true;
            try {
                return expression(value, false, depth);
            } finally {
                delegateValue = wasDelegateValue;
            }
        }

        private boolean lazyValue(KtCallExpression call, KtNameReferenceExpression callee, int depth) {
            if (!delegateValue || !"lazy".equals(callee.getReferencedName()) || binding("lazy") != null
                    || !call.getTypeArguments().isEmpty()) return false;
            var list = call.getValueArgumentList();
            var arguments = list == null ? List.<ValueArgument>of() : list.getArguments();
            var trailing = call.getLambdaArguments();
            KtLambdaExpression lambda;
            if (arguments.isEmpty() && trailing.size() == 1) {
                lambda = trailing.get(0).getLambdaExpression();
            } else if (arguments.size() == 1 && trailing.isEmpty()
                    && arguments.get(0).getSpreadElement() == null
                    && arguments.get(0).getArgumentExpression() instanceof KtLambdaExpression value) {
                var name = arguments.get(0).getArgumentName();
                if (name != null && !"initializer".equals(name.getAsName().asString())) return false;
                lambda = value;
            } else {
                return false;
            }
            if (lambda == null || !lambda.getValueParameters().isEmpty() || !name(callee, false)) return false;
            var range = call.getTextRange();
            String key = range.getStartOffset() + "\t" + range.getEndOffset();
            if (!lazyCalls.contains(key)) {
                if (lazyCalls.size() >= 8) return false;
                lazyCalls.add(key);
                lazyLambdas.add(lambda);
            }
            var body = lambda.getBodyExpression();
            return body != null && expression(body, false, depth);
        }

        private void delegateOperators(KtProperty property) {
            // Kotlin may resolve these functions even though the author neither names nor calls them.
            delegated = true;
            names.add("provideDelegate");
            names.add("getValue");
            if (property.isVar()) names.add("setValue");
        }

        private boolean local(KtProperty property, int depth, boolean subject) {
            // The initializer still sees the outer binding before the new name is introduced.
            var initializer = property.getInitializer();
            var declared = property.getTypeReference();
            var delegate = property.getDelegateExpression();
            if (authoredLambdaBody && (property.isVar() || delegate != null)) return false;
            if (property.isVar() && delegate == null) return false;
            if (delegate != null) {
                if (subject) return false;
                delegateOperators(property);
                if (!delegatedExpression(delegate, depth)) return false;
                var identifier = property.getNameIdentifier();
                return declared == null ? bindName(identifier) : bind(identifier, declared);
            }
            if (!expression(initializer, false, depth)) return false;
            if (declared != null) return bind(property.getNameIdentifier(), declared);
            boolean copiesBinding = initializer instanceof KtNameReferenceExpression reference
                    && binding(reference.getReferencedName()) != null;
            if (subject) {
                if (copiesBinding) return bindName(property.getNameIdentifier());
                // The expression walk proved the complete call or branch before binding its result.
                while (initializer instanceof KtParenthesizedExpression group) initializer = group.getExpression();
                if (!(initializer instanceof KtCallExpression || initializer instanceof KtTryExpression
                      || initializer instanceof KtIfExpression
                      || (initializer instanceof KtBinaryExpression elvis && safeAccessElvisInitializer(elvis))) &&
                    !(initializer instanceof KtQualifiedExpression qualified
                        && qualified.getSelectorExpression() instanceof KtCallExpression)) return false;
            }
            if (property.getModifierList() != null || (!copiesBinding && !inferredLocalInitializer(initializer)))
                return false;
            // The initializer's candidates are part of the witness. FIR decides the resulting type.
            inferredLocalScope = true;
            return bindName(property.getNameIdentifier(), false, false, true);
        }

        private boolean inferredLocalInitializer(KtExpression initializer) {
            // The expression walk already proved the contents of each group.
            while (initializer instanceof KtParenthesizedExpression group) initializer = group.getExpression();
            if (initializer instanceof KtCallExpression || initializer instanceof KtQualifiedExpression
                    || initializer instanceof KtWhenExpression || initializer instanceof KtTryExpression
                    || initializer instanceof KtArrayAccessExpression
                    || initializer instanceof KtBinaryExpressionWithTypeRHS
                    || initializer instanceof KtCallableReferenceExpression || initializer instanceof KtIsExpression
                    || nonNullAssertion(initializer)) return true;
            if (initializer instanceof KtUnaryExpression unary) {
                return updateOperator(unary.getOperationToken())
                        || (unary instanceof KtPrefixExpression && prefixOperator(unary.getOperationToken()) != null);
            }
            if (initializer instanceof KtIfExpression conditional) return conditional.getElse() != null;
            if (!(initializer instanceof KtBinaryExpression binary)) return false;
            var token = binary.getOperationToken();
            if (binaryValueOperator(binary) != null || predicateOperator(token)) return true;
            if (token != KtTokens.ELVIS) return false;

            var fallback = binary.getRight();
            return fallback instanceof KtReturnExpression || fallback instanceof KtThrowExpression
                    || safeAccessElvisInitializer(binary);
        }

        private static boolean safeAccessElvisInitializer(KtBinaryExpression expression) {
            return expression.getOperationToken() == KtTokens.ELVIS
                    && safeInitializer(expression.getLeft())
                    && expression.getRight() instanceof KtCallExpression;
        }

        private static boolean elvisFallback(KtExpression value) {
            return value.getParent() instanceof KtBinaryExpression binary
                    && binary.getOperationToken() == KtTokens.ELVIS && binary.getRight() == value;
        }

        private static KtExpression lastBranchStatement(KtBlockExpression block) {
            var statements = block.getStatements();
            return statements.isEmpty() || statements.size() > 16 ? null : statements.get(statements.size() - 1);
        }

        private static boolean branchExit(KtExpression expression) {
            KtExpression arm = expression;
            if (arm.getParent() instanceof KtBlockExpression block) {
                if (lastBranchStatement(block) != arm) return false;
                arm = block;
            }
            var parent = arm.getParent();
            if (parent instanceof KtWhenEntry entry) return entry.getExpression() == arm;
            if (parent instanceof KtCatchClause clause) return clause.getCatchBody() == arm;
            if (parent instanceof KtTryExpression attempt) return attempt.getTryBlock() == arm;
            return parent != null && parent.getParent() instanceof KtIfExpression conditional
                    && (conditional.getThen() == arm || conditional.getElse() == arm);
        }

        private static boolean terminatingArm(KtExpression arm) {
            if (arm instanceof KtBlockExpression block) arm = lastBranchStatement(block);
            return arm instanceof KtThrowExpression
                    || arm instanceof KtReturnExpression returned && returned.getTargetLabel() == null
                        && returned.getReturnedExpression() == null;
        }

        private static boolean safeInitializer(KtExpression value) {
            while (value instanceof KtParenthesizedExpression group) value = group.getExpression();
            return value instanceof KtSafeQualifiedExpression
                    || value instanceof KtBinaryExpressionWithTypeRHS cast
                    && cast.getOperationReference().getReferencedNameElementType() == KtTokens.AS_SAFE;
        }

        private boolean tryScope(KtTryExpression attempt, int depth) {
            var catches = attempt.getCatchClauses();
            var cleanup = attempt.getFinallyBlock();
            if (catches.size() > 8 || (catches.isEmpty() && cleanup == null)
                    || !expression(attempt.getTryBlock(), false, depth)) return false;
            for (var clause : catches) {
                var parameter = clause.getCatchParameter();
                if (parameter == null || parameter.hasValOrVar() || parameter.isVarArg() || parameter.hasDefaultValue()
                        || !parameter.getAnnotationEntries().isEmpty()) return false;
                // Exception bindings are visible in this catch body only.
                frames.push(new TreeMap<>());
                try {
                    if (!bind(parameter.getNameIdentifier(), parameter.getTypeReference())
                            || !expression(clause.getCatchBody(), false, depth)) return false;
                } finally {
                    frames.pop();
                }
            }
            catchScope = true;
            return cleanup == null || expression(cleanup.getFinalExpression(), false, depth);
        }

        private boolean cases(KtWhenExpression choice, int depth) {
            var variable = choice.getSubjectVariable();
            var subject = choice.getSubjectExpression();
            boolean hasSubject = variable != null || subject != null;
            var entries = choice.getEntries();
            if (entries.isEmpty() || entries.size() > 16) return false;
            frames.push(new TreeMap<>());
            try {
                if (variable != null ? !local(variable, depth, true)
                        : subject != null && !expression(subject, false, depth)) return false;
                for (var entry : entries) {
                    var conditions = entry.getConditions();
                    if (conditions.length > 8 || entry.isElse() != (conditions.length == 0)) return false;
                    for (var condition : conditions) {
                        if (condition instanceof KtWhenConditionWithExpression compared) {
                            if (hasSubject) names.add("equals");
                            if (!expression(compared.getExpression(), false, depth)) return false;
                        } else if (condition instanceof KtWhenConditionInRange membership) {
                            // The subject is the argument to the range's contains operator.
                            names.add("contains");
                            receiverChain = true;
                            if (!hasSubject || !expression(membership.getRangeExpression(), false, depth)) return false;
                        } else if (!(condition instanceof KtWhenConditionIsPattern typeTest)
                                || !hasSubject || !type(typeTest.getTypeReference())) {
                            return false;
                        }
                    }
                    var guard = entry.getGuard();
                    if (guard != null && (!hasSubject || !expression(guard.getExpression(), false, depth))) return false;
                    if (!expression(entry.getExpression(), false, depth)) return false;
                }
                return true;
            } finally {
                frames.pop();
            }
        }

        private boolean type(KtTypeReference reference) {
            return type(reference, 0);
        }

        private static KtTypeElement typeElement(KtTypeReference reference) {
            var type = reference.getTypeElement();
            return type instanceof KtNullableType nullable ? nullable.getInnerType() : type;
        }

        private boolean functionType(KtFunctionType function, int depth) {
            if (++typesVisited > MAX_REFERENCES || function.getParameters().size() > 8) return false;
            var context = function.getContextParameterList();
            if (context != null) {
                var contextTypes = context.typeReferences();
                // The pinned compiler accepts only the type-only context form on function types.
                if (!context.getContextParameters().isEmpty() || contextTypes.isEmpty() || contextTypes.size() > 8) return false;
                for (var contextType : contextTypes) {
                    if (!type(contextType, depth)) return false;
                }
                effects = true;
            }
            var receiver = function.getReceiverTypeReference();
            if ((function.getReceiver() != null && !type(receiver, depth))
                    || !type(function.getReturnTypeReference(), depth)) return false;
            for (var parameter : function.getParameters()) {
                if (parameter.hasDefaultValue() || parameter.hasValOrVar() || parameter.isVarArg()
                        || !parameter.getAnnotationEntries().isEmpty() || !type(parameter.getTypeReference(), depth)) return false;
            }
            return true;
        }

        private boolean type(KtTypeReference reference, int depth) {
            if (reference == null || depth > 8 || !reference.getAnnotationEntries().isEmpty()) return false;
            var type = typeElement(reference);
            if (type instanceof KtFunctionType function) {
                effects |= reference.hasModifier(KtTokens.SUSPEND_KEYWORD);
                return functionType(function, depth + 1);
            }
            if (!(type instanceof KtUserType user)) return false;
            var segments = new ArrayList<String>();
            for (var part = user; part != null; part = part.getQualifier()) {
                String name = part.getReferencedName();
                var arguments = part.getTypeArguments();
                if (++typesVisited > MAX_REFERENCES || name == null || !SIMPLE_NAME.matcher(name).matches()
                        || segments.size() >= 17 || arguments.size() > 8) return false;
                if (part.getReferenceExpression() == use) {
                    visitedUse = true;
                    if (part == user && part.getQualifier() == null) selectedTypeBinding = ownerTypes.get(name);
                }
                // This is a dependency witness. FIR decides arity, variance, substitution and ambiguity.
                for (var projection : arguments) {
                    if (!projection.getAnnotationEntries().isEmpty()) return false;
                    var argument = projection.getTypeReference();
                    if (projection.getProjectionKind() == KtProjectionKind.STAR) {
                        if (argument != null) return false;
                    } else if (!type(argument, depth + 1)) {
                        return false;
                    }
                }
                segments.add(0, name);
            }
            names.addAll(segments);
            if (segments.size() > 1) qualifiers.add(String.join(".", segments));
            return true;
        }

        private boolean name(KtNameReferenceExpression reference, boolean selector) {
            String value = reference.getReferencedName();
            if (!SIMPLE_NAME.matcher(value).matches()) return false;
            var bound = selector ? null : binding(value);
            if (reference == use) {
                // The compiler creates implicit `it`; it has no authored declaration to open.
                if (bound != null && bound.line() == 0) return false;
                visitedUse = true;
                selectedBinding = bound;
            }
            if (bound != null) return true;
            // An expected callback type can contribute an implicit receiver. Only a
            // known lexical binding may supply an unqualified name in this closure.
            if (authoredLambdaBody && !selector) return false;
            // These owner scopes require a clean compiler result with the complete owner closure.
            if (!selector && owner != null && !inheritance && !initialization && !genericOwner() && !delegated) return false;
            names.add(value);
            return true;
        }

        private boolean receiver(KtExpression receiver) {
            return receiver(receiver, 0);
        }

        private boolean receiver(KtExpression receiver, int depth) {
            if (depth > 6) return false;
            if (receiver instanceof KtThisExpression explicitThis) {
                if (!explicitThisReceiver(explicitThis)) return false;
                receiverChain = true;
                return true;
            }
            if (receiver instanceof KtSuperExpression parent) {
                var qualifier = parent.getSuperTypeQualifier();
                if (!inheritance || !currentOwnerReceiver(parent) || (qualifier != null && !type(qualifier))) return false;
                receiverChain = true;
                return true;
            }
            if (receiver instanceof KtParenthesizedExpression group) return receiver(group.getExpression(), depth + 1);
            if (receiver instanceof KtIfExpression conditional && conditional.getElse() == null) return false;
            if (receiver instanceof KtIfExpression || receiver instanceof KtWhenExpression || receiver instanceof KtTryExpression) {
                // Include every branch and any finally block in the same bounded proof.
                // FIR decides the common receiver type and checks the selected member.
                receiverChain = true;
                return expression(receiver, false, depth + 1);
            }
            if (receiver instanceof KtBinaryExpression binary) {
                if (binary.getOperationToken() == KtTokens.ELVIS) {
                    // Both operands determine the static receiver type. Keep the entire
                    // fallback in the bounded proof and let Kotlin resolve their common type.
                    receiverChain = true;
                    return expression(binary, false, depth + 1);
                }
                if (binaryValueOperator(binary) != null) return expression(binary, false, depth + 1);
                if (predicateOperator(binary.getOperationToken())) {
                    receiverChain = true;
                    return expression(binary, false, depth + 1);
                }
            }
            if (receiver instanceof KtIsExpression) {
                receiverChain = true;
                return expression(receiver, false, depth + 1);
            }
            if (receiver instanceof KtPrefixExpression prefix && prefixOperator(prefix.getOperationToken()) != null) {
                return expression(prefix, false, depth + 1);
            }
            if (receiver instanceof KtUnaryExpression unary && updateOperator(unary.getOperationToken())) {
                receiverChain = true;
                return expression(unary, false, depth + 1);
            }
            if (nonNullAssertion(receiver)) return expression(receiver, false, depth + 1);
            if (receiver instanceof KtBinaryExpressionWithTypeRHS cast) return castReceiver(cast, depth + 1);
            if (receiver instanceof KtArrayAccessExpression access) {
                return receiver(access.getArrayExpression(), depth + 1) && readIndex(access, depth + 1);
            }
            if (receiver instanceof KtCallExpression call) {
                if (!call.getLambdaArguments().isEmpty() || call.getValueArguments().stream()
                        .anyMatch(argument -> argument.getArgumentExpression() instanceof KtLambdaExpression)) return false;
                var callee = call.getCalleeExpression();
                if (!computedCallable(callee) && call.getTypeArguments().isEmpty()) {
                    if (!(callee instanceof KtNameReferenceExpression factory)) return false;
                    var bound = binding(factory.getReferencedName());
                    if (authoredLambdaBody) {
                        // The declaration has already been walked in this callback's lexical scope.
                        if (bound == null || !bound.namedFunction()) return false;
                    } else if (owner != null || delegateValue
                            || (bound == null && !importedReceiver(factory) && !unimportedFactory(factory))) {
                        return false;
                    }
                }
                if (!expression(call, false, depth + 1)) return false;
                receiverChain = true;
                return true;
            }
            if (receiver instanceof KtNameReferenceExpression reference) {
                String name = reference.getReferencedName();
                var bound = binding(name);
                if (bound != null) {
                    // Use the same bounded receiver proof for completion on inferred local bindings.
                    receiverChain |= bound.requiresReceiverProof();
                    return name(reference, false);
                }
                if (authoredLambdaBody || owner != null || delegateValue) return false;
                var property = declaredTopLevelProperty(name);
                if (property != null && property.getDelegateExpression() != null) {
                    delegateOperators(property);
                    receiverChain = true;
                    return delegatedExpression(property.getDelegateExpression(), 0) && name(reference, false);
                }
                if (importedReceiver(reference)) return true;
                if (property == null || !topLevelFactoryReceiver(property, depth)) return false;
                receiverChain = true;
                return name(reference, false);
            }
            if (receiver instanceof KtQualifiedExpression access) {
                var segment = access.getSelectorExpression();
                if (!(segment instanceof KtNameReferenceExpression || segment instanceof KtCallExpression)) return false;
                if (!receiver(access.getReceiverExpression(), depth + 1)) return qualifiedFactory(access, depth + 1);
                if (!expression(segment, true, depth + 1)) return false;
                receiverChain = true;
                return true;
            }
            return false;
        }

        private boolean boundReceiverRoot(KtExpression value, int depth) {
            if (depth > 6) return false;
            if (value instanceof KtNameReferenceExpression local) {
                var localBinding = binding(local.getReferencedName());
                return localBinding != null && !localBinding.namedFunction();
            }
            // Explicit dispatch has a value receiver even when the instance has no local name.
            if (value instanceof KtThisExpression explicitThis) return explicitThisReceiver(explicitThis);
            if (value instanceof KtSuperExpression parent) return inheritance && currentOwnerReceiver(parent);
            // A call through a bound value or an authored local function cannot
            // become a package qualifier. The expression proof still visits its arguments.
            if (value instanceof KtCallExpression call) {
                var callee = call.getCalleeExpression();
                if (computedCallable(callee)) return boundReceiverRoot(callee, depth + 1);
                return callee instanceof KtNameReferenceExpression reference
                        && binding(reference.getReferencedName()) != null;
            }
            if (value instanceof KtParenthesizedExpression group)
                return boundReceiverRoot(group.getExpression(), depth + 1);
            if (value instanceof KtBlockExpression block)
                return boundBranchResult(block, depth + 1);
            // These operators preserve a value root. The receiver walk still proves
            // the cast type, every index argument and the complete get overload set.
            if (nonNullAssertion(value))
                return boundReceiverRoot(((KtPostfixExpression) value).getBaseExpression(), depth + 1);
            if (value instanceof KtBinaryExpressionWithTypeRHS cast)
                return boundReceiverRoot(cast.getLeft(), depth + 1);
            if (value instanceof KtArrayAccessExpression indexed)
                return boundReceiverRoot(indexed.getArrayExpression(), depth + 1);
            // A terminating fallback yields no receiver. The expression walk still
            // verifies the jump target and the dependencies of the whole fallback.
            if (value instanceof KtBinaryExpression binary && binary.getOperationToken() == KtTokens.ELVIS) {
                var fallback = binary.getRight();
                return boundReceiverRoot(binary.getLeft(), depth + 1)
                        && (fallback instanceof KtThrowExpression
                            || fallback instanceof KtReturnExpression returned && returned.getTargetLabel() == null
                                && returned.getReturnedExpression() == null
                            || boundReceiverRoot(fallback, depth + 1));
            }
            // Operator calls resolve on a value operand. The independent expression
            // walk includes their overload families and verifies the other operand.
            if (value instanceof KtBinaryExpression binary && binaryValueOperator(binary) != null)
                return boundReceiverRoot(binary.getLeft(), depth + 1);
            if (value instanceof KtPrefixExpression prefix && prefixOperator(prefix.getOperationToken()) != null)
                return boundReceiverRoot(prefix.getBaseExpression(), depth + 1);
            if (value instanceof KtIfExpression conditional) {
                var then = conditional.getThen();
                var alternate = conditional.getElse();
                boolean thenTerminates = terminatingArm(then);
                boolean alternateTerminates = terminatingArm(alternate);
                // Only value-producing arms determine the receiver. The expression proof
                // still visits every condition and the operands of terminating arms.
                return (!thenTerminates || !alternateTerminates)
                        && (thenTerminates || boundReceiverRoot(then, depth + 1))
                        && (alternateTerminates || boundReceiverRoot(alternate, depth + 1));
            }
            if (value instanceof KtWhenExpression choice) return boundWhenResult(choice, depth + 1);
            if (value instanceof KtTryExpression attempt) {
                var catches = attempt.getCatchClauses();
                var body = attempt.getTryBlock();
                // A terminating try body contributes no value. At least one catch
                // must then produce a receiver; the expression walk still proves the body.
                return catches.size() <= 8
                        && (terminatingArm(body)
                            ? catches.stream().anyMatch(clause -> !terminatingArm(clause.getCatchBody()))
                            : boundBranchResult(body, depth + 1))
                        && catches.stream().allMatch(clause -> boundCatchResult(clause, depth + 1));
            }
            if (!(value instanceof KtQualifiedExpression qualified)) return false;
            var selector = qualified.getSelectorExpression();
            // A call rooted in a bound value cannot become a package qualifier.
            // The expression walk independently checks callback scopes, arguments and overload dependencies.
            if (!(selector instanceof KtNameReferenceExpression || selector instanceof KtCallExpression)) return false;
            return boundReceiverRoot(qualified.getReceiverExpression(), depth + 1);
        }

        private boolean boundWhenResult(KtWhenExpression choice, int depth) {
            var entries = choice.getEntries();
            if (entries.size() > 16 || entries.stream().noneMatch(entry -> entry.isElse())) return false;
            frames.push(new TreeMap<>());
            try {
                var subject = choice.getSubjectVariable();
                return (subject == null || bindReceiverResultLocal(subject))
                        && entries.stream().anyMatch(entry -> !terminatingArm(entry.getExpression()))
                        && entries.stream().allMatch(entry -> terminatingArm(entry.getExpression())
                            || boundReceiverRoot(entry.getExpression(), depth));
            } finally {
                frames.pop();
            }
        }

        private boolean boundCatchResult(KtCatchClause clause, int depth) {
            var body = clause.getCatchBody();
            return terminatingArm(body) || boundBranchResult(body, depth);
        }

        private boolean boundBranchResult(KtExpression body, int depth) {
            if (!(body instanceof KtBlockExpression block)) return false;
            var statements = block.getStatements();
            if (statements.isEmpty() || statements.size() > 16) return false;
            // This pass only identifies the result's lexical value root. The expression
            // walk separately proves each declaration body, type, condition and catch clause.
            frames.push(new TreeMap<>());
            try {
                for (int index = 0; index < statements.size() - 1; ++index) {
                    var statement = statements.get(index);
                    if (statement instanceof KtProperty local) {
                        if (!bindReceiverResultLocal(local)) return false;
                    } else if (statement instanceof KtNamedFunction local) {
                        if (!bindName(local.getNameIdentifier(), false, true)) return false;
                    } else if (statement instanceof KtDestructuringDeclaration declaration) {
                        if (declaration.getInitializer() == null || !destructure(declaration)) return false;
                    } else if (!(statement instanceof KtCallExpression
                            || statement instanceof KtQualifiedExpression qualified
                                && qualified.getSelectorExpression() instanceof KtCallExpression)) {
                        return false;
                    }
                    // Calls introduce no sibling bindings. The expression walk checks their dependencies.
                }
                return boundReceiverRoot(statements.get(statements.size() - 1), depth);
            } finally {
                frames.pop();
            }
        }

        private boolean bindReceiverResultLocal(KtProperty property) {
            return !property.isVar() && property.getInitializer() != null && property.getModifierList() == null
                    && bindName(property.getNameIdentifier());
        }

        private boolean explicitThisReceiver(KtThisExpression receiver) {
            if (topLevelExtensionLabel == null) return currentOwnerReceiver(receiver);
            return !authoredLambdaBody && (receiver.getTargetLabel() == null
                    || topLevelExtensionLabel.equals(receiver.getLabelName()));
        }

        private boolean currentOwnerReceiver(KtExpressionWithLabel receiver) {
            if (authoredLambdaBody || !instanceReceiver) return false;
            if (receiver.getTargetLabel() == null) return true;
            // An explicit label may name only the already-proven author class.
            var label = receiver.getLabelName();
            return owner != null && label != null && label.equals(owner.getName());
        }

        private boolean boundReference(KtCallableReferenceExpression reference) {
            if (!(reference.getCallableReference() instanceof KtNameReferenceExpression target)) return false;
            boolean selected = target == use;
            if (selected && !consumedReference(reference)) return false;
            var receiver = reference.getReceiverExpression();
            var root = receiver;
            for (int depth = 0; depth < 6; ++depth) {
                if (root instanceof KtDotQualifiedExpression access) {
                    if (!(access.getSelectorExpression() instanceof KtNameReferenceExpression)) return false;
                    root = access.getReceiverExpression();
                } else if (selected && root instanceof KtParenthesizedExpression group) {
                    root = group.getExpression();
                } else break;
            }
            if (!(root instanceof KtNameReferenceExpression bound)) return false;
            var owner = binding(bound.getReferencedName());
            if (owner == null || (selected && owner.namedFunction()) || !receiver(receiver) || !name(target, true))
                return false;
            // The receiving call supplies the function type. Its own candidates are part of
            // the enclosing expression walk, together with this receiver and overload family.
            referenceArgument |= selected;
            receiverChain = true;
            return true;
        }

        private static KtExpression groupedReference(KtCallableReferenceExpression reference) {
            KtExpression value = reference;
            for (int depth = 0; depth < 6 && value.getParent() instanceof KtParenthesizedExpression group; ++depth)
                value = group;
            return value;
        }

        private static KtArrayAccessExpression referenceIndexWrite(KtExpression value) {
            return value.getParent() instanceof KtBinaryExpression assignment
                    && assignment.getOperationToken() == KtTokens.EQ && assignment.getRight() == value
                    && assignment.getLeft() instanceof KtArrayAccessExpression access ? access : null;
        }

        private static KtBinaryExpression referenceInfix(KtExpression value) {
            return value.getParent() instanceof KtBinaryExpression call
                    && call.getOperationToken() == KtTokens.IDENTIFIER && call.getRight() == value ? call : null;
        }

        private static boolean consumedReference(KtCallableReferenceExpression reference) {
            var value = groupedReference(reference);
            if (value.getParent() instanceof KtValueArgument argument) {
                return argument.getArgumentExpression() == value && argument.getSpreadElement() == null
                        && argument.getParent() instanceof KtValueArgumentList list
                        && list.getParent() instanceof KtCallExpression call && call.getValueArgumentList() == list;
            }
            if (referenceIndexWrite(value) != null || referenceInfix(value) != null) return true;
            if (value.getParent() instanceof KtBinaryExpression call && call.getRight() == value
                    && symbolicBinaryValueOperator(call.getOperationToken()) != null) return true;
            var access = PsiTreeUtil.getParentOfType(value, KtArrayAccessExpression.class, true, KtFile.class);
            return access != null && access.getIndexExpressions().contains(value);
        }

        private boolean castReceiver(KtBinaryExpressionWithTypeRHS cast, int depth) {
            var operator = cast.getOperationReference().getReferencedNameElementType();
            if ((operator != KtTokens.AS_KEYWORD && operator != KtTokens.AS_SAFE)
                    || !expression(cast.getLeft(), false, depth) || !type(cast.getRight())) return false;
            receiverChain = true;
            return true;
        }

        private boolean readIndex(KtArrayAccessExpression access, int depth) {
            if (!indexOperands(access, depth)) return false;
            // The operator participates in overload selection even when no call is written.
            names.add("get");
            receiverChain = true;
            return true;
        }

        private boolean indexOperands(KtArrayAccessExpression access, int depth) {
            var indices = access.getIndexExpressions();
            if (indices.isEmpty() || indices.size() > 8) return false;
            for (var index : indices) {
                if (!expression(index, false, depth)) return false;
            }
            return true;
        }

        private boolean importedReceiver(KtNameReferenceExpression reference) {
            String name = reference.getReferencedName();
            String match = null;
            for (var directive : file.getImportDirectives()) {
                var qualified = directive.getImportedFqName();
                if (qualified == null || directive.isAllUnder()) continue;
                String visible = directive.getAliasName() == null ? qualified.shortName().asString()
                        : directive.getAliasName();
                if (!name.equals(visible)) continue;
                String path = qualified.asString();
                if (match != null || !IMPORT_PATH.matcher(path).matches()) return false;
                match = path;
            }
            if (match == null || (!chainImports.contains(match) && chainImports.size() >= 8)) return false;
            receiverChain = true;
            chainImports.add(match);
            qualifiers.add(match);
            return name(reference, false);
        }

        private boolean hasExplicitImport(String name) {
            for (var directive : file.getImportDirectives()) {
                var imported = directive.getImportedFqName();
                if (imported == null || directive.isAllUnder()) continue;
                var visible = directive.getAliasName() == null ? imported.shortName().asString() : directive.getAliasName();
                if (name.equals(visible)) return true;
            }
            return false;
        }

        private boolean qualifiedFactory(KtQualifiedExpression access, int depth) {
            if (!(access instanceof KtDotQualifiedExpression) || authoredLambdaBody || owner != null
                    || delegateValue || topLevelExtensionLabel != null || effects || namedLocalScope
                    || !(access.getSelectorExpression() instanceof KtCallExpression call)
                    || !(call.getCalleeExpression() instanceof KtNameReferenceExpression factory)
                    || factory == use || !call.getTypeArguments().isEmpty() || !call.getLambdaArguments().isEmpty()
                    || call.getValueArguments().stream()
                        .anyMatch(argument -> argument.getArgumentExpression() instanceof KtLambdaExpression)) return false;
            // Read identifier tokens from PSI so formatting between dots is not part of the package path.
            var prefix = access.getReceiverExpression();
            String path = factory.getReferencedName();
            int segments = 1;
            while (prefix instanceof KtDotQualifiedExpression part) {
                if (++segments >= 17 || !(part.getSelectorExpression() instanceof KtNameReferenceExpression name)
                        || !SIMPLE_NAME.matcher(name.getText()).matches()) return false;
                path = name.getText() + "." + path;
                prefix = part.getReceiverExpression();
            }
            if (!(prefix instanceof KtNameReferenceExpression root) || !SIMPLE_NAME.matcher(root.getText()).matches())
                return false;
            String rootName = root.getText();
            path = rootName + "." + path;
            if (!IMPORT_PATH.matcher(path).matches() || binding(rootName) != null || hasExplicitImport(rootName)
                    || (!qualifiedFactories.contains(path) && qualifiedFactories.size() >= 8)
                    || !expression(call, true, depth)) return false;
            // The host proves the package prefix is unshadowed and closes over the exact function family.
            qualifiedFactories.add(path);
            qualifiers.add(path);
            receiverChain = true;
            return true;
        }

        private boolean unimportedFactory(KtNameReferenceExpression reference) {
            if (topLevelExtensionLabel != null || effects || namedLocalScope) return false;
            String name = reference.getReferencedName();
            // The imported proof owns explicitly bound names, including ambiguous imports.
            if (!SIMPLE_NAME.matcher(name).matches() || hasExplicitImport(name)) return false;
            int matches = 0;
            for (var declaration : file.getDeclarations()) {
                if (!(declaration instanceof KtNamedDeclaration named) || !name.equals(named.getName())) continue;
                // All matching declarations in the active buffer need written result and argument types.
                // FIR resolves the overload after the host closes over the remaining source candidates.
                if (++matches > 16 || !(declaration instanceof KtNamedFunction factory)
                        || factory.getBodyExpression() == null || factory.getReceiverTypeReference() != null
                        || !factory.getContextReceivers().isEmpty() || !factory.getContextParameters().isEmpty()
                        || !factory.getTypeParameters().isEmpty() || factory.hasModifier(KtTokens.SUSPEND_KEYWORD)
                        || factory.getValueParameters().size() > 16 || !type(factory.getTypeReference())) return false;
                for (var parameter : factory.getValueParameters()) {
                    if (!type(parameter.getTypeReference())) return false;
                }
            }
            if (matches != 0) return true;
            // For a separate file in this package, the host must prove every matching
            // declaration has a written result and fits the compiler source closure.
            String path = file.getPackageFqName().asString() + "." + name;
            if (!IMPORT_PATH.matcher(path).matches()
                    || (!packageFactories.contains(name) && packageFactories.size() >= 8)) return false;
            packageFactories.add(name);
            qualifiers.add(path);
            return true;
        }

        private KtProperty declaredTopLevelProperty(String name) {
            KtProperty match = null;
            for (var declaration : file.getDeclarations()) {
                if (!(declaration instanceof KtProperty property) || !name.equals(property.getName())
                        || property.getReceiverTypeReference() != null || !property.getContextParameters().isEmpty()) continue;
                if (match != null) return null;
                match = property;
            }
            return match;
        }

        private boolean topLevelFactoryReceiver(KtProperty property, int depth) {
            if (property.isVar() || property.getModifierList() != null || property.getGetter() != null
                    || property.getTypeReference() != null) return false;
            var initializer = property.getInitializer();
            var call = initializer;
            while (call instanceof KtParenthesizedExpression group) call = group.getExpression();
            var name = property.getName();
            if (!(call instanceof KtCallExpression) || !activeReceiverFactories.add(name)) return false;
            try {
                return expression(initializer, false, depth + 1);
            } finally {
                activeReceiverFactories.remove(name);
            }
        }

        private static String symbolicBinaryValueOperator(IElementType token) {
            if (token == KtTokens.PLUS) return "plus";
            if (token == KtTokens.MINUS) return "minus";
            if (token == KtTokens.MUL) return "times";
            if (token == KtTokens.DIV) return "div";
            if (token == KtTokens.PERC) return "rem";
            if (token == KtTokens.RANGE) return "rangeTo";
            if (token == KtTokens.RANGE_UNTIL) return "rangeUntil";
            return null;
        }

        private String binaryValueOperator(KtBinaryExpression expression) {
            var token = expression.getOperationToken();
            var symbolic = symbolicBinaryValueOperator(token);
            if (symbolic != null) return symbolic;
            if (token == KtTokens.IDENTIFIER && !authoredLambdaBody) {
                String name = expression.getOperationReference().getText();
                if (SIMPLE_NAME.matcher(name).matches()) return name;
            }
            return null;
        }

        private static boolean predicateOperator(IElementType token) {
            return token == KtTokens.IN_KEYWORD || token == KtTokens.NOT_IN
                    || token == KtTokens.LT || token == KtTokens.LTEQ
                    || token == KtTokens.GT || token == KtTokens.GTEQ
                    || token == KtTokens.ANDAND || token == KtTokens.OROR;
        }

        private static String prefixOperator(IElementType token) {
            if (token == KtTokens.PLUS) return "unaryPlus";
            if (token == KtTokens.MINUS) return "unaryMinus";
            if (token == KtTokens.EXCL) return "not";
            return null;
        }

        private static String compoundOperator(IElementType token) {
            if (token == KtTokens.PLUSEQ) return "plus";
            if (token == KtTokens.MINUSEQ) return "minus";
            if (token == KtTokens.MULTEQ) return "times";
            if (token == KtTokens.DIVEQ) return "div";
            if (token == KtTokens.PERCEQ) return "rem";
            return null;
        }

        private static boolean inferredCallbackInitializer(KtCallExpression call) {
            if (!(call.getParent() instanceof KtDotQualifiedExpression access)
                    || access.getSelectorExpression() != call) return false;
            return access.getParent() instanceof KtProperty property && property.isLocal() && !property.isVar()
                    && property.getModifierList() == null && property.getTypeReference() == null
                    && property.getInitializer() == access;
        }

        private boolean selectedCallbackReceiver(KtCallExpression producer) {
            if (!(producer.getParent() instanceof KtQualifiedExpression qualified)
                    || qualified.getSelectorExpression() != producer) return false;
            KtExpression receiver = qualified;
            for (int depth = 0; depth < 2 && receiver.getParent() instanceof KtParenthesizedExpression group
                    && group.getExpression() == receiver; ++depth) receiver = group;
            return receiver.getParent() instanceof KtQualifiedExpression selection
                    && selection.getReceiverExpression() == receiver
                    && selection.getSelectorExpression() instanceof KtCallExpression selected
                    && selected.getCalleeExpression() == use;
        }

        private boolean explicitCallTypes(KtCallExpression call) {
            var arguments = call.getTypeArguments();
            if (arguments.size() > 8) return false;
            for (var argument : arguments) {
                if (argument.getProjectionKind() != KtProjectionKind.NONE
                        || !argument.getAnnotationEntries().isEmpty()
                        || !type(argument.getTypeReference())) return false;
            }
            return true;
        }

        private boolean authoredLambdaCall(KtCallExpression call, KtNameReferenceExpression callee, int depth,
                                           boolean importedConsumer) {
            var list = call.getValueArgumentList();
            var arguments = list == null ? List.<ValueArgument>of() : list.getArguments();
            var trailing = call.getLambdaArguments();
            if (trailing.size() > 1 || arguments.size() > 16) return false;
            KtLambdaExpression lambda = trailing.isEmpty() ? null : trailing.get(0).getLambdaExpression();
            for (var argument : arguments) {
                var expression = argument.getArgumentExpression();
                if (argument.getSpreadElement() != null || expression == null) return false;
                if (expression instanceof KtLambdaExpression passed) {
                    if (lambda != null) return false;
                    lambda = passed;
                } else if (!expression(expression, false, depth)) {
                    return false;
                }
            }
            if (lambda == null || lambda.getBodyExpression() == null || !name(callee, true)) return false;
            boolean selectedInBody = containsUse(lambda.getBodyExpression(), use);
            if (importedConsumer && !selectedInBody) return false;
            // Written types can provide the selected callback's parameter types. Keep every
            // explicit type in the closure and let clean FIR resolve overloads and substitution.
            if (!call.getTypeArguments().isEmpty()
                    && (authoredLambdaBody || !selectedInBody || !explicitCallTypes(call))) return false;
            // Only prove an untouched callback when its result feeds an inferred local or the selected call.
            if (callee != use && !selectedInBody
                    && (authoredLambdaBody || !(inferredCallbackInitializer(call) || selectedCallbackReceiver(call)))) return false;
            var parameters = lambda.getValueParameters();
            if (parameters.size() > 8) return false;
            boolean inferredIt = parameters.isEmpty() && !lambda.getFunctionLiteral().hasParameterSpecification();
            // A surrounding `it` can also be the winning binding in a zero-argument callback.
            if (inferredIt && binding("it") != null) return false;
            var wasLambdaBody = authoredLambdaBody;
            var previousLambdaLabel = authoredLambdaLabel;
            frames.push(new TreeMap<>());
            authoredLambdaBody = true;
            authoredLambdaLabel = callee.getReferencedName();
            try {
                if (inferredIt) frames.peek().put("it", new Binding(0, false, false, false));
                for (var parameter : parameters) {
                    if (parameter.isVarArg() || parameter.hasDefaultValue() || parameter.hasValOrVar()
                            || !parameter.getAnnotationEntries().isEmpty()) return false;
                    var declared = parameter.getTypeReference();
                    var destructuring = parameter.getDestructuringDeclaration();
                    if (destructuring != null) {
                        // The selected callback uses the expected parameter type and its component operators.
                        if (!selectedInBody || (declared != null && !type(declared)) || !destructure(destructuring)) return false;
                        continue;
                    }
                    var id = parameter.getNameIdentifier();
                    // Keep explicit names even without annotations. FIR resolves their expected types
                    // from the enclosing call, whose overloads and aliases are in the source closure.
                    if (id == null || (declared == null ? !bindName(id) : !bind(id, declared))) return false;
                }
                if (!expression(lambda.getBodyExpression(), false, depth)) return false;
                authoredLambdas.add(lambda);
                return true;
            } finally {
                authoredLambdaBody = wasLambdaBody;
                authoredLambdaLabel = previousLambdaLabel;
                frames.pop();
            }
        }

        private static boolean updateOperator(IElementType token) {
            return token == KtTokens.PLUSPLUS || token == KtTokens.MINUSMINUS;
        }

        private static boolean nonNullAssertion(KtExpression value) {
            return value instanceof KtPostfixExpression assertion && assertion.getOperationToken() == KtTokens.EXCLEXCL;
        }

        private boolean writeTarget(KtExpression value, int depth, boolean indexedUpdate) {
            // Scoped template lookup can prove read dependencies, not interpolation writes.
            if (value == null || PsiTreeUtil.getParentOfType(value, KtBlockStringTemplateEntry.class,
                    true, KtFile.class) != null) return false;
            if (value instanceof KtArrayAccessExpression access) {
                boolean referenceWrite = use.getParent() instanceof KtCallableReferenceExpression reference
                        && reference.getCallableReference() == use
                        && referenceIndexWrite(groupedReference(reference)) == access;
                if (!indexedUpdate && !referenceWrite) return false;
                // An indexed assignment uses set. An update also needs the original get.
                names.add("set");
                receiverChain = true;
                return receiver(access.getArrayExpression(), depth)
                        && (indexedUpdate ? readIndex(access, depth) : indexOperands(access, depth));
            }
            var leaf = value instanceof KtQualifiedExpression qualified ? qualified.getSelectorExpression() : value;
            if (!(leaf instanceof KtNameReferenceExpression reference)) return false;
            if (reference == use) write = true;
            names.add("setValue");
            return expression(value, false, depth);
        }

        private static boolean computedCallable(KtExpression callee) {
            // A qualified call such as panel?.provider() can itself supply the
            // next callee. Its value root is checked by the same receiver proof.
            return callee instanceof KtParenthesizedExpression || callee instanceof KtArrayAccessExpression
                    || callee instanceof KtCallExpression || callee instanceof KtQualifiedExpression
                    || nonNullAssertion(callee);
        }

        private boolean computedInvoke(KtCallExpression call, KtExpression callee, int depth) {
            if (!call.getTypeArguments().isEmpty() || !call.getLambdaArguments().isEmpty()
                    || call.getValueArguments().size() > 16 || !boundReceiverRoot(callee, 0)
                    || !expression(callee, false, depth)) return false;
            for (var argument : call.getValueArguments()) {
                if (argument.getSpreadElement() != null || !expression(argument.getArgumentExpression(), false, depth))
                    return false;
            }
            return true;
        }

        private boolean expression(KtExpression value, boolean selector, int depth) {
            if (value == null || depth > 12 || ++visited > MAX_REFERENCES) return false;
            if (authoredLambdaBody && value instanceof KtUnaryExpression && !nonNullAssertion(value)
                    && !(value instanceof KtPrefixExpression prefix && prefixOperator(prefix.getOperationToken()) != null))
                return false;
            int nested = depth + 1;
            if (value instanceof KtNameReferenceExpression reference) return name(reference, selector);
            if (value instanceof KtConstantExpression) return true;
            if (!selector && value instanceof KtThisExpression) return receiver(value);
            if (value instanceof KtParenthesizedExpression group) return expression(group.getExpression(), false, nested);
            if (!selector && value instanceof KtBlockExpression block) return block(block, nested);
            if (!selector && value instanceof KtForExpression loop) return forLoop(loop, nested);
            if (!selector && value instanceof KtWhileExpressionBase loop) return whileLoop(loop, nested);
            if (!selector && value instanceof KtExpressionWithLabel jump
                    && (jump instanceof KtBreakExpression || jump instanceof KtContinueExpression)) {
                if (jump.getTargetLabel() != null) return false;
                // A callback may jump within its own proven loop, without leaving the lambda.
                if (authoredLambdaBody)
                    return PsiTreeUtil.getParentOfType(jump, KtLoopExpression.class, true,
                            KtLambdaExpression.class, KtNamedFunction.class) != null;
                return PsiTreeUtil.getParentOfType(jump, KtLoopExpression.class, true, KtNamedFunction.class) != null;
            }
            if (!selector && value instanceof KtReturnExpression returned) {
                var result = returned.getReturnedExpression();
                // A named helper creates its own return boundary inside a callback.
                if (authoredLambdaBody && PsiTreeUtil.getParentOfType(returned, KtNamedFunction.class, true,
                        KtLambdaExpression.class) == null)
                    return authoredLambdaLabel.equals(returned.getLabelName())
                            && (result == null || expression(result, false, nested));
                return returned.getTargetLabel() == null
                        && (result == null ? elvisFallback(returned) || branchExit(returned)
                            : expression(result, false, nested));
            }
            if (!selector && value instanceof KtThrowExpression thrown
                    && (elvisFallback(thrown) || branchExit(thrown))) {
                return expression(thrown.getThrownExpression(), false, nested);
            }
            if (!selector && value instanceof KtTryExpression attempt) return tryScope(attempt, nested);
            if (!selector && value instanceof KtWhenExpression choice) return cases(choice, nested);
            if (!selector && value instanceof KtIfExpression conditional) {
                var alternate = conditional.getElse();
                return expression(conditional.getCondition(), false, nested)
                        && expression(conditional.getThen(), false, nested)
                        && (alternate == null || expression(alternate, false, nested));
            }
            if (!selector && value instanceof KtIsExpression checked) {
                return type(checked.getTypeReference()) && expression(checked.getLeftHandSide(), false, nested);
            }
            if (!selector && value instanceof KtBinaryExpressionWithTypeRHS cast) return castReceiver(cast, nested);
            if (!selector && value instanceof KtCallableReferenceExpression reference) return boundReference(reference);
            if (value instanceof KtStringTemplateExpression template) {
                int interpolations = 0;
                for (var entry : template.getEntries()) {
                    var embedded = entry.getExpression();
                    // Keep the bounded legacy lookup's limit when PSI proves the call.
                    if (embedded != null && (++interpolations > MAX_TEMPLATE_INTERPOLATIONS
                            || !expression(embedded, false, nested))) return false;
                }
                return true;
            }
            if (!selector && value instanceof KtArrayAccessExpression access) {
                return receiver(access.getArrayExpression()) && readIndex(access, nested);
            }
            if (value instanceof KtQualifiedExpression qualified) {
                var qualifier = qualified.getReceiverExpression();
                var selected = qualified.getSelectorExpression();
                if (selected instanceof KtCallExpression call && call.getCalleeExpression() == use) {
                    boundValueReceiver = boundReceiverRoot(qualifier, 0);
                }
                return receiver(qualifier) && expression(selected, true, nested);
            }
            if (value instanceof KtCallExpression call) {
                names.add("invoke");
                var calleeExpression = call.getCalleeExpression();
                if (!selector && computedCallable(calleeExpression))
                    return computedInvoke(call, calleeExpression, nested);
                if (!(calleeExpression instanceof KtNameReferenceExpression callee)) return false;
                if (!call.getLambdaArguments().isEmpty() || call.getValueArguments().stream()
                        .anyMatch(argument -> argument.getArgumentExpression() instanceof KtLambdaExpression)) {
                    if (selector) return authoredLambdaCall(call, callee, nested, false);
                    if (delegateValue) return lazyValue(call, callee, nested);
                    // An unqualified consumer needs a unique explicit source import and no local shadow.
                    return owner == null && !authoredLambdaBody && binding(callee.getReferencedName()) == null
                            && importedReceiver(callee) && authoredLambdaCall(call, callee, nested, true);
                }
                if (call.getValueArguments().size() > 16) return false;
                var bound = binding(callee.getReferencedName());
                // A written type can determine the result receiver. Include its source dependencies
                // and leave applicability, overloads and substitution to the clean FIR check.
                if (!call.getTypeArguments().isEmpty()
                        && (authoredLambdaBody || (!selector && bound != null) || !explicitCallTypes(call))) return false;
                boolean receiverFunction = selector && bound != null && bound.receiverFunction();
                if (receiverFunction) names.add(callee.getReferencedName());
                if (!name(callee, selector && !receiverFunction)) return false;
                for (var argument : call.getValueArguments()) {
                    var valueArgument = argument.getArgumentExpression();
                    // FIR applies the original spread to the overloads. Prove its lexical value root
                    // and walk the entire expression before using a qualified call's dependency closure.
                    if (argument.getSpreadElement() != null
                            && (!selector || authoredLambdaBody || !boundReceiverRoot(valueArgument, 0))) return false;
                    if (!expression(valueArgument, false, nested)) return false;
                }
                return true;
            }
            if (!selector && nonNullAssertion(value)) {
                // Kotlin cannot overload !!. Only the authored operand contributes dependencies.
                var assertion = (KtPostfixExpression) value;
                if (!expression(assertion.getBaseExpression(), false, nested)) return false;
                receiverChain = true;
                return true;
            }
            if (!selector && value instanceof KtUnaryExpression unary) {
                var operation = unary.getOperationToken();
                String prefix = unary instanceof KtPrefixExpression ? prefixOperator(operation) : null;
                if (prefix != null) {
                    names.add(prefix);
                    receiverChain = true;
                    return expression(unary.getBaseExpression(), false, nested);
                }
                if (!updateOperator(operation)) return false;
                names.add(operation == KtTokens.PLUSPLUS ? "inc" : "dec");
                names.add("getValue");
                return writeTarget(unary.getBaseExpression(), nested, true);
            }
            if (!selector && value instanceof KtBinaryExpression binary) {
                var token = binary.getOperationToken();
                var operator = compoundOperator(token);
                if (token == KtTokens.EQ || operator != null) {
                    if (authoredLambdaBody) return false;
                    if (operator != null) {
                        names.add(operator);
                        names.add(operator + "Assign");
                        names.add("getValue");
                    }
                    return writeTarget(binary.getLeft(), nested, false) && expression(binary.getRight(), false, nested);
                }
                if (token == KtTokens.IDENTIFIER && use.getParent() instanceof KtCallableReferenceExpression reference
                        && reference.getCallableReference() == use
                        && referenceInfix(groupedReference(reference)) == binary) {
                    // Close the infix receiver and consumer signature before FIR selects the callback.
                    names.add(binary.getOperationReference().getReferencedName());
                    receiverChain = true;
                    return receiver(binary.getLeft(), nested) && expression(binary.getRight(), false, nested);
                }
                var resultOperator = binaryValueOperator(binary);
                if (resultOperator != null) {
                    names.add(resultOperator);
                    receiverChain = true;
                } else if (token == KtTokens.IN_KEYWORD || token == KtTokens.NOT_IN) {
                    names.add("contains");
                    receiverChain = true;
                } else if (token == KtTokens.LT || token == KtTokens.LTEQ
                        || token == KtTokens.GT || token == KtTokens.GTEQ) {
                    names.add("compareTo");
                    receiverChain = true;
                } else if (token == KtTokens.EQEQ || token == KtTokens.EXCLEQ) names.add("equals");
                else if (token != KtTokens.ELVIS && token != KtTokens.ANDAND && token != KtTokens.OROR
                        && token != KtTokens.EQEQEQ && token != KtTokens.EXCLEQEQEQ) return false;
                return expression(binary.getLeft(), false, nested) && expression(binary.getRight(), false, nested);
            }
            return false;
        }
    }
}
