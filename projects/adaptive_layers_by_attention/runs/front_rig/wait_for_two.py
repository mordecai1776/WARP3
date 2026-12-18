
import pathlib, subprocess, time
P = pathlib.Path(r"C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\adaptive_layers_by_attention")
prev = P / "runs/front_rig/two_1108_0030.log"
while not prev.exists() or "pass done" not in prev.read_text(encoding="utf-8", errors="replace"):
    time.sleep(30)
log = open(P / "runs/front_rig/two2_1108_0200.log", "ab")
subprocess.run(["py", "-3.11", "-u", "-m", "front_rig.wall_matrix", "--id", "two2_1108_0200", "--plan", "two_reads_2"], cwd=str(P), stdout=log, stderr=subprocess.STDOUT)
