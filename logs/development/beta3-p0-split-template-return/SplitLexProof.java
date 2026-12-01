import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

class SplitLexProof {
    public static void main(String[] args) throws Exception {
        var proofType = Class.forName("godot.tools.ContinuationDebugRegistrar$SplitOperators");
        var read = proofType.getDeclaredMethod("read", List.class);
        read.setAccessible(true);
        var access = proofType.getDeclaredMethod("operatorOperands");
        access.setAccessible(true);
        var operators = read.invoke(null, Files.readAllLines(Path.of(args[0])));
        var entries = (Map<?, ?>) access.invoke(operators);
        for (var entry : entries.entrySet()) {
            if (entry.getKey().toString().contains("line=10410")) System.out.println(entry);
        }
    }
}
