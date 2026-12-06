#!/usr/bin/env python3
"""Create an atomic RSA-2048/SHA-256 signed catalog envelope."""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PUBLIC_KEY = ROOT / "keys" / "catalog_public.pem"
MAX_PAYLOAD_BYTES = 4 * 1024 * 1024
HEADER = b"PS3SCALE-SIGNED-CATALOG-V1\n"
ALGORITHM = b"algorithm=RSA-PKCS1-SHA256\n"


def canonical_manifest(payload: bytes) -> bytes:
    digest = hashlib.sha256(payload).hexdigest()
    return (
        "PS3SCALE-CATALOG-MANIFEST-V1\n"
        f"size={len(payload)}\n"
        f"sha256={digest}\n"
    ).encode("ascii")


def normalized_pem(value: bytes) -> bytes:
    return b"".join(value.split())


def sign_payload(payload: bytes, private_key_pem: str,
                 public_key_path: Path) -> bytes:
    if not payload or len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError(
            f"catalog payload must be 1..{MAX_PAYLOAD_BYTES} bytes"
        )
    if not private_key_pem.strip():
        raise ValueError("PS3SCALE_CATALOG_SIGNING_KEY_PEM is not set")
    if not public_key_path.is_file():
        raise ValueError(f"public key not found: {public_key_path}")

    key_path = None
    manifest_path = None
    signature_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix="ps3scale-signing-key-", delete=False
        ) as key_file:
            key_path = Path(key_file.name)
            os.chmod(key_path, 0o600)
            key_file.write(private_key_pem.strip().encode("ascii") + b"\n")

        with tempfile.NamedTemporaryFile(
            mode="wb", prefix="ps3scale-manifest-", delete=False
        ) as manifest_file:
            manifest_path = Path(manifest_file.name)
            manifest_file.write(canonical_manifest(payload))

        with tempfile.NamedTemporaryFile(
            mode="wb", prefix="ps3scale-signature-", delete=False
        ) as signature_file:
            signature_path = Path(signature_file.name)

        derived_public = subprocess.run(
            ["openssl", "pkey", "-in", str(key_path), "-pubout"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        expected_public = public_key_path.read_bytes()
        if normalized_pem(derived_public) != normalized_pem(expected_public):
            raise ValueError("signing private key does not match pinned public key")

        subprocess.run(
            [
                "openssl", "dgst", "-sha256", "-sign", str(key_path),
                "-out", str(signature_path), str(manifest_path),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        signature = signature_path.read_bytes()
        if len(signature) != 256:
            raise ValueError("catalog signing key must be RSA-2048")

        digest = hashlib.sha256(payload).hexdigest()
        envelope = (
            HEADER
            + ALGORITHM
            + f"size={len(payload)}\n".encode("ascii")
            + f"sha256={digest}\n".encode("ascii")
            + f"signature={signature.hex()}\n\n".encode("ascii")
            + payload
        )
        return envelope
    finally:
        for temporary in (key_path, manifest_path, signature_path):
            if temporary:
                try:
                    temporary.unlink()
                except FileNotFoundError:
                    pass


def atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=path.parent
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--public-key", type=Path, default=DEFAULT_PUBLIC_KEY)
    args = parser.parse_args()

    private_key = os.environ.get("PS3SCALE_CATALOG_SIGNING_KEY_PEM", "")
    payload = args.input.read_bytes()
    envelope = sign_payload(payload, private_key, args.public_key)
    atomic_write(args.output, envelope)
    print(
        f"Signed {args.input.name}: {len(payload)} payload bytes, "
        f"SHA-256 {hashlib.sha256(payload).hexdigest()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
