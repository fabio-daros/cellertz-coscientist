import json, os

SCRATCH = os.path.dirname(os.path.abspath(__file__))

FILES = {
    "greedy": "fluc_stop_eval_greedy.jsonl",
    "beam50": "fluc_stop_eval_beam50.jsonl",
    "beam150": "fluc_stop_eval_beam150.jsonl",
    "t001": "fluc_stop_eval_t001.jsonl",
    "t025": "fluc_stop_eval_t025.jsonl",
    "t05": "fluc_stop_eval_t05.jsonl",
    "t10": "fluc_stop_eval_t10.jsonl",
    "codonusage": "fluc_stop_eval_codonusage.jsonl",
}

pool = []
for strat, fname in FILES.items():
    with open(os.path.join(SCRATCH, fname)) as f:
        for line in f:
            r = json.loads(line)
            pool.append({
                "id": f"{strat}_{r['sequence']}",
                "strand": r["strand"],
                "nat": round(r["naturalness"], 4),
                "te": round(r["te_mean"], 4),
                "hl": round(r["half_life_h"], 4),
                "strategy": strat,
            })

seen = set()
deduped = []
for p in pool:
    if p["strand"] in seen:
        continue
    seen.add(p["strand"])
    deduped.append(p)
print(f"Total pooled: {len(pool)}, after dedup: {len(deduped)}")
pool = deduped
n = len(pool)

dominated = [False] * n
M = [(p["nat"], p["te"], p["hl"]) for p in pool]
for i in range(n):
    if dominated[i]:
        continue
    mi = M[i]
    for j in range(n):
        if i == j or dominated[i]:
            continue
        mj = M[j]
        if mj[0] >= mi[0] and mj[1] >= mi[1] and mj[2] >= mi[2] and (mj[0] > mi[0] or mj[1] > mi[1] or mj[2] > mi[2]):
            dominated[i] = True
            break

pareto = [pool[i] for i in range(n) if not dominated[i]]
print(f"Global Pareto-efficient set size: {len(pareto)}")

strat_counts = {}
for p in pareto:
    strat_counts[p["strategy"]] = strat_counts.get(p["strategy"], 0) + 1
print("Pareto composition by strategy:", strat_counts)

nats = [p["nat"] for p in pareto]
tes = [p["te"] for p in pareto]
hls = [p["hl"] for p in pareto]
print(f"Naturalness range: {min(nats):.4f} - {max(nats):.4f}")
print(f"TE_mean range: {min(tes):.4f} - {max(tes):.4f}")
print(f"Half-life range: {min(hls):.4f} - {max(hls):.4f}")

full_library = [
    {"nat": p["nat"], "te": p["te"], "hl": p["hl"], "pareto": (not dominated[i]), "strategy": p["strategy"]}
    for i, p in enumerate(pool)
]
with open(os.path.join(SCRATCH, "fluc_stop_full_library.json"), "w") as f:
    json.dump(full_library, f, separators=(',', ':'))

with open(os.path.join(SCRATCH, "fluc_stop_global_pareto_with_strands.json"), "w") as f:
    json.dump(pareto, f)
print("wrote fluc_stop_full_library.json and fluc_stop_global_pareto_with_strands.json")
