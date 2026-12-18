
import pathlib, subprocess, time
P = pathlib.Path(r"C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\adaptive_layers_by_attention")
third = P / "runs/front_rig/mx_1108_1115.log"
while "pass done" not in third.read_text(encoding="utf-8", errors="replace"):
    time.sleep(30)
log = open(P / "runs/front_rig/mx_1108_1240.log", "ab")
subprocess.run(["py", "-3.11", "-u", "-m", "front_rig.matrix", "--id", "mx_1108_1240", "--pass", "fourth"], cwd=str(P), stdout=log, stderr=subprocess.STDOUT)
