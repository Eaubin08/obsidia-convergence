from pathlib import Path
import ast, tempfile, subprocess

EXPECTED_WT = "kx108_zero_vote_guard_fix"
assert Path.cwd().name == EXPECTED_WT, f"WRONG_WORKTREE:{Path.cwd()}"
branch = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True, check=True).stdout.strip()
assert branch == "fix/kx108-zero-vote-guard-v1", f"WRONG_BRANCH:{branch}"

TICKET = Path('periphery/world_calls/sovereign_ticket.py')
STORE = Path('periphery/world_calls/ticket_store.py')
APPLY = Path('sigma/tooling/governed_bounded_apply.py')

helper = '''

def _assert_pre_action_binding(
    record: dict, *, action_id: str, input_hash: str, action_hash: str,
    action_payload: Any, target_worktree: Any, base_sha: str, approved_scope: Any,
    execution_dir: Any, pre_execution_context_dir: Any,
    repo_root: Any = None, derived_authority_context: Any = None,
) -> None:
    """Fail-closed K1 binding: one canonical PRE child to one exact WRITE payload.

    Only FILESYSTEM_FILE / UPDATE_TARGET_FROM_SOURCE, one target, is supported.
    Unknown representations are not converted into implied authorization.
    """
    from pathlib import PurePosixPath
    from scripts import obsidia_batch_execution as _execution
    from scripts import obsidia_pre_execution_context as _context
    from scripts.obsidia_kx108_pre_execution_evidence_adapter_v0 import (
        translate_pre_execution_evidence_to_tooling_build_state as _translate_pre,
    )

    def refuse(reason: str) -> None:
        raise AssertionError("SOVEREIGN_TICKET_PRE_ACTION_BINDING:" + reason)

    if not execution_dir or not pre_execution_context_dir:
        refuse("CANONICAL_EVIDENCE_LOCATIONS_REQUIRED")
    if not isinstance(action_id, str) or not action_id:
        refuse("ACTION_ID_REQUIRED")
    if not isinstance(base_sha, str) or not base_sha or not target_worktree:
        refuse("WORKTREE_BASE_REQUIRED")
    if not isinstance(action_payload, list) or len(action_payload) != 1:
        refuse("SINGLE_WRITE_PAYLOAD_REQUIRED")
    op = action_payload[0]
    if not isinstance(op, dict) or set(op) != {"path", "content", "type"}:
        refuse("OPERATION_SHAPE_INVALID")
    target = op.get("path")
    if not isinstance(target, str) or not target or "\\\\" in target or ":" in target:
        refuse("TARGET_PATH_INVALID")
    path = PurePosixPath(target)
    if path.is_absolute() or path.as_posix() != target or any(p in (".", "..") for p in target.split("/")):
        refuse("TARGET_PATH_NOT_CANONICAL")
    if not isinstance(op.get("content"), str) or op.get("type") != "WRITE":
        refuse("WRITE_ONLY_CONTRACT")
    if approved_scope != [target]:
        refuse("APPROVED_SCOPE_MISMATCH")

    content_hash = hashlib.sha256(op["content"].encode("utf-8")).hexdigest()
    payload_hash = hashlib.sha256(json.dumps(
        action_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()
    if not hmac.compare_digest(str(input_hash), payload_hash):
        refuse("PATCH_HASH_MISMATCH")
    expected_action_hash = hashlib.sha256(
        f"{target_worktree}:{base_sha}".encode("utf-8")
    ).hexdigest()
    if not hmac.compare_digest(str(action_hash), expected_action_hash):
        refuse("WORKTREE_BASE_ACTION_HASH_MISMATCH")

    child_id = record.get("child_execution_id")
    expected_child_id = "child-" + hashlib.sha256(
        "|".join(("child", action_id, target, content_hash)).encode("utf-8")
    ).hexdigest()[:24]
    if child_id != expected_child_id:
        refuse("PROPOSAL_CHILD_ID_MISMATCH")

    try:
        tr = _translate_pre(
            batch_execution_id=record.get("batch_execution_id"),
            child_execution_id=child_id,
            approval_id=record.get("approval_id"),
            execution_dir=Path(execution_dir),
            pre_execution_context_dir=Path(pre_execution_context_dir),
            repo_root=Path(repo_root) if repo_root else None,
            derived_authority_context=derived_authority_context,
        )
    except Exception as exc:
        refuse("CANONICAL_VERIFIER_UNAVAILABLE:" + type(exc).__name__)
    if tr.get("status") != "READY_FOR_KX108_PRE_SUBMISSION":
        refuse("CANONICAL_EVIDENCE_INVALID:" + str(tr.get("reason")))
    bound = tr.get("pre_binding_context") or {}
    store = load_decision_store()
    if any(record.get(k) != bound.get(k) for k in store._PRE_BINDING_CONTEXT_FIELDS):
        refuse("SIGNED_PRE_RECORD_EVIDENCE_MISMATCH")

    try:
        env = _execution._load_execution(record["batch_execution_id"], Path(execution_dir))
        children = [c for c in env["children"] if c.get("child_execution_id") == child_id]
        ctx = _context.load_pre_execution_context_record(
            record["pre_execution_context_id"], Path(pre_execution_context_dir),
        )
    except Exception as exc:
        refuse("CANONICAL_ACTION_LOAD_FAILED:" + type(exc).__name__)
    if len(children) != 1 or not isinstance(ctx, dict):
        refuse("CANONICAL_ACTION_AMBIGUOUS")
    child = children[0]
    if child.get("source_kind") != "FILESYSTEM_FILE" or child.get("operation_type") != "UPDATE_TARGET_FROM_SOURCE":
        refuse("UNSUPPORTED_CANONICAL_OPERATION")
    if child.get("target_path") != target or child.get("source_content_sha256") != content_hash:
        refuse("CHILD_TARGET_OR_SOURCE_MISMATCH")
    if ctx.get("source_kind") != "FILESYSTEM_FILE" or ctx.get("source_sha256") != content_hash:
        refuse("CONTEXT_SOURCE_MISMATCH")
    if child.get("source_path") != ctx.get("source_path"):
        refuse("CANONICAL_SOURCE_PATH_MISMATCH")
    if ctx.get("base_sha") != base_sha or ctx.get("approved_scope") != [target]:
        refuse("CONTEXT_BASE_OR_SCOPE_MISMATCH")
    if ctx.get("operation") not in ("REPLACE", "UPDATE", "UPDATE_TARGET_FROM_SOURCE"):
        refuse("CONTEXT_OPERATION_NOT_MAPPED_TO_WRITE")
    if os.path.normcase(str(Path(ctx.get("execution_worktree_path") or "").resolve())) != os.path.normcase(str(Path(target_worktree).resolve())):
        refuse("EXECUTION_WORKTREE_MISMATCH")

    root = Path(ctx.get("repository_root") or "").resolve()
    source_path = ctx.get("source_path")
    if not source_path or Path(source_path).is_absolute():
        refuse("SOURCE_PATH_INVALID")
    source_file = (root / source_path).resolve()
    if not source_file.is_relative_to(root) or not source_file.is_file():
        refuse("SOURCE_NOT_CONFIRMED_WITHIN_REPOSITORY")
    try:
        current_source_hash = hashlib.sha256(source_file.read_bytes()).hexdigest()
    except OSError:
        refuse("SOURCE_READ_FAILED")
    if current_source_hash != content_hash:
        refuse("SOURCE_CONTENT_DRIFT")

    worktree = Path(target_worktree).resolve()
    target_file = (worktree / target).resolve()
    if not target_file.is_relative_to(worktree) or not target_file.is_file():
        refuse("TARGET_NOT_REGULAR_FILE")
    try:
        target_current_hash = hashlib.sha256(target_file.read_bytes()).hexdigest()
    except OSError:
        refuse("TARGET_READ_FAILED")
    if not hmac.compare_digest(str(child.get("target_pre_sha256")), target_current_hash):
        refuse("TARGET_PRECONDITION_DRIFT")
'''


