import json, os, subprocess, sys

data = json.load(sys.stdin)
path = data["toolCall"]["args"].get("Path", "")

if path.endswith(".py"):
    full = os.path.join(data.get("cwd", ""), path)
    subprocess.run([sys.executable, "-m", "black", "--quiet", full], stdout=sys.stderr)

print("{}")
