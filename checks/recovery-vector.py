#!/usr/bin/env python3
"""Check the public aFile managing-device recovery vector with Python and OpenSSL."""
import argparse
import base64
import hashlib
import hmac
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def raw(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def mac(key, message):
    return hmac.digest(key, message, "sha256")


def first_block(prk, info):
    return mac(prk, info + b"\x01")


def p256_public(seed):
    suite = b"HPKE-v1KEM\x00\x10"
    prk = mac(b"", suite + b"dkp_prk" + seed)
    order = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
    for counter in range(256):
        scalar = first_block(prk, b"\x00\x20" + suite + b"candidate" + bytes([counter]))
        if 0 < int.from_bytes(scalar, "big") < order:
            # SEC1 private key with the named P-256 curve. OpenSSL computes the public point.
            der = bytes.fromhex("30310201010420") + scalar + bytes.fromhex("a00a06082a8648ce3d030107")
            return subprocess.run(["openssl", "ec", "-inform", "DER", "-pubout", "-outform", "DER"],
                                  input=der, capture_output=True, check=True).stdout
    raise ValueError("Unable to derive a P-256 scalar")


def integer(value):
    value = value.lstrip(b"\x00") or b"\x00"
    if value[0] & 0x80:
        value = b"\x00" + value
    return bytes([2, len(value)]) + value


def verify(vector):
    salt = hashlib.sha256(compact(["afile-manager-recovery/1", vector["origin"], vector["manager"]])).digest()
    prk = mac(salt, raw(vector["offline"]))
    box_spki = p256_public(first_block(prk, b"snapshot recipient"))
    proof_spki = p256_public(first_block(prk, b"manager replacement signature"))
    if box_spki[-65:] != raw(vector["descriptor"]["box"]) or proof_spki != raw(vector["descriptor"]["proof"]):
        raise ValueError("Public recovery keys differ")
    signature = raw(vector["signature"])
    if len(signature) != 64:
        raise ValueError("Expected two 32-byte signature components")
    components = integer(signature[:32]) + integer(signature[32:])
    with TemporaryDirectory() as tmp:
        spki = Path(tmp, "public.pem")
        spki.write_bytes(subprocess.run(["openssl", "pkey", "-pubin", "-inform", "DER", "-pubout"],
                                        input=proof_spki, capture_output=True, check=True).stdout)
        sig = Path(tmp, "signature.der")
        sig.write_bytes(bytes([0x30, len(components)]) + components)
        subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(spki), "-signature", str(sig)],
                       input=compact(vector["message"]), capture_output=True, check=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("vector", nargs="?", type=Path,
                     default=Path(__file__).resolve().parents[1] / "spec/0.2/device-recovery-vector.json")
    verify(json.loads(cli.parse_args().vector.read_text()))
    print("Recovery public keys and the bound replacement signature match the published vector.")
