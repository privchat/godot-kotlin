import java.util.stream.Collectors;
import org.jetbrains.kotlin.cli.FrontendConfigurationKeysKt;
import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles;
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment;
import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.compiler.plugin.CompilerPluginRegistrar;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.psi.KtFunctionType;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtPsiFactory;

public final class InspectContextSyntax {
    public static void main(String[] args) {
        var disposable = Disposer.newDisposable();
        try {
            var configuration = new CompilerConfiguration();
            FrontendConfigurationKeysKt.setExtensionsStorage(configuration, new CompilerPluginRegistrar.ExtensionStorage());
            var env = KotlinCoreEnvironment.createForProduction(disposable, configuration,
                    EnvironmentConfigFiles.NATIVE_CONFIG_FILES);
            var syntax = new KtPsiFactory(env.getProject()).createFile("buffer.kt", """
                context(_: Env, named: Env)
                fun inspect(step: context(Env, Other) (Int) -> Int): Int = 0
                """);
            var function = (KtNamedFunction) syntax.getDeclarations().get(0);
            System.out.println("declaration context receivers=" + function.getContextReceivers().size());
            for (var parameter : function.getContextParameters()) {
                System.out.println("parameter name="+parameter.getName()+" actual_id="+parameter.getNameIdentifier().getText()
                    +" context="+parameter.isContextParameter());
            }
            var annotation = (KtFunctionType) function.getValueParameters().get(0).getTypeReference().getTypeElement();
            var context = annotation.getContextParameterList();
            System.out.println("function list=" + context.getClass().getSimpleName() + " named=" + context.getContextParameters().size()
                + " types=" + context.typeReferences().stream().map(ref -> ref.getText()).collect(Collectors.joining(",")));
        } finally { Disposer.dispose(disposable); }
    }
}
