#!/usr/bin/env python3
"""Volume 11: SHA-256 test vectors for tb_sec.sv, digests from Python's hashlib.
Writes build/sec_vec/{blocks,meta,digest}.hex: the padded 512-bit blocks of every message,
the block count per message, and the expected 256-bit digest per message."""
import hashlib, os, random, pathlib
out = pathlib.Path(__file__).resolve().parents[2] / "build" / "sec_vec"; out.mkdir(parents=True, exist_ok=True)
rng = random.Random(11)
msgs = [b"", b"abc", b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"]   # FIPS 180-4 examples
msgs += [bytes([0x61]) * n for n in (55, 56, 63, 64, 119, 120)]                        # padding boundaries
msgs += [bytes(rng.randrange(256) for _ in range(rng.randrange(0, 300))) for _ in range(250)]
def pad(m):
    L = len(m) * 8
    m = m + b"\x80" + b"\x00" * ((55 - len(m)) % 64) + L.to_bytes(8, "big")
    assert len(m) % 64 == 0
    return [m[i:i + 64] for i in range(0, len(m), 64)]
B, M, D = [], [], []
for m in msgs:
    bl = pad(m); B += [b.hex() for b in bl]; M.append(f"{len(bl):04x}"); D.append(hashlib.sha256(m).hexdigest())
(out / "blocks.hex").write_text("\n".join(B) + "\n")
(out / "meta.hex").write_text("\n".join(M) + "\n")
(out / "digest.hex").write_text("\n".join(D) + "\n")
print(f"{len(msgs)} messages, {len(B)} blocks")
