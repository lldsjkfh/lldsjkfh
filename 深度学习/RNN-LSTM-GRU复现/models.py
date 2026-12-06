"""Modern one-layer tanh RNN/LSTM/GRU baselines (PyTorch/cuDNN variants)."""
import torch
from torch import nn


def size_for(kind, input_size, budget, output_size):
    gates = {"rnn": 1, "lstm": 4, "gru": 3}[kind]
    return min(range(4, 1025), key=lambda h: abs(
        gates * h * (input_size + h + 2) + h * output_size + output_size - budget))


class SequenceModel(nn.Module):
    def __init__(self, task, kind, hidden=None, forget_bias=1.0, vocab=10000):
        super().__init__()
        self.task, self.kind = task, kind
        self.input_size = 2 if task == "adding" else 128
        self.output_size = 1 if task == "adding" else 128
        self.hidden = hidden or size_for(
            kind, self.input_size, 20000 if task == "adding" else 200000,
            self.output_size)
        cls = {"rnn": nn.RNN, "lstm": nn.LSTM, "gru": nn.GRU}[kind]
        self.core = cls(self.input_size, self.hidden, num_layers=1)
        self.bridge = nn.Linear(self.hidden, self.output_size)
        if task == "ptb":
            self.embedding = nn.Embedding(vocab, 128)
            self.decoder = nn.Linear(128, vocab)
            self.dropout = nn.Dropout(0.2)
        self.reset(forget_bias)

    def reset(self, forget_bias):
        gates = {"rnn": 1, "lstm": 4, "gru": 3}[self.kind]
        for name, p in self.core.named_parameters():
            if "weight_ih" in name:
                for block in p.chunk(gates):
                    nn.init.xavier_uniform_(block)
            elif "weight_hh" in name:
                for block in p.chunk(gates):
                    nn.init.orthogonal_(block)
            else:
                nn.init.zeros_(p)
        if self.kind == "lstm":
            # Effective bias is bias_ih + bias_hh, so set only one to +1.
            with torch.no_grad():
                self.core.bias_ih_l0[self.hidden:2 * self.hidden].fill_(forget_bias)
        nn.init.xavier_uniform_(self.bridge.weight)
        nn.init.constant_(self.bridge.bias, 1.0 if self.task == "adding" else 0.0)
        if self.task == "ptb":
            nn.init.uniform_(self.embedding.weight, -0.1, 0.1)
            nn.init.xavier_uniform_(self.decoder.weight)
            nn.init.zeros_(self.decoder.bias)

    def forward(self, x, state=None):
        if self.task == "adding":
            y, state = self.core(x, state)
            return self.bridge(y[-1]).squeeze(-1), state
        y, state = self.core(self.dropout(self.embedding(x)), state)
        return self.decoder(self.dropout(self.bridge(y))), state

    def counts(self):
        total = sum(p.numel() for p in self.parameters())
        core = sum(p.numel() for m in (self.core, self.bridge) for p in m.parameters())
        return {"hidden": self.hidden, "total_parameters": total,
                "core_bridge_parameters": core, "shared_io_parameters": total - core}


def detach(state):
    if isinstance(state, tuple):
        return tuple(x.detach() for x in state)
    return None if state is None else state.detach()
