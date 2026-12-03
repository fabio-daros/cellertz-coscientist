import json, os, statistics

SCRATCH = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(SCRATCH, "fluc_stop_global_pareto_with_strands.json")) as f:
    pareto = json.load(f)

pareto.sort(key=lambda p: p["nat"])
n = len(pareto)
n_bins = 10
bin_edges = [round(i * n / n_bins) for i in range(n_bins + 1)]
bins = [pareto[bin_edges[i]:bin_edges[i+1]] for i in range(n_bins)]

def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y)

selected = []
selected_strands = []

for bi, b in enumerate(bins):
    if not b:
        continue
    med = statistics.median(p["nat"] for p in b)
    span = max(p["nat"] for p in b) - min(p["nat"] for p in b) or 1e-9
    best = None
    best_score = None
    for cand in b:
        if selected_strands:
            min_dist = min(hamming(cand["strand"], s) for s in selected_strands)
        else:
            min_dist = 0
        rep_penalty = abs(cand["nat"] - med) / span
        score = min_dist - 40 * rep_penalty
        if best_score is None or score > best_score:
            best_score = score
            best = cand
    selected.append(best)
    selected_strands.append(best["strand"])
    print(f"bin {bi+1}: n={len(b)}, nat range [{min(p['nat'] for p in b):.4f}, {max(p['nat'] for p in b):.4f}], "
          f"picked strategy={best['strategy']} id={best['id']} nat={best['nat']:.4f}")

print(f"\n=== Final 10-sequence shortlist ===")
for i, p in enumerate(selected, 1):
    print(f"{i:<3}{p['id']:<16}{p['strategy']:<12}{p['nat']:<8.4f}{p['te']:<10.4f}{p['hl']:<12.4f}")

print("\n=== Pairwise nucleotide Hamming distances ===")
for i in range(len(selected)):
    row = []
    for j in range(len(selected)):
        row.append(str(hamming(selected[i]["strand"], selected[j]["strand"])) if i != j else "-")
    print(" ".join(f"{x:>5}" for x in row))

strands = [p["strand"] for p in selected]
print(f"\nAll unique: {len(set(strands)) == len(strands)}")

with open(os.path.join(SCRATCH, "fluc_stop_selected10.json"), "w") as f:
    json.dump(selected, f, indent=2)
print("wrote fluc_stop_selected10.json")
