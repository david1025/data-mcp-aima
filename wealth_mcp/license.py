"""供应商签发的购买许可。后台不能扩大许可范围。"""

import base64
import json
from datetime import date
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, NoEncryption, PrivateFormat, PublicFormat, load_pem_private_key, load_pem_public_key,
)
from pydantic import BaseModel, Field

PACKAGES = ("product", "share", "nav", "disclosed_return", "evaluation", "customer")


class LicenseError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class LicenseDocument(BaseModel):
    customer: str = Field(min_length=1, max_length=120)
    issued_at: date
    expires_on: date
    tables: list[str] = Field(min_length=1)
    packages: list[str] = Field(min_length=1)
    signature: str = ""

    def allows_package(self, package: str) -> bool:
        return package in self.packages

    def allows_table(self, table: str) -> bool:
        return table in self.tables


def canonical_payload(document: dict) -> bytes:
    payload = {
        "customer": document["customer"],
        "issued_at": str(document["issued_at"]),
        "expires_on": str(document["expires_on"]),
        "tables": sorted(document["tables"]),
        "packages": sorted(document["packages"]),
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def generate_keypair() -> tuple[bytes, bytes]:
    private = Ed25519PrivateKey.generate()
    private_pem = private.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    public_pem = private.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    return private_pem, public_pem


def sign_document(document: dict, private_pem: bytes) -> dict:
    private = load_pem_private_key(private_pem, password=None)
    if not isinstance(private, Ed25519PrivateKey):
        raise LicenseError("许可签名需要 Ed25519 私钥")
    signed = dict(document)
    signed.pop("signature", None)
    for package in signed["packages"]:
        if package not in PACKAGES:
            raise LicenseError(f"未知数据包 {package}")
    signature = private.sign(canonical_payload(signed))
    signed["signature"] = base64.b64encode(signature).decode()
    return signed


def load_license(path: Path, public_key_path: Path, *, today: date) -> LicenseDocument:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        public = load_pem_public_key(public_key_path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise LicenseError("许可文件或公钥无法读取") from exc
    if not isinstance(public, Ed25519PublicKey):
        raise LicenseError("许可公钥不是 Ed25519")
    try:
        signature = base64.b64decode(raw["signature"])
        public.verify(signature, canonical_payload(raw))
        document = LicenseDocument.model_validate(raw)
    except (KeyError, InvalidSignature, ValueError) as exc:
        raise LicenseError("许可签名无效") from exc
    unknown = sorted(set(document.packages) - set(PACKAGES))
    if unknown:
        raise LicenseError("许可包含未知数据包：" + "、".join(unknown))
    if document.expires_on < document.issued_at:
        raise LicenseError("许可到期日早于签发日")
    if document.expires_on < today:
        raise LicenseError("许可已到期")
    return document