def replace_exact(src, old, new, tag, n=1):
    hits = src.count(old)
    if hits != n:
        raise AssertionError(f'{tag}:EXPECTED_{n}_GOT_{hits}')
    return src.replace(old,new,n)

planned={}
originals={p:p.read_bytes() for p in (TICKET,STORE,APPLY)}
for file, original in originals.items():
    assert b'\r\n' not in original or original.count(b'\n') == original.count(b'\r\n'), f'MIXED_NEWLINES:{file}'
def getsrc(file):
    return originals[file].decode('utf-8').replace('\r\n','\n')
src=getsrc(TICKET)
assert '_assert_pre_action_binding(' not in src, 'ALREADY_PATCHED_TICKET'
src=replace_exact(src, 'def verify_ticket_decision_binding(',helper+'\n\ndef verify_ticket_decision_binding(', 'HELPER_INSERT')
src=replace_exact(src,
    'def verify_ticket_decision_binding(ticket: "SovereignTicket", decision_store_dir: Any = None) -> dict:',
    'def verify_ticket_decision_binding(\n    ticket: "SovereignTicket", decision_store_dir: Any = None, *,\n    action_payload: Any = None, target_worktree: Any = None, base_sha: str = "",\n    approved_scope: Any = None, execution_dir: Any = None,\n    pre_execution_context_dir: Any = None, repo_root: Any = None,\n    derived_authority_context: Any = None,\n) -> dict:', 'VERIFY_SIGNATURE')
