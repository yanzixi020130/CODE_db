import argparse
import subprocess
import sys
from pathlib import Path


def run_project(project_path: str, entry_file: str, keep: bool = False, extra_args=None) -> int:
    """恢复项目并执行入口 Python 文件。"""
    from app.restore_project import cleanup_project, restore_project

    if extra_args is None:
        extra_args = []

    restored_path = restore_project(project_path, keep=keep)
    entry_path = Path(restored_path) / entry_file
    if not entry_path.exists():
        if not keep:
            cleanup_project(restored_path)
        raise FileNotFoundError(f"入口文件不存在：{entry_path}")

    command = [sys.executable, entry_file, *extra_args]
    try:
        result = subprocess.run(command, cwd=restored_path, check=False)
        if result.returncode != 0:
            raise RuntimeError(f"入口文件运行失败，返回码：{result.returncode}")
        return result.returncode
    finally:
        if not keep:
            cleanup_project(restored_path)


def parse_args() -> argparse.Namespace:
    """解析运行时命令行参数，支持 -- 后参数透传。"""
    parser = argparse.ArgumentParser(description="从数据库恢复 PINN4Science 小项目并运行")
    parser.add_argument("--project-path", required=True, help="数据库中的小项目路径")
    parser.add_argument("--entry-file", default="eval_main.py", help="恢复目录中的入口文件")
    parser.add_argument("--keep", action="store_true", help="运行结束后保留临时目录")
    parser.add_argument("extra_args", nargs=argparse.REMAINDER, help="传给入口文件的额外参数")
    args = parser.parse_args()

    if args.extra_args and args.extra_args[0] == "--":
        args.extra_args = args.extra_args[1:]
    return args


def main() -> None:
    """命令行入口。"""
    args = parse_args()
    run_project(
        project_path=args.project_path,
        entry_file=args.entry_file,
        keep=args.keep,
        extra_args=args.extra_args,
    )


if __name__ == "__main__":
    main()
