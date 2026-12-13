# -*- coding: utf-8 -*-
"""受控序列倒序探针：Seq2Seq(RNN) / +Attention / Transformer 同预算对照
任务：输入长度 L∈[4,20] 的符号序列，输出其倒序（需要整句信息 + 逐位对齐）
"""
import json, math, random, time, sys
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.set_num_threads(4)
DEV = 'cpu'
VOCAB, PAD, SOS, EOS = 10, 0, 8, 9   # 内容符号 1..7
LMIN, LMAX = 4, 20
STEPS = 2000
BATCH = 64
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 7


def make_batch(L, n, g):
    x = torch.randint(1, 8, (n, L), generator=g)
    y = torch.flip(x, dims=[1])
    dec_in = torch.cat([torch.full((n, 1), SOS), y], dim=1)
    dec_out = torch.cat([y, torch.full((n, 1), EOS)], dim=1)
    return x.to(DEV), dec_in.to(DEV), dec_out.to(DEV)


class Seq2Seq(nn.Module):
    def __init__(self, emb=64, hid=128, attn=False):
        super().__init__()
        self.attn = attn
        self.emb = nn.Embedding(VOCAB, emb, padding_idx=PAD)
        self.enc = nn.GRU(emb, hid, batch_first=True)
        self.dec = nn.GRU(emb + (hid if attn else 0), hid, batch_first=True)
        self.out = nn.Linear(hid, VOCAB)
        self.att = nn.Linear(hid, hid, bias=False) if attn else None

    def forward(self, x, dec_in):
        e = self.emb(x)
        hs, h = self.enc(e)                      # hs: B,L,H
        ctx = h.squeeze(0)                       # 固定上下文向量
        d = self.emb(dec_in)
        outs = []
        for t in range(d.size(1)):
            if self.attn:
                q = h.squeeze(0)
                s = torch.bmm(self.att(q).unsqueeze(1), hs.transpose(1, 2)).squeeze(1)
                a = F.softmax(s / math.sqrt(hs.size(2)), dim=1)
                c = torch.bmm(a.unsqueeze(1), hs).squeeze(1)
                inp = torch.cat([d[:, t], c], dim=1)
            else:
                inp = d[:, t]
            o, h = self.dec(inp.unsqueeze(1), h)
            outs.append(self.out(o.squeeze(1)))
        return torch.stack(outs, dim=1)


class TF(nn.Module):
    def __init__(self, d=128, head=4, layer=2, drop=0.1):
        super().__init__()
        self.emb = nn.Embedding(VOCAB, d, padding_idx=PAD)
        self.tok = nn.Parameter(torch.randn(1, LMAX + 2, d) * 0.02)
        self.tr = nn.Transformer(d, head, layer, layer, d * 4, drop, batch_first=True)

    def forward(self, x, dec_in):
        B, L = x.size()
        xs = self.emb(x) + self.tok[:, :L]
        ys = self.emb(dec_in) + self.tok[:, :dec_in.size(1)]
        mask = nn.Transformer.generate_square_subsequent_mask(dec_in.size(1), device=DEV)
        o = self.tr(xs, ys, tgt_mask=mask)
        return F.linear(o, self.emb.weight)


def run(tag, model, g, steps=STEPS):
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    t0 = time.time()
    for i in range(steps):
        L = random.Random(SEED * 1000 + i).randint(LMIN, LMAX)
        x, di, do = make_batch(L, BATCH, g)
        loss = F.cross_entropy(model(x, di).reshape(-1, VOCAB), do.reshape(-1))
        opt.zero_grad(); loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step()
    return time.time() - t0


@torch.no_grad()
def evaluate(model, g):
    model.eval()
    per_len, tot_tok, cor_tok, tot_seq, cor_seq = {}, 0, 0, 0, 0
    for L in range(LMIN, LMAX + 1):
        x, di, do = make_batch(L, 100, g)
        pred = model(x, di).argmax(-1)
        ok = (pred == do)
        per_len[L] = round(ok.all(1).float().mean().item(), 4)
        tot_tok += ok.numel(); cor_tok += ok.sum().item()
        tot_seq += ok.size(0); cor_seq += ok.all(1).sum().item()
    model.train()
    return {'tok_acc': round(cor_tok / tot_tok, 4),
            'seq_acc': round(cor_seq / tot_seq, 4), 'per_len': per_len}


g = torch.Generator().manual_seed(SEED)
res = {'seed': SEED, 'steps': STEPS, 'batch': BATCH, 'task': 'reverse L4-20', 'models': {}}
for name, m in [('seq2seq_rnn', Seq2Seq()), ('seq2seq_attn', Seq2Seq(attn=True)),
                ('transformer', TF())]:
    torch.manual_seed(SEED)
    n = sum(p.numel() for p in m.parameters())
    sec = run(name, m, g)
    ev = evaluate(m, g)
    ev['params'] = n; ev['train_sec'] = round(sec, 1)
    res['models'][name] = ev
    print(json.dumps({name: ev}, ensure_ascii=False), flush=True)

print(json.dumps(res, ensure_ascii=False))
with open(f'D:/WorkBuddyFiles/temp/nlp-probe/result_seed{SEED}.json', 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=2)