# Anchor function-local return, not an unrelated return
p=src.index('def verify_ticket_decision_binding(')
q=src.index('def ',p+4) if 'def ' in src[p+4:] else len(src)
chunk=src[p:q]
chunk=replace_exact(chunk,'    return record\n', '''    if ticket.scope == "bounded_apply" or ticket.world_call_class == "GOVERNED_WRITE":
        _assert_pre_action_binding(
            record, action_id=ticket.action_id, input_hash=ticket.input_hash,
            action_hash=ticket.action_hash, action_payload=action_payload,
            target_worktree=target_worktree, base_sha=base_sha,
            approved_scope=approved_scope, execution_dir=execution_dir,
            pre_execution_context_dir=pre_execution_context_dir, repo_root=repo_root,
            derived_authority_context=derived_authority_context,
        )
    return record
''','VERIFY_CALL')
src=src[:p]+chunk+src[q:]
p=src.index('def issue_sovereign_ticket_from_decision_record(')
q=src.find('\ndef ',p+4)
if q<0:q=len(src)
chunk=src[p:q]
chunk=replace_exact(chunk,
    '    ttl_seconds: int = 300,\n) -> SovereignTicket:',
    '''    ttl_seconds: int = 300,
    action_payload: Any = None,
    target_worktree: Any = None,
    base_sha: str = "",
    approved_scope: Any = None,
    execution_dir: Any = None,
    pre_execution_context_dir: Any = None,
    repo_root: Any = None,
    derived_authority_context: Any = None,
) -> SovereignTicket:''', 'ISSUE_SIGNATURE')
chunk=replace_exact(chunk, '    now = datetime.now(timezone.utc)', '''    if scope == "bounded_apply" or world_call_class == "GOVERNED_WRITE":
        _assert_pre_action_binding(
            record, action_id=action_id, input_hash=input_hash,
            action_hash=action_hash, action_payload=action_payload,
            target_worktree=target_worktree, base_sha=base_sha,
            approved_scope=approved_scope, execution_dir=execution_dir,
            pre_execution_context_dir=pre_execution_context_dir, repo_root=repo_root,
            derived_authority_context=derived_authority_context,
        )

    now = datetime.now(timezone.utc)''','ISSUE_CALL')
