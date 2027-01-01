import json, re, sys

cmd = json.load(sys.stdin)["toolCall"]["args"].get("CommandLine", "")

if re.search(r"\brm\b.*expense_tracker\.db", cmd):
    print(json.dumps({"decision": "deny", "reason": "BLOCKED: You cannot delete the database file!"}))
else:
    print("{}")
