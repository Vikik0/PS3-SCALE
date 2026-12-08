#!/usr/bin/env python3
"""Offline tests for catalog envelope signing and key-pair enforcement."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIGNER = ROOT / "scripts" / "sign_catalog.py"


class CatalogSigningTests(unittest.TestCase):
    def run_openssl(self, *args: str) -> bytes:
        return subprocess.run(
            ["openssl", *args], check=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ).stdout

    def test_sign_and_verify_envelope(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ps3scale-sign-test-") as temp:
            root = Path(temp)
            private_key = root / "private.pem"
            public_key = root / "public.pem"
            source = root / "catalog.payload"
            output = root / "catalog.signed"
            signature_file = root / "signature.bin"
            manifest_file = root / "manifest.txt"

            self.run_openssl(
                "genpkey", "-algorithm", "RSA",
                "-pkeyopt", "rsa_keygen_bits:2048",
                "-out", str(private_key),
            )
            self.run_openssl(
                "pkey", "-in", str(private_key), "-pubout",
                "-out", str(public_key),
            )
            payload = b"# signed test catalog\nBLUS30464\t01.05\n"
            source.write_bytes(payload)
            environment = dict(os.environ)
            environment["PS3SCALE_CATALOG_SIGNING_KEY_PEM"] = (
                private_key.read_text(encoding="ascii")
            )
            subprocess.run(
                [
                    sys.executable, str(SIGNER),
                    "--input", str(source), "--output", str(output),
                    "--public-key", str(public_key),
                ],
                check=True, env=environment, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            envelope = output.read_bytes()
            header, signed_payload = envelope.split(b"\n\n", 1)
            lines = header.splitlines()
            self.assertEqual(lines[0], b"PS3SCALE-SIGNED-CATALOG-V1")
            self.assertEqual(lines[1], b"algorithm=RSA-PKCS1-SHA256")
            self.assertEqual(lines[2], f"size={len(payload)}".encode())
            digest = hashlib.sha256(payload).hexdigest()
            self.assertEqual(lines[3], f"sha256={digest}".encode())
            self.assertEqual(signed_payload, payload)

            signature = bytes.fromhex(lines[4].split(b"=", 1)[1].decode())
            signature_file.write_bytes(signature)
            manifest_file.write_bytes(
                b"PS3SCALE-CATALOG-MANIFEST-V1\n"
                + f"size={len(payload)}\nsha256={digest}\n".encode()
            )
            self.run_openssl(
                "dgst", "-sha256", "-verify", str(public_key),
                "-signature", str(signature_file), str(manifest_file),
            )

    def test_wrong_private_key_is_rejected_without_replacing_output(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ps3scale-sign-mismatch-") as temp:
            root = Path(temp)
            private_key = root / "private.pem"
            other_private = root / "other.pem"
            public_key = root / "public.pem"
            source = root / "catalog.payload"
            output = root / "catalog.signed"
            self.run_openssl(
                "genpkey", "-algorithm", "RSA",
                "-pkeyopt", "rsa_keygen_bits:2048",
                "-out", str(private_key),
            )
            self.run_openssl(
                "genpkey", "-algorithm", "RSA",
                "-pkeyopt", "rsa_keygen_bits:2048",
                "-out", str(other_private),
            )
            self.run_openssl(
                "pkey", "-in", str(private_key), "-pubout",
                "-out", str(public_key),
            )
            source.write_bytes(b"catalog payload\n")
            output.write_bytes(b"previous signed catalog")
            environment = dict(os.environ)
            environment["PS3SCALE_CATALOG_SIGNING_KEY_PEM"] = (
                other_private.read_text(encoding="ascii")
            )
            result = subprocess.run(
                [
                    sys.executable, str(SIGNER),
                    "--input", str(source), "--output", str(output),
                    "--public-key", str(public_key),
                ],
                env=environment, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_bytes(), b"previous signed catalog")


if __name__ == "__main__":
    unittest.main()