src=src[:p]+chunk+src[q:]
ast.parse(src)
planned[TICKET]=src

src=getsrc(STORE)
old='    decision_store_dir: Any = None,\n) -> SovereignTicket:'
new='''    decision_store_dir: Any = None,
    target_worktree: Any = None,
    base_sha: str = "",
    approved_scope: Any = None,
    execution_dir: Any = None,
    pre_execution_context_dir: Any = None,
    repo_root: Any = None,
    derived_authority_context: Any = None,
) -> SovereignTicket:'''
src=replace_exact(src,old,new,'STORE_SIGNATURE')
src=replace_exact(src, '    record = verify_ticket_decision_binding(ticket, decision_store_dir=decision_store_dir)', '''    record = verify_ticket_decision_binding(
        ticket, decision_store_dir=decision_store_dir,
        action_payload=action_payload, target_worktree=target_worktree,
        base_sha=base_sha, approved_scope=approved_scope,
        execution_dir=execution_dir,
        pre_execution_context_dir=pre_execution_context_dir, repo_root=repo_root,
        derived_authority_context=derived_authority_context,
    )''', 'STORE_VERIFY_CALL')
ast.parse(src)
planned[STORE]=src

src=getsrc(APPLY)
old='        decision_store_dir: Optional[Any] = None,\n    ) -> GovernedApplyResult:'
new='''        decision_store_dir: Optional[Any] = None,
        execution_dir: Optional[Any] = None,
        pre_execution_context_dir: Optional[Any] = None,
        repo_root: Optional[Any] = None,
        derived_authority_context: Optional[Any] = None,
    ) -> GovernedApplyResult:'''
src=replace_exact(src,old,new,'APPLY_SIGNATURE')
# Two occurrences inside apply_proposal_governed, one in issuance and one in consumption
src=replace_exact(src, '                        decision_store_dir=decision_store_dir,\n                        autonomy_level=1,', '''                        decision_store_dir=decision_store_dir,
                        action_payload=proposal.raw_payload,
                        target_worktree=proposal.target_worktree,
                        base_sha=proposal.base_sha,
                        approved_scope=proposal.approved_scope,
                        execution_dir=execution_dir,
                        pre_execution_context_dir=pre_execution_context_dir,
                        repo_root=repo_root,
                        derived_authority_context=derived_authority_context,
                        autonomy_level=1,''', 'APPLY_ISSUE')
src=replace_exact(src, '                decision_store_dir=decision_store_dir,\n            )', '''                decision_store_dir=decision_store_dir,
                target_worktree=proposal.target_worktree,
                base_sha=proposal.base_sha,
                approved_scope=proposal.approved_scope,
                execution_dir=execution_dir,
                pre_execution_context_dir=pre_execution_context_dir,
                repo_root=repo_root,
                derived_authority_context=derived_authority_context,
            )''', 'APPLY_CONSUME')
src=replace_exact(src,
    '                    target_file.write_text(op.content, encoding="utf-8")',
    '                    target_file.write_bytes(op.content.encode("utf-8"))',
    'WRITE_EXACT_UTF8_BYTES')
ast.parse(src)
planned[APPLY]=src

# A temp backup is made before changing any original.
backup=Path(tempfile.mkdtemp(prefix='kx108_p0_action_binding_before_'))
for file,updated in planned.items():
    b=backup / file
    b.parent.mkdir(parents=True, exist_ok=True)
    b.write_bytes(originals[file])
for file,updated in planned.items():
    if b'\r\n' in originals[file]:
        updated=updated.replace('\n','\r\n')
    file.write_bytes(updated.encode('utf-8'))
    print('PATCHED:',file)
print('BACKUP:',backup)
print('BINDING_SCOPE:FILE_SYSTEM_SINGLE_WRITE_ONLY')
