
import pathlib, subprocess, time
P = pathlib.Path(r"C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\adaptive_layers_by_attention")
wall = P / "runs/front_rig/wall_1108_1700.log"
while "pass done" not in wall.read_text(encoding="utf-8", errors="replace"):
    time.sleep(30)
log = open(P / "runs/front_rig/two_1108_0030.log", "ab")
subprocess.run(["py", "-3.11", "-u", "-m", "front_rig.wall_matrix", "--id", "two_1108_0030", "--plan", "two_reads"], cwd=str(P), stdout=log, stderr=subprocess.STDOUT)
