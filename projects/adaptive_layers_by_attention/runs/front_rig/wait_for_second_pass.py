
import pathlib, subprocess, time
P = pathlib.Path(r"C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\adaptive_layers_by_attention")
second = P / "runs/front_rig/mx_1108_0945.log"
while "pass done" not in second.read_text(encoding="utf-8", errors="replace"):
    time.sleep(30)
log = open(P / "runs/front_rig/mx_1108_1115.log", "ab")
subprocess.run(["py", "-3.11", "-u", "-m", "front_rig.matrix", "--id", "mx_1108_1115", "--pass", "third"], cwd=str(P), stdout=log, stderr=subprocess.STDOUT)
