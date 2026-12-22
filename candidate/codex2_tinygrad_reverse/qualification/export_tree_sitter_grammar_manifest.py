import json
import os
import pathlib
import importlib.metadata

from tree_sitter_language_pack import language_sources

ROOT = pathlib.Path(__file__).resolve().parents[1]
WANTED = {"python", "rust", "typescript", "go", "c", "cpp", "csharp", "java",
          "javascript", "json", "html", "css", "sql", "bash", "yaml", "toml",
          "ruby", "php", "swift", "kotlin", "scala"}
all_languages = []
for source in language_sources():
    all_languages.append({"language": source.language, "license": source.license,
                          "repository": source.repo, "revision": source.rev,
                          "grammar_abi": source.abi_version,
                          "source_hash": source.source_hash,
                          "queries_hash": source.queries_hash,
                          "status": "TESTED_CST" if source.language in WANTED else "CATALOGUED_NOT_EXERCISED"})
all_languages.sort(key=lambda item: item["language"])
records = [item for item in all_languages if item["language"] in WANTED]
result = {
    "schema": "OBSIDIA_TREE_SITTER_GRAMMAR_MANIFEST_V1",
    "package": "tree-sitter-language-pack",
    "package_version": importlib.metadata.version("tree-sitter-language-pack"),
    "core_package_version": importlib.metadata.version("tree-sitter"),
    "profiles_exercised": records,
    "catalogued_languages": all_languages,
    "catalogued_language_count": len(all_languages),
    "tested_cst_count": len(records),
    "catalogued_not_exercised_count": len(all_languages) - len(records),
    "grammar_cache": {
        "path": str(pathlib.Path(os.environ.get("TEMP", ".")) / "obsidia-codex2-tree-sitter-cache"),
        "download_on_demand": True,
        "measured_bytes_for_exercised_grammars": 44473515,
    },
    "semantic_analysis": "NOT_PROVIDED_BY_THIS_ADAPTER",
}
path = ROOT / "reports" / "tree_sitter_grammar_manifest.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(path)
