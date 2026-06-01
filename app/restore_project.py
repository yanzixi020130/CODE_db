import shutil
import tempfile
from pathlib import Path, PurePosixPath

from app.crypto_utils import decrypt_bytes
from app.db import get_conn


def _runtime_base_dir() -> Path:
    """选择优先的临时恢复根目录。"""
    dev_shm = Path("/dev/shm")
    if dev_shm.exists() and dev_shm.is_dir():
        return dev_shm / "secure_runtime"
    return Path(tempfile.gettempdir()) / "secure_runtime"


def _normalize_project_path(project_path: str) -> str:
    """规范化数据库中的项目路径。"""
    normalized = project_path.replace("\\", "/").strip("/")
    if not normalized:
        raise ValueError("project_path 不能为空")
    return normalized


def restore_project(project_path: str, keep: bool = False) -> str:
    """从数据库恢复指定小项目到临时目录，并返回恢复后的目录路径。"""
    normalized_project_path = _normalize_project_path(project_path)
    project_name = Path(normalized_project_path).name
    restored_path = _runtime_base_dir() / project_name

    if restored_path.exists():
        shutil.rmtree(restored_path)
    restored_path.mkdir(parents=True, exist_ok=True)

    rows = []
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT f.path, fc.content, fc.is_encrypted
                FROM files f
                INNER JOIN file_contents fc ON fc.file_id = f.id
                WHERE f.path LIKE %s
                ORDER BY f.path
                """,
                (normalized_project_path + "/%",),
            )
            rows = cur.fetchall()

    if not rows:
        if not keep:
            cleanup_project(str(restored_path))
        raise RuntimeError(f"数据库中没有找到项目文件：{normalized_project_path}")

    for file_path, content, is_encrypted in rows:
        relative_inside_project = PurePosixPath(file_path).relative_to(PurePosixPath(normalized_project_path))
        target_path = restored_path / relative_inside_project
        target_path.parent.mkdir(parents=True, exist_ok=True)

        if is_encrypted:
            output_content = decrypt_bytes(bytes(content))
        else:
            output_content = bytes(content)

        target_path.write_bytes(output_content)

    print(f"项目已恢复到：{restored_path}")
    return str(restored_path)


def cleanup_project(restored_path: str) -> None:
    """删除恢复出的临时项目目录。"""
    path = Path(restored_path)
    if path.exists():
        shutil.rmtree(path)
        print(f"已删除临时目录：{path}")
