from cryptography.fernet import Fernet, InvalidToken

from app.config import settings


def _get_fernet() -> Fernet:
    """基于环境变量 AES_KEY 创建 Fernet 实例。"""
    try:
        return Fernet(settings.aes_key.encode("utf-8"))
    except Exception as exc:
        raise RuntimeError("AES_KEY 无效，请使用 Fernet.generate_key() 生成密钥") from exc


def encrypt_bytes(data: bytes) -> bytes:
    """加密 bytes 数据。"""
    return _get_fernet().encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    """解密 bytes 数据。"""
    try:
        return _get_fernet().decrypt(data)
    except InvalidToken as exc:
        raise RuntimeError("解密失败：AES_KEY 不匹配或密文已损坏") from exc
