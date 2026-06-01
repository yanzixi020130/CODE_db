import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional


SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "node_modules", ".idea", ".vscode"}
SKIP_FILES = {".DS_Store"}


@dataclass
class ScanStats:
    """记录扫描和入库统计信息。"""

    folders_count: int = 0
    files_count: int = 0
    encrypted_files_count: int = 0
    stored_files_count: int = 0
    skipped_count: int = 0


def to_posix_relative_path(path: Path, base_dir: Path) -> str:
    """将路径转换为相对于 base_dir 的 POSIX 风格路径。"""
    return path.relative_to(base_dir).as_posix()


def should_encrypt_file(relative_path: str) -> bool:
    """判断文件是否属于需要加密的核心 Python 源码。"""
    normalized = relative_path.replace("\\", "/")
    return (
        normalized.endswith("/eval_main.py")
        or normalized.endswith("/src/eval_single_file.py")
        or normalized.endswith("/src/train_single_file.py")
    )


def upsert_folder(cur, name: str, path: str, parent_id: Optional[int]) -> int:
    """插入或更新目录记录，并返回目录 id。"""
    cur.execute(
        """
        INSERT INTO folders (parent_id, name, path, updated_at)
        VALUES (%s, %s, %s, NOW())
        ON CONFLICT (path) DO UPDATE SET
            parent_id = EXCLUDED.parent_id,
            name = EXCLUDED.name,
            updated_at = NOW()
        RETURNING id
        """,
        (parent_id, name, path),
    )
    return cur.fetchone()[0]


def upsert_file(
    cur,
    folder_id: int,
    name: str,
    path: str,
    extension: str,
    is_code_file: bool,
    should_encrypt: bool,
) -> int:
    """插入或更新文件元信息，并返回文件 id。"""
    cur.execute(
        """
        INSERT INTO files (folder_id, name, path, extension, is_code_file, should_encrypt, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (path) DO UPDATE SET
            folder_id = EXCLUDED.folder_id,
            name = EXCLUDED.name,
            extension = EXCLUDED.extension,
            is_code_file = EXCLUDED.is_code_file,
            should_encrypt = EXCLUDED.should_encrypt,
            updated_at = NOW()
        RETURNING id
        """,
        (folder_id, name, path, extension, is_code_file, should_encrypt),
    )
    return cur.fetchone()[0]


def upsert_file_content(cur, file_id: int, content: bytes, is_encrypted: bool) -> None:
    """插入或更新文件内容，同一个 file_id 只保留一份内容。"""
    cur.execute(
        """
        INSERT INTO file_contents (file_id, content, is_encrypted, updated_at)
        VALUES (%s, %s, %s, NOW())
        ON CONFLICT (file_id) DO UPDATE SET
            content = EXCLUDED.content,
            is_encrypted = EXCLUDED.is_encrypted,
            updated_at = NOW()
        """,
        (file_id, content, is_encrypted),
    )


def scan_and_upload(root_dir: str) -> ScanStats:
    """递归扫描 PINN4Science 目录，并将目录、文件和内容写入数据库。"""
    from app.crypto_utils import encrypt_bytes
    from app.db import get_conn

    root_path = Path(root_dir).resolve()
    if not root_path.exists():
        raise FileNotFoundError(f"root-dir 不存在：{root_path}")
    if not root_path.is_dir():
        raise NotADirectoryError(f"root-dir 不是目录：{root_path}")

    base_dir = root_path.parent
    stats = ScanStats()
    folder_ids: Dict[str, int] = {}

    with get_conn() as conn:
        with conn.cursor() as cur:
            for current_root, dir_names, file_names in sorted_walk(root_path):
                current_path = Path(current_root)
                relative_folder_path = to_posix_relative_path(current_path, base_dir)

                if current_path == root_path:
                    parent_id = None
                else:
                    parent_relative_path = to_posix_relative_path(current_path.parent, base_dir)
                    parent_id = folder_ids[parent_relative_path]

                folder_id = upsert_folder(
                    cur=cur,
                    name=current_path.name,
                    path=relative_folder_path,
                    parent_id=parent_id,
                )
                folder_ids[relative_folder_path] = folder_id
                stats.folders_count += 1

                for skipped_dir in dir_names.skipped:
                    print(f"[skipped] {relative_folder_path}/{skipped_dir}")
                    stats.skipped_count += 1

                for file_name in file_names:
                    file_path = current_path / file_name
                    relative_file_path = to_posix_relative_path(file_path, base_dir)

                    if file_name in SKIP_FILES:
                        print(f"[skipped] {relative_file_path}")
                        stats.skipped_count += 1
                        continue

                    raw_content = file_path.read_bytes()
                    should_encrypt = should_encrypt_file(relative_file_path)
                    is_code_file = file_path.suffix == ".py" or should_encrypt
                    extension = file_path.suffix

                    if should_encrypt:
                        stored_content = encrypt_bytes(raw_content)
                        is_encrypted = True
                        stats.encrypted_files_count += 1
                        print(f"[encrypted] {relative_file_path}")
                    else:
                        stored_content = raw_content
                        is_encrypted = False
                        print(f"[stored] {relative_file_path}")

                    file_id = upsert_file(
                        cur=cur,
                        folder_id=folder_id,
                        name=file_name,
                        path=relative_file_path,
                        extension=extension,
                        is_code_file=is_code_file,
                        should_encrypt=should_encrypt,
                    )
                    upsert_file_content(cur, file_id, stored_content, is_encrypted)

                    stats.files_count += 1
                    stats.stored_files_count += 1

        conn.commit()

    print("扫描完成：")
    print(f"folders_count={stats.folders_count}")
    print(f"files_count={stats.files_count}")
    print(f"encrypted_files_count={stats.encrypted_files_count}")
    print(f"stored_files_count={stats.stored_files_count}")
    print(f"skipped_count={stats.skipped_count}")
    return stats


class FilteredDirs(list):
    """保存可继续扫描的目录，同时记录被跳过的目录。"""

    def __init__(self, values, skipped):
        super().__init__(values)
        self.skipped = skipped


def sorted_walk(root_path: Path):
    """以稳定顺序遍历目录，并过滤默认跳过的目录。"""
    for current_root, dir_names, file_names in __import__("os").walk(root_path):
        skipped_dirs = sorted(name for name in dir_names if name in SKIP_DIRS)
        dir_names[:] = sorted(name for name in dir_names if name not in SKIP_DIRS)
        file_names = sorted(file_names)
        yield current_root, FilteredDirs(dir_names, skipped_dirs), file_names


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(description="扫描 PINN4Science 文件夹并上传到 PostgreSQL")
    parser.add_argument("--root-dir", required=True, help="PINN4Science 根目录路径")
    return parser.parse_args()


def main() -> None:
    """命令行入口。"""
    args = parse_args()
    scan_and_upload(args.root_dir)


if __name__ == "__main__":
    main()
