"""Branch attention for the encoder deciders: options cannot see each other.

With plain bidirectional attention every option line reads every other option, and the
option's position (and its "1." number) is visible, so the same question with the options
reordered can get a different answer. In branch mode:

- tokens before the first option (CLS, state, question) form the shared prefix P;
- each option line (with the separator after it) is its own branch O_k;
- tokens after the last option (`</options>...<answer>`, SEP) form the suffix S.

    P reads P;  O_k reads P and O_k;  S reads everything.

Each branch restarts its RoPE positions at the end of P, and S starts after the longest
branch, so an option looks the same in any slot. Choice and yes/no options are rendered
without their "1." number (it is a slot cue); score levels keep it, because there the
order is the meaning. Local-attention windows use the logical positions too, so every
branch is the same distance from the question.

The roles/positions logic here is mirrored in python/sparrow_decider/engine.py.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

P, S, PAD = -1, -2, -3


def roles_positions(n_tokens: int, ospans: list[tuple[int, int]]):
    """-> (roles, positions) lists for one sequence, or None when the spans are unusable
    (truncation collapsed them); the caller then falls back to plain attention.

    Tokens between option spans (separators) join S, so every branch holds exactly its own
    span; S positions are numbered in order after the longest branch."""
    K = len(ospans)
    ok = K > 0 and all(s < e for s, e in ospans) and all(ospans[k][1] <= ospans[k + 1][0] for k in range(K - 1))
    if not ok or ospans[-1][1] > n_tokens:
        return None
    p = ospans[0][0]
    longest = max(e - s for s, e in ospans)
    roles, pos = [S] * n_tokens, [0] * n_tokens
    for t in range(p):
        roles[t], pos[t] = P, t
    for k, (s, e) in enumerate(ospans):
        for t in range(s, e):
            roles[t], pos[t] = k, p + (t - s)
    j = 0
    for t in range(p, n_tokens):
        if roles[t] == S:
            pos[t] = p + longest + j
            j += 1
    return roles, pos


def allow_mask(roles: torch.Tensor) -> torch.Tensor:
    """roles [B, T] -> bool [B, T, T] (query, key)."""
    rq, rk = roles[:, :, None], roles[:, None, :]
    allow = (rq == S) | (rk == P) | (rq == rk)
    allow &= rk != PAD
    eye = torch.eye(roles.shape[1], dtype=torch.bool, device=roles.device)[None]
    return allow | eye


def _rot(x):
    h = x.shape[-1] // 2
    return torch.cat([-x[..., h:], x[..., :h]], -1)


def encoder_forward(enc, ids: torch.Tensor, attn: torch.Tensor, roles: torch.Tensor, pos: torch.Tensor):
    """ModernBERT forward (HF module `enc`) with a branch mask and explicit positions.
    Same math as the numpy engine. Returns last hidden [B, T, H]."""
    c = enc.config
    B, T = ids.shape
    nh = c.num_attention_heads
    hd = c.hidden_size // nh
    rp = getattr(c, "rope_parameters", None) or {}
    theta = (rp.get("full_attention") or {}).get("rope_theta") or c.global_rope_theta
    ltheta = (rp.get("sliding_attention") or {}).get("rope_theta") or getattr(c, "local_rope_theta", None) or theta
    roles = roles.masked_fill(attn == 0, PAD)
    glob = allow_mask(roles)
    near = (pos[:, :, None] - pos[:, None, :]).abs() <= c.local_attention // 2   # logical distance
    loc = glob & near

    def rope(th):
        inv = 1.0 / (th ** (torch.arange(0, hd, 2, device=ids.device, dtype=torch.float32) / hd))
        f = pos.float()[..., None] * inv                       # B, T, hd/2
        emb = torch.cat([f, f], -1)[:, None]                   # B, 1, T, hd
        return emb.cos(), emb.sin()

    cg, sg = rope(float(theta))
    cl, sl = (cg, sg) if float(ltheta) == float(theta) else rope(float(ltheta))
    x = enc.embeddings.norm(enc.embeddings.tok_embeddings(ids))
    for i, layer in enumerate(enc.layers):
        is_global = i % c.global_attn_every_n_layers == 0
        h = layer.attn_norm(x)
        qkv = layer.attn.Wqkv(h).view(B, T, 3, nh, hd).permute(2, 0, 3, 1, 4)
        q, k, v = qkv[0], qkv[1], qkv[2]
        cos, sin = (cg, sg) if is_global else (cl, sl)
        q = q * cos.to(q.dtype) + _rot(q) * sin.to(q.dtype)
        k = k * cos.to(k.dtype) + _rot(k) * sin.to(k.dtype)
        m = (glob if is_global else loc)[:, None]
        a = F.scaled_dot_product_attention(q, k, v, attn_mask=m)
        x = x + layer.attn.Wo(a.transpose(1, 2).reshape(B, T, -1))
        x = x + layer.mlp(layer.mlp_norm(x))
    return enc.final_norm(x)
