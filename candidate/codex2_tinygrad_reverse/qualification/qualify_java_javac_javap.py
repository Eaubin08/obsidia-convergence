"""Compile/disassemble a controlled fixture; never execute target classes."""
from __future__ import annotations
import hashlib, json, pathlib, shutil, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
fixture=ROOT/"fixtures/java/ControlledFixture.java"
javac, javap=shutil.which("javac"), shutil.which("javap")
if not javac or not javap: raise SystemExit("JAVAC_OR_JAVAP_UNAVAILABLE")
with tempfile.TemporaryDirectory(prefix="obsidia-java-bytecode-") as temp:
    out=pathlib.Path(temp)
    cp=subprocess.run([javac,"-proc:none","-g","-d",str(out),str(fixture)],capture_output=True,text=True,timeout=60)
    if cp.returncode: raise SystemExit("JAVAC_CONTROLLED_FIXTURE_FAILED:"+cp.stderr[-1000:])
    dis=subprocess.run([javap,"-c","-v","-p","-classpath",str(out),"ControlledFixture"],capture_output=True,text=True,timeout=60)
    if dis.returncode: raise SystemExit("JAVAP_CONTROLLED_FIXTURE_FAILED:"+dis.stderr[-1000:])
    bytecode=(out/"ControlledFixture.class").read_bytes()
report={"schema":"OBSIDIA_JAVA_JAVAC_JAVAP_PROFILE_V1","jdk_version":subprocess.check_output([javac,"-version"],text=True,stderr=subprocess.STDOUT).strip(),"fixture":"fixtures/java/ControlledFixture.java","fixture_sha256":hashlib.sha256(fixture.read_bytes()).hexdigest(),"class_sha256_ephemeral":hashlib.sha256(bytecode).hexdigest(),"javac_result":"PASS","javap_result":"PASS","javap_output_sha256":hashlib.sha256(dis.stdout.encode()).hexdigest(),"javap_instruction_lines":[line.strip() for line in dis.stdout.splitlines() if line.strip() and any(token in line for token in ("iadd","ifle","ireturn","ifgt"))],"target_generated":"CONTROLLED_CLASS_IN_TEMP_DIRECTORY_ONLY","target_executed":False,"reverse":"javap bytecode listing is structured evidence; source restoration is not claimed"}
(ROOT/"reports/java_javac_javap_profile.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(json.dumps(report,ensure_ascii=False))
