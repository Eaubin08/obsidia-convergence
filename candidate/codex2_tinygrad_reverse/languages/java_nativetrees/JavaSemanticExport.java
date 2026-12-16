import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.lang.model.element.Element;
import javax.lang.model.type.TypeMirror;
import javax.tools.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;

/** Read-only javac parse/analyze exporter. It never generates or executes target classes. */
public final class JavaSemanticExport {
  static String sha(String value) throws Exception {
    byte[] b=MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8));
    StringBuilder s=new StringBuilder(); for(byte x:b) s.append(String.format("%02x",x)); return s.toString();
  }
  static String esc(String s) {
    if(s==null)return "null"; StringBuilder o=new StringBuilder("\"");
    for(char c:s.toCharArray()) { switch(c) {
      case '"':o.append("\\\"");break; case '\\':o.append("\\\\");break;
      case '\n':o.append("\\n");break; case '\r':o.append("\\r");break; case '\t':o.append("\\t");break;
      default: if(c<32)o.append(String.format("\\u%04x",(int)c));else o.append(c);
    }} return o.append('"').toString();
  }
  static class Node {
    String id,kind,symbol,elementKind,typeHash,typeText,identifier,candidate;
    long start,end;
    Node(int i,Tree t,long a,long b) { id="java:"+i;kind=t.getKind().name();start=a;end=b; }
    String json() {
      return "{\"node_id\":"+esc(id)+",\"sequence\":"+id.substring(5)+",\"kind\":"+esc(kind)+
       ",\"start\":"+start+",\"end\":"+end+",\"element_kind\":"+esc(elementKind)+
       ",\"symbol_id\":"+esc(symbol)+",\"type_sha256\":"+esc(typeHash)+
       ",\"type_name\":"+esc(typeText)+",\"identifier\":"+esc(identifier)+
       ",\"operation_candidate\":"+esc(candidate)+"}";
    }
  }
  public static void main(String[] args) throws Exception {
    if(args.length<1)throw new IllegalArgumentException("SOURCE_PATH_REQUIRED");
    Path file=Paths.get(args[0]); boolean names=args.length>1&&Boolean.parseBoolean(args[1]);
    JavaCompiler compiler=ToolProvider.getSystemJavaCompiler();
    if(compiler==null)throw new IllegalStateException("JDK_COMPILER_UNAVAILABLE");
    DiagnosticCollector<JavaFileObject> diagnostics=new DiagnosticCollector<>();
    List<Node> nodes=new ArrayList<>(); List<int[]> astEdges=new ArrayList<>();
    Map<String,Integer> declarations=new LinkedHashMap<>(); List<String[]> pendingUses=new ArrayList<>();
    try(StandardJavaFileManager fm=compiler.getStandardFileManager(diagnostics,Locale.ROOT,StandardCharsets.UTF_8)) {
      Iterable<? extends JavaFileObject> units=fm.getJavaFileObjects(file.toFile());
      JavacTask task=(JavacTask)compiler.getTask(null,fm,diagnostics,
        List.of("-proc:none","-Xlint:none","-implicit:none","-source","17","-target","17"),null,units);
      List<CompilationUnitTree> parsed=new ArrayList<>(); for(CompilationUnitTree u:task.parse())parsed.add(u);
      Trees trees=Trees.instance(task); try{task.analyze();}catch(Exception ignored){}
      for(CompilationUnitTree unit:parsed) {
        SourcePositions pos=trees.getSourcePositions();
        new TreePathScanner<Void,Void>() {
          Deque<Integer> parents=new ArrayDeque<>(); Deque<Integer> childCounts=new ArrayDeque<>();
          @Override public Void scan(Tree tree,Void p) {
            if(tree==null)return null;
            long sourceStart=pos.getStartPosition(unit,tree), sourceEnd=pos.getEndPosition(unit,tree);
            // javac may inject an implicit constructor/super() while analyze()
            // runs. Those nodes have no valid source span and are not part of
            // the caller's syntax. Do not export them as source operations.
            if(sourceStart<0 || sourceEnd<sourceStart)return null;
            int parent=parents.isEmpty()?-1:parents.peek();
            int child=-1;
            if(!childCounts.isEmpty()){child=childCounts.pop();childCounts.push(child+1);}
            int idx=nodes.size(); Node n=new Node(idx,tree,sourceStart,sourceEnd);nodes.add(n);
            if(parent>=0)astEdges.add(new int[]{parent,idx,child});
            TreePath current=getCurrentPath()==null?new TreePath(unit):new TreePath(getCurrentPath(),tree);
            try {
              Element e=trees.getElement(current);
              if(e!=null) {
                n.elementKind=e.getKind().name();
                n.symbol=sha(e.getKind().name()+"|"+e.toString()+"|"+(e.getEnclosingElement()==null?"":e.getEnclosingElement().toString()));
                if(tree instanceof ClassTree||tree instanceof MethodTree||tree instanceof VariableTree||tree instanceof TypeParameterTree)
                  declarations.putIfAbsent(n.symbol,idx);
                else pendingUses.add(new String[]{n.symbol,n.id});
              }
              TypeMirror tm=trees.getTypeMirror(current);
              if(tm!=null){n.typeHash=sha(tm.toString());if(names)n.typeText=tm.toString();}
            } catch(Exception ignored) {}
            if(tree instanceof IdentifierTree&&names)n.identifier=((IdentifierTree)tree).getName().toString();
            if(tree instanceof MethodInvocationTree)n.candidate="CALL";
            else if(tree instanceof ReturnTree)n.candidate="RETURN";
            else if(tree instanceof IfTree||tree instanceof ConditionalExpressionTree||tree instanceof SwitchTree)n.candidate="COND";
            else if(tree instanceof WhileLoopTree||tree instanceof DoWhileLoopTree||tree instanceof ForLoopTree||tree instanceof EnhancedForLoopTree)n.candidate="LOOP";
            else if(tree instanceof AssignmentTree)n.candidate="WRITE_CANDIDATE";
            else if(tree instanceof CompoundAssignmentTree)n.candidate="READ_WRITE_CANDIDATE";
            else if(tree instanceof UnaryTree&&(tree.getKind()==Tree.Kind.PREFIX_INCREMENT||tree.getKind()==Tree.Kind.PREFIX_DECREMENT||tree.getKind()==Tree.Kind.POSTFIX_INCREMENT||tree.getKind()==Tree.Kind.POSTFIX_DECREMENT))n.candidate="READ_WRITE_CANDIDATE";
            parents.push(idx);childCounts.push(0);Void result=super.scan(tree,p);parents.pop();childCounts.pop();
            return result;
          }
        }.scan(unit,null);
      }
      List<String> relations=new ArrayList<>();
      for(int[] e:astEdges)relations.add("{\"from_node\":\"java:"+e[0]+"\",\"to_node\":\"java:"+e[1]+"\",\"relation\":\"JAVA_AST_CHILD\",\"child_index\":"+e[2]+"}");
      for(String[] u:pendingUses){Integer d=declarations.get(u[0]);if(d!=null&&!u[1].equals("java:"+d))relations.add("{\"from_node\":\"java:"+d+"\",\"to_node\":"+esc(u[1])+",\"relation\":\"JAVA_SYMBOL_REFERENCE\"}");}
      StringBuilder ns=new StringBuilder("[");for(int i=0;i<nodes.size();i++){if(i>0)ns.append(',');ns.append(nodes.get(i).json());}ns.append(']');
      StringBuilder rs=new StringBuilder("[");for(int i=0;i<relations.size();i++){if(i>0)rs.append(',');rs.append(relations.get(i));}rs.append(']');
      StringBuilder ds=new StringBuilder("[");int di=0;
      for(Diagnostic<? extends JavaFileObject>d:diagnostics.getDiagnostics()){
        if(di++>0)ds.append(',');ds.append("{\"kind\":").append(esc(d.getKind().name())).append(",\"code\":").append(esc(d.getCode()))
         .append(",\"start\":").append(d.getStartPosition()).append(",\"message_sha256\":").append(esc(sha(d.getMessage(Locale.ROOT)))).append('}');
      }ds.append(']');
      long errors=diagnostics.getDiagnostics().stream().filter(d->d.getKind()==Diagnostic.Kind.ERROR).count();
      System.out.print("{\"schema\":\"OBSIDIA_JAVAC_TREE_API_CANDIDATE_V1\",\"status\":\"ANALYZED\",\"jdk\":"+esc(System.getProperty("java.version"))+
       ",\"source_sha256\":"+esc(sha(Files.readString(file)))+",\"node_count\":"+nodes.size()+",\"relation_count\":"+relations.size()+
       ",\"diagnostics\":"+ds+",\"error_count\":"+errors+",\"nodes\":"+ns+",\"relations\":"+rs+
       ",\"identifier_text_included\":"+names+",\"target_code_generated\":false,\"target_code_executed\":false"+
       ",\"type_and_symbol_status\":\"JAVAC_ANALYZE_CANDIDATE_HASHED\",\"decision_authority\":\"KX108_ONLY\",\"allowed_to_decide\":false,\"allowed_to_act\":false}");
    }
  }
}
