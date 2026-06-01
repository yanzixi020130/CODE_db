import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    """保存数据库和加密配置。"""

    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    aes_key: str


def _get_required_env(name: str) -> str:
    """读取必填环境变量，缺失时给出明确错误。"""
    value = os.getenv(name)
    if value is None or value.strip() == "":
        raise RuntimeError(f"缺少必要环境变量：{name}")
    return value


def load_settings() -> Settings:
    """从环境变量加载配置，并转换端口类型。"""
    db_port_raw = os.getenv("DB_PORT", "5432")
    try:
        db_port = int(db_port_raw)
    except ValueError as exc:
        raise RuntimeError(f"DB_PORT 必须是整数，当前值为：{db_port_raw}") from exc

    return Settings(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=db_port,
        db_name=os.getenv("DB_NAME", "PINN4Science"),
        db_user=os.getenv("DB_USER", "postgres"),
        db_password=_get_required_env("DB_PASSWORD"),
        aes_key=_get_required_env("AES_KEY"),
    )


settings = load_settings()
