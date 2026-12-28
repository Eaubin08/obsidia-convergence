using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.FlowAnalysis;
using Microsoft.CodeAnalysis.Operations;

static string Digest(string text) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text))).ToLowerInvariant();
static string? Primitive(SyntaxNode node) => node.Kind() switch {
    SyntaxKind.NumericLiteralExpression or SyntaxKind.StringLiteralExpression or SyntaxKind.TrueLiteralExpression or SyntaxKind.FalseLiteralExpression or SyntaxKind.NullLiteralExpression => "VALUE",
    SyntaxKind.IfStatement or SyntaxKind.ConditionalExpression or SyntaxKind.SwitchStatement or SyntaxKind.SwitchExpression => "COND",
    SyntaxKind.ForStatement or SyntaxKind.ForEachStatement or SyntaxKind.WhileStatement or SyntaxKind.DoStatement => "LOOP",
    SyntaxKind.InvocationExpression => "CALL",
    SyntaxKind.ReturnStatement or SyntaxKind.YieldReturnStatement or SyntaxKind.YieldBreakStatement => "RETURN",
    SyntaxKind.SimpleAssignmentExpression or SyntaxKind.AddAssignmentExpression or SyntaxKind.SubtractAssignmentExpression => "WRITE",
    _ => null
};

string? input = Console.ReadLine();
if (input is null) return;
Request? request;
try { request = JsonSerializer.Deserialize<Request>(input,
    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }); }
catch { Console.WriteLine("{\"status\":\"REQUEST_INVALID\"}"); return; }
if (request is null || request.Source is null || request.SourceRef is null || request.Source.Length > 1_000_000) {
    if (request?.Action == "reconstructTokens" && request.Tokens is not null) {
        WriteTokenReconstruction(request.Tokens);
        return;
    }
    Console.WriteLine("{\"status\":\"REQUEST_INVALID\"}"); return;
}
var tree = CSharpSyntaxTree.ParseText(request.Source, new CSharpParseOptions(LanguageVersion.Latest), request.SourceRef);
var root = tree.GetRoot();
var nodes = root.DescendantNodesAndSelf().ToArray();
var ids = new Dictionary<SyntaxNode, string>(ReferenceEqualityComparer.Instance);
for (int i = 0; i < nodes.Length; i++) ids[nodes[i]] = $"cs:{i}";
var references = ((string?)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES") ?? "")
    .Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries)
    .Select(path => MetadataReference.CreateFromFile(path));
var compilation = CSharpCompilation.Create("ObsidiaCandidate", new[] { tree }, references,
    new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));
