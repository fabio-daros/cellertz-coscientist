import json, os, re

SCRATCH = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(SCRATCH, "fluc_stop_selected10.json")) as f:
    selected = json.load(f)

def max_homopolymer(s):
    return max(len(m.group(0)) for m in re.finditer(r'(.)\1*', s))

for p in selected:
    hp = max_homopolymer(p["strand"])
    print(f"{p['id']:<16} len={len(p['strand'])}  max_homopolymer={hp}")
