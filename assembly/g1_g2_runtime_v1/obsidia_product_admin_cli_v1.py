"""Local read-only BUILD05 product CLI. No translator, network or registry calls."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

RUNTIME_ROOT=Path(__file__).resolve().parent
if str(RUNTIME_ROOT) not in sys.path: sys.path.insert(0,str(RUNTIME_ROOT))
from obsidia_product_admin_journey_v1 import (
    JourneyError, load_json_object, normalize_request, render_result, run_journey,
    validate_data, write_export_new,
)

COMMANDS=("overview","completeness","structure","units","actors","actor","roles","assignments","responsibilities","resources","missions","mission","tasks","delegations","dependencies","impacts","project-change","compare","eligibility","review","explain","evidence","replay","export")

def build_parser():
    p=argparse.ArgumentParser(prog="obsidia_product_admin_cli_v1.py",description="P1 local administrative journey; read-only declarations, projections and review preparation.")
    p.add_argument("operation",choices=COMMANDS,help="Read-only query, projection, review preparation or explicit export")
    p.add_argument("--input",required=True,help="Versioned JSON envelope containing C1 and BUILD02-04 extensions")
    p.add_argument("--request",help="Optional JSON administrative request object")
    p.add_argument("--organization",help="Must equal the organization in the C1 snapshot")
    p.add_argument("--actor"); p.add_argument("--unit"); p.add_argument("--mission"); p.add_argument("--resource")
    p.add_argument("--at",help="Required explicit timezone-aware ISO-8601 reference time")
    p.add_argument("--format",choices=("json","text","markdown"),default="text")
    p.add_argument("--output",help="Explicit new output file; existing targets are never overwritten")
    p.add_argument("--transition",action="append",default=[],help="Transition reference for project-change/compare/impacts")
    p.add_argument("--changed-actor",action="append",default=[]); p.add_argument("--changed-assignment",action="append",default=[]); p.add_argument("--changed-resource",action="append",default=[]); p.add_argument("--changed-unit",action="append",default=[])
    p.add_argument("--assignment",help="BUILD02 assignment reference for contextual mandate review")
    p.add_argument("--prepare-native-mandate-candidate",action="store_true",help="Call existing BUILD02 candidate preparer with the supplied native request, if any; no registration or activation")
    p.add_argument("--target-operation",choices=tuple(x for x in COMMANDS if x not in {"replay","export"}),help="Read-only operation to replay")
    p.add_argument("--request-id"); p.add_argument("--requester")
    p.add_argument("--evidence-ref",action="append",default=[]); p.add_argument("--mandate-ref",action="append",default=[])
    return p


def main(argv=None):
    parser=build_parser(); args=parser.parse_args(argv)
    try:
        data=validate_data(load_json_object(args.input))
        raw=load_json_object(args.request) if args.request else {}
        if args.organization and args.organization!=data["company_model_snapshot"].get("organization_id"):
            raise JourneyError("ORGANIZATION_OR_SNAPSHOT_MISMATCH","--organization does not match the C1 input.",3)
        op=args.operation
        if raw.get("operation") and raw["operation"]!=op:
            raise JourneyError("REQUEST_OPERATION_MISMATCH","CLI operation and request operation differ.")
        params=dict(raw.get("parameters",{})) if isinstance(raw.get("parameters",{}),dict) else {}
        if args.transition: params["transition_refs"]=args.transition
        for cli,key in ((args.changed_actor,"changed_actor_refs"),(args.changed_assignment,"changed_assignment_refs"),(args.changed_resource,"changed_resource_refs"),(args.changed_unit,"changed_unit_refs")):
            if cli: params[key]=cli
        if args.assignment: params["assignment_ref"]=args.assignment
        if args.prepare_native_mandate_candidate: params["prepare_native_mandate_candidate"]=True
        if args.prepare_native_mandate_candidate and "native_mandate_request" not in params: params["native_mandate_request"]={}
        if args.target_operation: params["operation"]=args.target_operation
        if "native_mandate_request" not in params and raw.get("parameters",{}).get("native_mandate_request") is not None: params["native_mandate_request"]=raw["parameters"]["native_mandate_request"]
        base={**raw,"operation":op,"parameters":params,"request_id":args.request_id or raw.get("request_id"),"requester_ref":args.requester or raw.get("requester_ref"),"evidence_refs":args.evidence_ref or raw.get("evidence_refs",[]),"mandate_refs":args.mandate_ref or raw.get("mandate_refs",[])}
        req=normalize_request(base,data,actor=args.actor,unit=args.unit,mission=args.mission,resource=args.resource,at=args.at,output_format=args.format)
        result=run_journey(data,req)
        rendered=render_result(result,"markdown" if op=="export" else args.format)
        if args.output:
            target=write_export_new(args.output,rendered)
            if args.format=="json" and op!="export":
                # Explicit JSON output remains machine-readable; output path is intentionally not inserted into the payload.
                pass
            print(json.dumps({"status":"EXPORTED_NEW_FILE","format":"markdown" if op=="export" else args.format,"file_name":target.name,"bytes":target.stat().st_size},ensure_ascii=False))
        else: sys.stdout.write(rendered)
        return 0
    except JourneyError as exc:
        sys.stderr.write(json.dumps({"error":{"code":exc.code,"detail":str(exc)},"authority_granted":False,"permission_granted":False,"execution_authorized":False},ensure_ascii=False)+"\n")
        return exc.exit_code
    except (OSError,ValueError,TypeError,KeyError) as exc:
        sys.stderr.write(json.dumps({"error":{"code":"TECHNICAL_INPUT_FAILURE","detail":type(exc).__name__},"authority_granted":False,"permission_granted":False,"execution_authorized":False},ensure_ascii=False)+"\n")
        return 2


if __name__=="__main__": raise SystemExit(main())
