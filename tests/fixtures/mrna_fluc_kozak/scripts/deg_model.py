"""PyTorch version of the 2-input RNA degradation model (sequence + dot-bracket structure -> reactivity, deg_Mg_pH10, deg_Mg_50C, deg_pH10, deg_50C).
Mirrors mRNA_degration_2inputs_Pytorch_FINAL.ipynb: Linear(200)+ReLU -> SpatialDropout -> 3 x BiGRU(256) -> slice to the scored positions -> Linear(5), MCRMSE loss.
Two input encodings: 'ordinal' (token ids as floats, as in the notebook) and 'onehot' (4 nucleotide + 3 structure indicator channels)."""
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

SEQ = 'ACGU'; STR = '().'
TARGETS = ['reactivity', 'deg_Mg_pH10', 'deg_Mg_50C', 'deg_pH10', 'deg_50C']
TOKEN2INT = {x: i for i, x in enumerate('().ACGUBEHIMSX')}          # same mapping as the notebook

def encode(seqs, structs, encoding):
    """seqs, structs: lists of equal-length strings -> float32 array (N, L, C)"""
    N, Lg = len(seqs), len(seqs[0])
    if encoding == 'ordinal':
        x = np.zeros((N, Lg, 2), dtype=np.float32)
        for i, (s, t) in enumerate(zip(seqs, structs)):
            x[i, :, 0] = [TOKEN2INT[c] for c in s]; x[i, :, 1] = [TOKEN2INT[c] for c in t]
        return x
    x = np.zeros((N, Lg, 7), dtype=np.float32)
    for i, (s, t) in enumerate(zip(seqs, structs)):
        for j, (a, b) in enumerate(zip(s, t)): x[i, j, SEQ.index(a)] = 1; x[i, j, 4 + STR.index(b)] = 1
    return x

class RNADegradationNet(nn.Module):
    def __init__(self, in_dim, embed_dim=200, hidden_dim=256, num_layers=3, dropout=0.5, sp_dropout=0.2, n_out=5):
        super().__init__()
        self.embed = nn.Linear(in_dim, embed_dim); self.sp = nn.Dropout1d(sp_dropout)
        self.gru = nn.GRU(embed_dim, hidden_dim, num_layers=num_layers, batch_first=True, bidirectional=True, dropout=dropout)
        self.out = nn.Linear(2 * hidden_dim, n_out)
    def forward(self, x, pred_len=None):
        h = F.relu(self.embed(x)); h = self.sp(h.transpose(1, 2)).transpose(1, 2)       # spatial dropout: drops whole feature channels
        h, _ = self.gru(h)
        if pred_len is not None: h = h[:, :pred_len]
        return self.out(h)

def mcrmse(pred, true, cols=None):
    """mean over targets of the RMSE over (samples x positions)"""
    if cols is not None: pred, true = pred[..., cols], true[..., cols]
    return torch.sqrt(((pred - true) ** 2).mean(dim=(0, 1))).mean()
def mcrmse_batch(pred, true):                                   # the notebook's loss: per-sample column RMSE, averaged
    return torch.sqrt(((pred - true) ** 2).mean(dim=1)).mean()