var model = compilation.GetSemanticModel(tree, ignoreAccessibility: true);
var symbolDefinitions = new Dictionary<ISymbol, string>(SymbolEqualityComparer.Default);
var symbols = new List<SymbolRecord>();
foreach (var node in nodes) {
    ISymbol? symbol = null;
    try { symbol = model.GetDeclaredSymbol(node); } catch { }
    if (symbol is null) continue;
    string nodeId = ids[node];
    symbolDefinitions[symbol] = nodeId;
    string name = symbol.Name;
    string? declaredType = symbol switch {
        ITypeSymbol typeSymbol => typeSymbol.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat),
        IMethodSymbol methodSymbol => methodSymbol.ReturnType.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat),
        IParameterSymbol parameterSymbol => parameterSymbol.Type.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat),
        ILocalSymbol localSymbol => localSymbol.Type.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat),
        IFieldSymbol fieldSymbol => fieldSymbol.Type.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat),
        IPropertySymbol propertySymbol => propertySymbol.Type.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat),
        _ => null
    };
    symbols.Add(new SymbolRecord(symbol.Kind.ToString(), Digest(name), request.IncludeIdentifiers ? name : null,
        declaredType is null ? null : Digest(declaredType), request.IncludeIdentifiers ? declaredType : null,
        Digest(symbol.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat)),
        request.IncludeIdentifiers ? symbol.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat) : null,
        symbol.IsImplicitlyDeclared, nodeId));
}
var outputNodes = new List<NodeRecord>();
var relations = new List<Relation>();
foreach (var (node, index) in nodes.Select((node, index) => (node, index))) {
    var span = node.GetLocation().GetLineSpan().StartLinePosition;
    string? identifier = node switch {
        IdentifierNameSyntax id => id.Identifier.ValueText,
        VariableDeclaratorSyntax variable => variable.Identifier.ValueText,
        MethodDeclarationSyntax method => method.Identifier.ValueText,
        ClassDeclarationSyntax cls => cls.Identifier.ValueText,
        _ => null
    };
    string? typeDisplay = null;
    try { typeDisplay = model.GetTypeInfo(node).Type?.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat); } catch { }
    outputNodes.Add(new NodeRecord(ids[node], index, node.Kind().ToString(), Primitive(node),
        Primitive(node) is null ? "UNMAPPED_SYNTAX_NODE" : "CANDIDATE_AST_ROLE_ONLY",
        identifier is null ? null : Digest(identifier), request.IncludeIdentifiers ? identifier : null,
        typeDisplay is null ? null : Digest(typeDisplay), request.IncludeIdentifiers ? typeDisplay : null,
        node.SpanStart, node.Span.Length, span.Line + 1, span.Character + 1));
    if (node.Parent is not null) {
        int childIndex = node.Parent.ChildNodes().TakeWhile(child => !ReferenceEquals(child, node)).Count();
        relations.Add(new Relation(ids[node.Parent], ids[node], "CSHARP_AST_CHILD", childIndex, false));
    }
    if (node is IdentifierNameSyntax identifierNode) {
        ISymbol? reference = null;
        try { reference = model.GetSymbolInfo(identifierNode).Symbol; } catch { }
        if (reference is not null && symbolDefinitions.TryGetValue(reference, out string? definitionId))
            relations.Add(new Relation(definitionId, ids[node], "CSHARP_SYMBOL_REFERENCE", 0, false));
    }
}
var diagnostics = compilation.GetDiagnostics();
var errorCodes = diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).Select(d => d.Id).Distinct().Order().ToArray();
var tokenRecords = root.DescendantTokens(descendIntoTrivia: false).Select(token => {
    string kind = token.Kind().ToString();
    bool identifier = token.IsKind(SyntaxKind.IdentifierToken);
    bool literal = kind.EndsWith("LiteralToken", StringComparison.Ordinal) || kind == "InterpolatedStringTextToken";
    bool includeText = (!identifier || request.IncludeIdentifiers) && (!literal || request.IncludeLiterals);
    return new TokenRecord(kind, includeText ? token.Text : null, Digest(token.Text),
        identifier, literal, token.SpanStart, token.Span.Length);
}).ToArray();
string status = root.ContainsDiagnostics ? "SYNTAX_TREE_WITH_DIAGNOSTICS"
    : errorCodes.Length > 0 ? "SYNTAX_PARSED_WITH_SEMANTIC_ERRORS" : "SYNTAX_AND_SEMANTIC_DIAGNOSTICS_FREE";
