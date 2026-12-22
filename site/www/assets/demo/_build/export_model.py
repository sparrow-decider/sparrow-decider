"""Pack a static .sparrow model into one little-endian file for the browser port (../sparrow.js).

    python _build/export_model.py MODEL.sparrow      # the two models inside the package

Layout: "SPDW", uint32 format (1), uint32 header length, JSON header, then the tensors. Every block
starts on a 4-byte boundary. Weights stay int8 with one float32 scale per row, as in the .sparrow file,
so nothing is rounded a second time. The vocabulary is UTF-8, one piece per line, in id order.
"""
import hashlib
import io
import json
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1]


def main(src):
    raw = Path(src).expanduser().read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        cfg = json.loads(zf.read("config.json"))
        vocab = json.loads(zf.read("tokenizer.json"))["vocab"]
        with np.load(io.BytesIO(zf.read("model.npz"))) as z:
            w = {k: z[k] for k in z.files}
    if cfg["arch"] != "static":
        sys.exit("only the static models (nano and micro) are ported")
    pieces = sorted(vocab, key=vocab.get)
    assert [vocab[p] for p in pieces] == list(range(len(pieces))) and not any("\n" in p for p in pieces)
    blobs = {"vocab": ("utf8", [len(pieces)], "\n".join(pieces).encode())}
    for k, v in w.items():
        kind = {"int8": "i8", "float32": "f32"}[v.dtype.name]
        blobs[k] = (kind, list(v.shape), v.astype(v.dtype.newbyteorder("<")).tobytes())
    tensors, body = {}, b""
    for k, (kind, shape, b) in blobs.items():
        tensors[k] = {"type": kind, "shape": shape, "offset": len(body), "bytes": len(b)}
        body += b + b"\0" * (-len(b) % 4)
    head = json.dumps({"name": cfg["name"], "base": cfg["base"], "licence": "Apache-2.0", "dim": cfg["dim"],
                       "max_len": cfg["max_len"], "kv": bool(cfg.get("kv")), "temperature_by_kind": cfg["temperature_by_kind"],
                       "source_sha256": hashlib.sha256(raw).hexdigest(), "tensors": tensors},
                      separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    out = OUT / f"{cfg['name']}.bin"
    out.write_bytes(b"SPDW" + struct.pack("<II", 1, len(head)) + head + body)
    print(out.name, out.stat().st_size, "bytes, sha256", hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
