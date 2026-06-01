from pathlib import Path

import psycopg2
from psycopg2.extensions import connection

from app.config import settings


def get_conn() -> connection:
    """创建 PostgreSQL 数据库连接。"""
    return psycopg2.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )


def init_db() -> None:
    """读取并执行 sql/init.sql，初始化数据库表结构。"""
    project_root = Path(__file__).resolve().parents[1]
    init_sql_path = project_root / "sql" / "init.sql"
    if not init_sql_path.exists():
        raise FileNotFoundError(f"找不到初始化 SQL 文件：{init_sql_path}")

    sql_text = init_sql_path.read_text(encoding="utf-8")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql_text)
        conn.commit()

    print(f"数据库初始化完成：{settings.db_name}")


if __name__ == "__main__":
    init_db()