var operationRecords = new List<OperationRecord>();
var operationRelations = new List<OperationRelation>();
var operationIds = new Dictionary<IOperation, string>(ReferenceEqualityComparer.Instance);
bool IsAssignmentTarget(IOperation operation) => operation.Parent switch {
    ISimpleAssignmentOperation assignment => ReferenceEquals(assignment.Target, operation),
    ICompoundAssignmentOperation assignment => ReferenceEquals(assignment.Target, operation),
    IIncrementOrDecrementOperation increment => ReferenceEquals(increment.Target, operation),
    IDeconstructionAssignmentOperation deconstruction => ReferenceEquals(deconstruction.Target, operation),
    _ => false,
};
string? OperationPrimitive(IOperation operation) => operation switch {
    IInvocationOperation => "CALL",
    IReturnOperation => "RETURN",
    ILoopOperation => "LOOP",
    IConditionalOperation or ISwitchOperation => "COND",
    ISimpleAssignmentOperation or ICompoundAssignmentOperation or IIncrementOrDecrementOperation => "WRITE",
    ILocalReferenceOperation or IParameterReferenceOperation or IFieldReferenceOperation or IPropertyReferenceOperation or IArrayElementReferenceOperation
        when !IsAssignmentTarget(operation) => "READ",
    _ => null
};
ISymbol? OperationSymbol(IOperation operation) => operation switch {
    IInvocationOperation invocation => invocation.TargetMethod,
    ILocalReferenceOperation local => local.Local,
    IParameterReferenceOperation parameter => parameter.Parameter,
    IFieldReferenceOperation field => field.Field,
    IPropertyReferenceOperation property => property.Property,
    _ => null
};
void AddOperationTree(IOperation operation, string? parentId = null) {
    if (operationIds.ContainsKey(operation)) return;
    string id = $"op:{operationIds.Count}";
    operationIds.Add(operation, id);
    var typeDisplay = operation.Type?.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat);
    var symbolDisplay = OperationSymbol(operation)?.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat);
    string? constantJson = null;
    string? constantHash = null;
    if (operation.ConstantValue.HasValue) {
        constantJson = JsonSerializer.Serialize(operation.ConstantValue.Value);
        constantHash = Digest(constantJson);
        if (!request.IncludeLiterals) constantJson = null;
    }
    string? primitive = OperationPrimitive(operation);
    operationRecords.Add(new OperationRecord(id, operation.Kind.ToString(), primitive,
        primitive is null ? "UNMAPPED_OPERATION_KIND" : "CANDIDATE_NATIVE_OPERATION_ROLE",
        ids.TryGetValue(operation.Syntax, out string? syntaxId) ? syntaxId : null,
        typeDisplay is null ? null : Digest(typeDisplay), request.IncludeIdentifiers ? typeDisplay : null,
        operation.IsImplicit, constantHash, constantJson,
        symbolDisplay is null ? null : Digest(symbolDisplay), request.IncludeIdentifiers ? symbolDisplay : null));
    if (parentId is not null)
        operationRelations.Add(new OperationRelation(parentId, id, "ROSLYN_OPERATION_CHILD", false));
    foreach (var child in operation.ChildOperations) AddOperationTree(child, id);
}
foreach (var node in nodes) {
    IOperation? operation = null;
    try { operation = model.GetOperation(node); } catch { }
    if (operation is not null && operation.Parent is null) AddOperationTree(operation);
}
var cfgGraphs = new List<ControlFlowGraphRecord>();
var cfgBlocks = new List<BasicBlockRecord>();
var cfgBranches = new List<ControlFlowBranchRecord>();
var dataFlowRecords = new List<DataFlowRecord>();
foreach (var method in nodes.OfType<BaseMethodDeclarationSyntax>()) {
    SyntaxNode? body = (SyntaxNode?)method.Body ?? method.ExpressionBody?.Expression;
    if (body is null) continue;
    var methodId = ids[method];
    try {
        var methodOperation = model.GetOperation(method);
        ControlFlowGraph? cfg = methodOperation switch {
            IMethodBodyOperation methodBody => ControlFlowGraph.Create(methodBody),
            IConstructorBodyOperation constructorBody => ControlFlowGraph.Create(constructorBody),
            _ => model.GetOperation(body) is IBlockOperation block ? ControlFlowGraph.Create(block) : null,
        };
        if (cfg is null) continue;
        string graphId = $"cfg:{cfgGraphs.Count}";
        cfgGraphs.Add(new ControlFlowGraphRecord(graphId, methodId, cfg.Blocks.Length));
        foreach (var block in cfg.Blocks) {
            cfgBlocks.Add(new BasicBlockRecord(graphId, block.Ordinal, block.Kind.ToString(), block.IsReachable,
                block.Operations.Length, block.BranchValue?.Kind.ToString(), block.ConditionKind.ToString()));
            foreach (var branch in new[] { block.FallThroughSuccessor, block.ConditionalSuccessor }) {
                if (branch?.Destination is { } destination)
                    cfgBranches.Add(new ControlFlowBranchRecord(graphId, block.Ordinal,
                        destination.Ordinal, branch.Semantics.ToString(), block.ConditionKind.ToString(), false));
            }
        }
    } catch (ArgumentException) { }
      catch (InvalidOperationException) { }
    try {
        var dataFlow = model.AnalyzeDataFlow(body);
        if (dataFlow.Succeeded) {
            string HashSymbols(IEnumerable<ISymbol> values) => string.Join(",", values.Select(symbol => Digest(symbol.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat))).Order());
            string? Names(IEnumerable<ISymbol> values) => request.IncludeIdentifiers
                ? string.Join(",", values.Select(symbol => symbol.ToDisplayString(SymbolDisplayFormat.FullyQualifiedFormat)).Order()) : null;
            dataFlowRecords.Add(new DataFlowRecord(methodId, dataFlow.DataFlowsIn.Count(), HashSymbols(dataFlow.DataFlowsIn), Names(dataFlow.DataFlowsIn),
                dataFlow.DataFlowsOut.Count(), HashSymbols(dataFlow.DataFlowsOut), Names(dataFlow.DataFlowsOut),
                dataFlow.ReadInside.Count(), HashSymbols(dataFlow.ReadInside), Names(dataFlow.ReadInside),
                dataFlow.WrittenInside.Count(), HashSymbols(dataFlow.WrittenInside), Names(dataFlow.WrittenInside)));
        }
    } catch (ArgumentException) { }
      catch (InvalidOperationException) { }
}
var result = new {
    schema = "OBSIDIA_CSHARP_ROSLYN_STAGES_CANDIDATE_V1",
    status,
    source_ref = request.SourceRef, source_sha256 = Digest(request.Source),
    compiler_language_version = (tree.Options as CSharpParseOptions)?.LanguageVersion.ToString(),
    stages = new[] { "SYNTAX_TREE", "SEMANTIC_MODEL", "SYMBOLS", "TYPE_INFO", "LEXICAL_TOKENS",
        "OPERATIONS", "CONTROL_FLOW_GRAPH", "DATA_FLOW_ANALYSIS" },
    nodes = outputNodes, relations, symbols, tokens = tokenRecords,
    operations = operationRecords, operation_relations = operationRelations,
    control_flow_graphs = cfgGraphs, basic_blocks = cfgBlocks,
    control_flow_branches = cfgBranches, data_flow = dataFlowRecords,
    tokens_reconstruction_ready = tokenRecords.All(token => token.Text is not null),
    error_diagnostic_codes = errorCodes,
    source_executed = false, compilation_emitted = false,
    information_loss = new[] { "Comments and formatting are not reconstructed.", "Identifier names and literal lexemes are independently redacted unless requested.", "Symbol displays and type names obey the identifier-redaction policy.", "Compilation diagnostics are reported by code; no assembly is emitted or executed." },
    ir_alphabet = new[] { "VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP", "CALL", "RETURN", "EVENT", "TIME", "ERROR" },
    authority = new { decision_authority = "KX108_ONLY", allowed_to_decide = false, allowed_to_act = false, execution_authorized = false }
};
Console.WriteLine(JsonSerializer.Serialize(result,
    new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase }));

