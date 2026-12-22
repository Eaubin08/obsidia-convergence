from __future__ import annotations
import json, sys, traceback
from pathlib import Path
from native_pre_kx108_bridge import run_bridge
lab=Path(__file__).resolve().parent
(lab/"raw").mkdir(exist_ok=True)
try:
 result=run_bridge("prepare a narrowly scoped diagnostic proposal")
 code=0 if result.get("writer_called") is False and result.get("target_applied") is False else 2
except Exception as exc:
 result={"status":"LAB_EXCEPTION","exception_type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(),"writer_called":False,"target_applied":False,"release":"HOLD"}
 code=1
(lab/"raw"/"native_pre_kx108_bridge_result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
print(json.dumps({"status":result.get("status"),"pre_status":(result.get("pre_verification") or {}).get("status"),"native_entrypoint_called":result.get("native_decision_store_entrypoint_called"),"kernel_invoked":result.get("native_kx108_kernel_invoked"),"reason":((result.get("pre_verification") or {}).get("reason") or (result.get("kx108_receipt") or {}).get("reason_code")),"writer_called":result.get("writer_called"),"target_applied":result.get("target_applied"),"release":result.get("release")},ensure_ascii=False))
raise SystemExit(code)
