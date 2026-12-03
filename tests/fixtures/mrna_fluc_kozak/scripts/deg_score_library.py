"""Score every design of the Kozak-UTR generation campaigns with the PyTorch degradation model (3 one-hot seeds averaged).
Each strand (5'UTR + CDS + 3'UTR, no poly(A)) is tiled with 107-nt windows every 34 nt, every window is folded alone (ViennaRNA MFE), the first 68 predicted positions of each window are kept, and overlapping predictions are averaged per nucleotide."""
import os, sys, json, glob, time
import numpy as np, torch, RNA
from multiprocessing import Pool
from deg_model import *
WIN, SCORED, STRIDE = 107, 68, 34
OFF, CEND = 59, 1709                      # 5'UTR | CDS (550 sense codons) | stop + 3'UTR, in the campaign's strand coordinates
STRATS = ['greedy', 'beam50', 'beam150', 't001', 't025', 't05', 't10', 'codonusage']
def starts_for(n):
    s = list(range(0, n - WIN + 1, STRIDE))
    if s[-1] != n - WIN: s.append(n - WIN)
    return s
def fold_job(a):
    key, seq = a; return key, [(s, seq[s:s + WIN].replace('T', 'U')) for s in starts_for(len(seq))], [RNA.fold(seq[s:s + WIN].replace('T', 'U'))[0] for s in starts_for(len(seq))]
if __name__ == '__main__':
    t0 = time.time(); R = {r['id']: r for r in json.load(open('benchmark_records_v5.json'))}; par = {r['id'] for r in json.load(open('fluc_kozak_global_pareto_with_strands.json'))}
    items = {}; seen = set()                                                       # key -> dict(strand, meta); a strand is kept in the first campaign that generated it (same rule as the campaign library: beam150 repeats beam50, t001 repeats greedy)
    for st in STRATS:
        for l in open(f'fluc_kozak_eval_{st}.jsonl'):
            r = json.loads(l)
            if r['strand'] in seen: continue
            seen.add(r['strand']); items[(st, r['sequence'])] = dict(strand=r['strand'], strategy=st, idx=r['sequence'], nat=r['naturalness'], te=r['te_mean'], hl=r['half_life_h'], pareto=f"{st}_{r['sequence']}" in par)
    ref = next(iter(items.values()))['strand']; HBB5, HBB3 = ref[:OFF], ref[-266:]
    for i, lab in zip(['FLuc_0001', 'FLuc_0017', 'FLuc_0038', 'FLuc_0043', 'FLuc_0053', 'BM_FLuc_0001', 'BM_FLuc_0002'], ['Ai01', 'Ai17', 'Ai38', 'Ai43', 'Ai53', 'BM1', 'BM2']):
        items[('tested', lab)] = dict(strand=HBB5 + R[i]['cds'][:1650] + HBB3, strategy='tested', idx=lab, pareto=False)
    assert all(len(v['strand']) == 1975 for v in items.values()), 'strand length'
    print('unique designs per campaign:', {st: sum(1 for k in items if k[0] == st) for st in STRATS + ['tested']}, flush=True)
    keys = list(items)
    with Pool(6) as p: folded = p.map(fold_job, [(k, items[k]['strand']) for k in keys], chunksize=8)
    wk = [(ki, s, w, db) for ki, (k, ws, dbs) in enumerate(folded) for (s, w), db in zip(ws, dbs)]
    print(f'folded {len(wk)} windows for {len(keys)} strands in {time.time() - t0:.0f}s', flush=True)
    X = torch.tensor(encode([w[2] for w in wk], [w[3] for w in wk], 'onehot'))
    use_cuda = torch.cuda.is_available() and torch.cuda.mem_get_info()[0] > 18e9 and os.environ.get('FORCE_CPU') != '1'; dev = torch.device('cuda' if use_cuda else 'cpu'); print('inference device:', dev, flush=True)
    per_seed = []
    for seed in (34, 35, 36):
        ck = torch.load(f'final_onehot_s{seed}.pt', map_location='cpu'); m = RNADegradationNet(ck['in_dim']); m.load_state_dict(ck['state']); m.to(dev).eval(); P = np.zeros((len(wk), SCORED, 5), dtype=np.float32)
        with torch.no_grad():
            for b in range(0, len(wk), 1024): P[b:b + 1024] = m(X[b:b + 1024].to(dev), pred_len=SCORED).cpu().numpy()
        acc = np.zeros((len(keys), 1975, 5), dtype=np.float32); cnt = np.zeros((len(keys), 1975), dtype=np.float32)
        for (ki, s, w, db), p in zip(wk, P): acc[ki, s:s + SCORED] += p; cnt[ki, s:s + SCORED] += 1
        cov = cnt > 0; mean = np.where(cov[..., None], acc / np.maximum(cnt, 1)[..., None], np.nan)
        per_seed.append(dict(cds=np.nanmean(mean[:, OFF:CEND], axis=1), all=np.nanmean(mean, axis=1)))
        print(f'seed {seed} done {time.time() - t0:.0f}s', flush=True)
    IDX = [1, 2]                                                                    # deg_Mg_pH10, deg_Mg_50C
    out = []
    for ki, k in enumerate(keys):
        d = dict(items[k]); del d['strand']; d['id'] = f'{k[0]}_{k[1]}'
        for reg in ('cds', 'all'):
            arr = np.array([ps[reg][ki] for ps in per_seed])                       # (3 seeds, 5 outputs)
            d['degscore_' + reg] = float(arr[:, IDX].mean()); d['degscore_' + reg + '_sd'] = float(arr[:, IDX].mean(axis=1).std()); d['mean5_' + reg] = float(arr.mean())
            d['outputs_' + reg] = {t: float(arr[:, j].mean()) for j, t in enumerate(TARGETS)}
        out.append(d)
    json.dump(dict(model='final_onehot_s34/35/36 (mean)', window=WIN, scored=SCORED, stride=STRIDE, device=str(dev), n=len(out), results=out), open('kozak_deg_scores.json', 'w'), separators=(',', ':'))
    print('wrote kozak_deg_scores.json', len(out), 'designs in', round(time.time() - t0), 's')
    import collections
    for st in STRATS + ['tested']:
        v = np.array([r['degscore_cds'] for r in out if r['strategy'] == st]); print(f'  {st:<11} n={len(v):<4} CDS degradation score mean {v.mean():.4f} sd {v.std():.4f} min {v.min():.4f} max {v.max():.4f}')