static void WriteTokenReconstruction(TokenRecord[] tokens) {
    if (tokens.Any(token => token.Text is null)) {
        Console.WriteLine("{\"status\":\"REFUSE_INFORMATION_REDACTED\",\"source_executed\":false}");
        return;
    }
    string candidate = string.Join(" ", tokens.Select(token => token.Text));
    var root = SyntaxFactory.ParseCompilationUnit(candidate,
        options: new CSharpParseOptions(LanguageVersion.Latest));
    var rebuiltTokens = root.DescendantTokens(descendIntoTrivia: false).Where(token => !token.IsMissing).ToArray();
    bool kindsMatch = rebuiltTokens.Length == tokens.Length && rebuiltTokens.Select(token => token.Kind().ToString())
        .SequenceEqual(tokens.Select(token => token.Kind), StringComparer.Ordinal);
    bool syntaxClean = !root.ContainsDiagnostics;
    Console.WriteLine(JsonSerializer.Serialize(new {
        status = kindsMatch && syntaxClean ? "EXPORTED_TOKEN_SYNTAX_RECONSTRUCTION_PASS" : "HOLD",
        rendered_source = candidate, token_count = tokens.Length,
        token_kinds_match = kindsMatch, syntax_diagnostics_free = syntaxClean,
        source_reused = false, source_executed = false,
        authority = "KX108_ONLY", allowed_to_act = false, allowed_to_decide = false
    }, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase }));
}

record Request(string? Source, string? SourceRef, bool IncludeIdentifiers = false,
    bool IncludeLiterals = false, string? Action = null, TokenRecord[]? Tokens = null);
record NodeRecord(string NodeId, int Sequence, string SyntaxKind, string? CandidateIrPrimitive,
    string MappingStatus, string? IdentifierSha256, string? Identifier,
    string? TypeDisplaySha256, string? TypeDisplay,
    int Start, int Length, int Line, int Column);
record Relation(string FromNode, string ToNode, string RelationKind, int ChildIndex, bool Causal);
record SymbolRecord(string SymbolKind, string NameSha256, string? Name,
    string? DeclaredTypeSha256, string? DeclaredType, string SymbolDisplaySha256,
    string? SymbolDisplay, bool IsImplicitlyDeclared, string DeclaringNodeId);
record TokenRecord(string Kind, string? Text, string TextSha256, bool IsIdentifier,
    bool IsLiteral, int Start, int Length);
record OperationRecord(string OperationId, string OperationKind, string? CandidateIrPrimitive,
    string MappingStatus, string? SyntaxNodeId, string? TypeSha256, string? TypeDisplay,
    bool IsImplicit, string? ConstantValueSha256, string? ConstantValue,
    string? SymbolDisplaySha256, string? SymbolDisplay);
record OperationRelation(string FromOperation, string ToOperation, string RelationKind, bool Causal);
record ControlFlowGraphRecord(string GraphId, string MethodNodeId, int BasicBlockCount);
record BasicBlockRecord(string GraphId, int Ordinal, string Kind, bool IsReachable,
    int OperationCount, string? BranchValueKind, string ConditionKind);
record ControlFlowBranchRecord(string GraphId, int FromBlock, int ToBlock, string Semantics,
    string ConditionKind, bool Causal);
record DataFlowRecord(string MethodNodeId, int DataFlowsInCount, string DataFlowsInHash, string? DataFlowsIn,
    int DataFlowsOutCount, string DataFlowsOutHash, string? DataFlowsOut,
    int ReadInsideCount, string ReadInsideHash, string? ReadInside,
    int WrittenInsideCount, string WrittenInsideHash, string? WrittenInside);
