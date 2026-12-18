
import pathlib, subprocess, time
P = pathlib.Path(r"C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\adaptive_layers_by_attention")
first = P / "runs/front_rig/mx_1108_0905.log"
while "pass done" not in first.read_text(encoding="utf-8", errors="replace"):
    time.sleep(30)
log = open(P / "runs/front_rig/mx_1108_0945.log", "ab")
subprocess.run(["py", "-3.11", "-u", "-m", "front_rig.matrix", "--id", "mx_1108_0945", "--pass", "second"], cwd=str(P), stdout=log, stderr=subprocess.STDOUT)
