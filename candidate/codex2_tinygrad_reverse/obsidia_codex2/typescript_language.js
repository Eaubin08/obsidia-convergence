"use strict";
// Read-only TypeScript Compiler API analysis; it never emits or executes code.
const ts = require("typescript");
const crypto = require("crypto");
const hash = (s) => crypto.createHash("sha256").update(String(s), "utf8").digest("hex");
let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", c => input += c);
process.stdin.on("end", () => {
  try {
    const request = JSON.parse(input);
    const source = request.source;
    const fileName = request.file_name || "candidate.ts";
    const includeIdentifiers = request.include_identifiers === true;
    const includeTypeText = request.include_type_text === true;
    if (request.action === "reconstructRecords") {
      const records = request.nodes;
      if (!Array.isArray(records) || records.length > 200000) throw new Error("TYPESCRIPT_RECORDS_INVALID");
      const byId = new Map(records.map(node => [node.node_id, node]));
      const children = new Map();
      for (const edge of request.relations || []) {
        if (edge.relation === "TYPESCRIPT_AST_CHILD") {
          if (!byId.has(edge.from_node) || !byId.has(edge.to_node)) throw new Error("TYPESCRIPT_REFERENCE_INVALID");
          if (!children.has(edge.from_node)) children.set(edge.from_node, []);
          children.get(edge.from_node).push([edge.child_index, edge.to_node]);
        }
      }
      for (const list of children.values()) list.sort((a,b)=>a[0]-b[0]);
      const build = (id, active = new Set()) => {
        if (!byId.has(id) || active.has(id)) throw new Error("TYPESCRIPT_CYCLE_OR_UNKNOWN_NODE");
        const node = byId.get(id), kind = node.syntax_kind, kids = (children.get(id) || []).map(x=>x[1]);
        const next = new Set(active); next.add(id);
        if (kind === "Identifier") {
          if (typeof node.identifier !== "string") throw new Error("TYPESCRIPT_RECONSTRUCTION_IDENTIFIER_REDACTED");
          return ts.factory.createIdentifier(node.identifier);
        }
        if (kind === "NumericLiteral") {
          if (typeof node.literal_text !== "string") throw new Error("TYPESCRIPT_RECONSTRUCTION_LITERAL_REDACTED");
          return ts.factory.createNumericLiteral(node.literal_text);
        }
        if (kind === "StringLiteral") {
          if (typeof node.literal_text !== "string") throw new Error("TYPESCRIPT_RECONSTRUCTION_LITERAL_REDACTED");
          return ts.factory.createStringLiteral(node.literal_text);
        }
        if (kind === "BinaryExpression" && kids.length === 3) {
          const operator = byId.get(kids[1]).syntax_kind;
          const tokens = { PlusToken: ts.SyntaxKind.PlusToken, MinusToken: ts.SyntaxKind.MinusToken,
            AsteriskToken: ts.SyntaxKind.AsteriskToken, EqualsEqualsEqualsToken: ts.SyntaxKind.EqualsEqualsEqualsToken,
            LessThanToken: ts.SyntaxKind.LessThanToken, GreaterThanToken: ts.SyntaxKind.GreaterThanToken };
          if (!tokens[operator]) throw new Error("TYPESCRIPT_OPERATOR_UNSUPPORTED:" + operator);
          return ts.factory.createBinaryExpression(build(kids[0], next), tokens[operator], build(kids[2], next));
        }
        throw new Error("TYPESCRIPT_NODE_KIND_UNSUPPORTED:" + kind);
      };
      try {
        const expression = build(request.root_node_id);
        const statement = ts.factory.createExpressionStatement(expression);
        const file = ts.factory.createSourceFile([statement], ts.factory.createToken(ts.SyntaxKind.EndOfFileToken), ts.NodeFlags.None);
        const output = ts.createPrinter({ newLine: ts.NewLineKind.LineFeed }).printFile(file);
        const reparsed = ts.createSourceFile("reverse.ts", output, ts.ScriptTarget.Latest, true);
        const kinds = node => [ts.SyntaxKind[node.kind], ...node.getChildren(reparsed).flatMap(kinds)];
        process.stdout.write(JSON.stringify({ status: "EXPORTED_RECORD_AST_RECONSTRUCTION_CANDIDATE",
          output, output_sha256: hash(output), reparsed_syntax_diagnostics: reparsed.parseDiagnostics.length,
          reconstructed_kinds: kinds(reparsed), source_reused: false,
          semantic_equivalence: "NOT_CLAIMED", decision_authority: "KX108_ONLY",
          allowed_to_decide: false, allowed_to_act: false }));
      } catch (e) {
        process.stdout.write(JSON.stringify({ status: "REFUSE_RECONSTRUCTION", reason: String(e.message || e),
          source_reused: false, allowed_to_decide: false, allowed_to_act: false }));
      }
      return;
    }
    if (typeof source !== "string" || Buffer.byteLength(source, "utf8") > 2000000)
      throw new Error("TYPESCRIPT_SOURCE_INVALID_OR_TOO_LARGE");
    const options = { noEmit: true, strict: true, target: ts.ScriptTarget.ES2022,
      module: ts.ModuleKind.CommonJS, skipLibCheck: true };
    const host = ts.createCompilerHost(options);
    const originalGetSourceFile = host.getSourceFile.bind(host);
    host.getSourceFile = (name, languageVersion, onError, shouldCreateNewSourceFile) =>
      name === fileName ? ts.createSourceFile(name, source, languageVersion, true) :
        originalGetSourceFile(name, languageVersion, onError, shouldCreateNewSourceFile);
    const originalFileExists = host.fileExists.bind(host);
    const originalReadFile = host.readFile.bind(host);
    host.fileExists = name => name === fileName || originalFileExists(name);
    host.readFile = name => name === fileName ? source : originalReadFile(name);
    const program = ts.createProgram([fileName], options, host);
    const sf = program.getSourceFile(fileName);
    const checker = program.getTypeChecker();
    const nodes = [], relations = [], symbols = new Map(), nodeIds = new Map(), symbolUses = [];
    const stack = [{ node: sf, parent: null, index: null }];
    while (stack.length) {
      const { node, parent, index } = stack.pop();
      const nodeId = `tsc:${nodes.length}`;
      nodeIds.set(node, nodeId);
      const kind = ts.isNumericLiteral(node) ? "NumericLiteral" :
        ts.isStringLiteral(node) ? "StringLiteral" :
        ts.SyntaxKind[node.kind] || `SyntaxKind(${node.kind})`;
      const record = { node_id: nodeId, sequence: nodes.length, syntax_kind: kind,
        start: node.getStart(sf, false), end: node.end, child_count: node.getChildCount(sf),
        identifier: ts.isIdentifier(node) && includeIdentifiers ? node.text : null,
        identifier_sha256: ts.isIdentifier(node) ? hash(node.text) : null,
        literal_text: (ts.isNumericLiteral(node) || ts.isStringLiteral(node)) && request.include_literals === true ? node.text : null,
        child_node_ids: [],
        has_parse_diagnostics: false, symbol_name: null, symbol_name_sha256: null,
        type_text: null, type_sha256: null, symbol_target: null };
      if (ts.isIdentifier(node)) {
        const sym = checker.getSymbolAtLocation(node);
        if (sym) {
          if (!symbols.has(sym)) symbols.set(sym, `sym:${symbols.size}`);
          const symbolId = symbols.get(sym);
          record.symbol_target = symbolId;
          symbolUses.push({ node, node_id: nodeId, sym, symbol_id: symbolId });
          record.symbol_name = includeIdentifiers ? sym.getName() : null;
          record.symbol_name_sha256 = hash(sym.getName());
          const type = checker.getTypeAtLocation(node);
          const typeText = checker.typeToString(type, node, ts.TypeFormatFlags.NoTruncation);
          record.type_text = includeTypeText ? typeText : null;
          record.type_sha256 = hash(typeText);
        }
      }
      nodes.push(record);
      if (parent) relations.push({ from_node: parent, to_node: nodeId,
        relation: "TYPESCRIPT_AST_CHILD", child_index: index, causal: false });
      const children = node.getChildren(sf);
      for (let i = children.length - 1; i >= 0; i--) stack.push({ node: children[i], parent: nodeId, index: i });
    }
    for (const [node, nodeId] of nodeIds) {
      nodes[Number(nodeId.split(":")[1])].child_node_ids = node.getChildren(sf).map(child => nodeIds.get(child));
    }
    const symbolRecords = Array.from(symbols, ([sym, symbol_id]) => {
      const declarations = (sym.declarations || []).map(decl => nodeIds.get(decl)).filter(Boolean);
      const references = symbolUses.filter(use => use.sym === sym).map(use => use.node_id);
      for (const use of symbolUses.filter(use => use.sym === sym && !declarations.includes(use.node_id))) {
        for (const declaration of declarations) relations.push({ from_node: declaration,
          to_node: use.node_id, relation: "TYPESCRIPT_SYMBOL_REFERENCE", native_symbol_identity: true,
          causal: false });
      }
      return { symbol_id, symbol_kind: sym.flags, name_sha256: hash(sym.getName()),
        declaration_node_ids: declarations, reference_node_ids: references };
    });
    const syntactic = program.getSyntacticDiagnostics(sf);
    const semantic = program.getSemanticDiagnostics(sf);
    const diag = list => list.map(d => ({ code: d.code, category: ts.DiagnosticCategory[d.category],
      start: d.start == null ? null : d.start, length: d.length == null ? null : d.length,
      message_sha256: hash(ts.flattenDiagnosticMessageText(d.messageText, "\n")) }));
    const printer = ts.createPrinter({ newLine: ts.NewLineKind.LineFeed });
    const printed = printer.printFile(sf);
    process.stdout.write(JSON.stringify({ schema: "OBSIDIA_TYPESCRIPT_COMPILER_API_CANDIDATE_V1",
      typescript_version: ts.version, status: "AST_AND_TYPECHECKER_ANALYZED",
      source_sha256: hash(source), source_ref: request.source_ref || "typescript:unspecified",
      node_count: nodes.length, relation_count: relations.length, nodes, relations,
      symbols: symbolRecords,
      syntactic_diagnostics: diag(syntactic), semantic_diagnostics: diag(semantic),
      syntax_valid: syntactic.length === 0, semantic_diagnostics_present: semantic.length > 0,
      printer_output: includeIdentifiers && request.include_literals === true ? printed : null,
      printer_output_sha256: hash(printed),
      printer_mode: "NATIVE_TYPESCRIPT_PRINTER_FROM_CURRENT_AST_NOT_RECORD_RECONSTRUCTION; output withheld unless identifiers and literals are opted in",
      semantic_analysis: "TYPESCRIPT_TYPECHECKER", control_flow_graph: "NOT_EXPORTED_BY_PUBLIC_COMPILER_API",
      identifiers_included: includeIdentifiers, type_text_included: includeTypeText,
      decision_authority: "KX108_ONLY", allowed_to_decide: false, allowed_to_act: false
    }));
  } catch (e) {
    process.stdout.write(JSON.stringify({ error: String(e && e.message || e) }));
    process.exitCode = 2;
  }
});
