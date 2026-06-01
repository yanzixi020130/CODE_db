# secure_pinn4science_runtime

最小可用 Python + PostgreSQL 系统，用于扫描整个 `PINN4Science` 文件夹，将目录结构、文件元信息和文件内容写入 PostgreSQL，并只对核心 Python 文件加密保存。运行时可以从数据库恢复指定小项目到临时目录，再执行入口文件。

## 功能范围

- 递归扫描 `PINN4Science`。
- 保存所有目录到 `folders` 表。
- 保存所有文件元信息到 `files` 表。
- 保存所有文件内容到 `file_contents` 表。
- `file.json` 只作为普通文件保存，不解析 JSON。
- 仅加密以下三类核心源码：
  - `eval_main.py`
  - `src/eval_single_file.py`
  - `src/train_single_file.py`
- 加密使用 `cryptography.Fernet`。
- `AES_KEY` 和 `DB_PASSWORD` 必须来自环境变量。
- 重复扫描使用 upsert 更新旧数据。
- 运行时恢复项目并使用 `subprocess` 执行入口文件。
- 默认运行后删除临时恢复目录，可用 `--keep` 保留。

## 环境变量

复制环境变量模板：

```bash
cp .env.example .env
```

生成 Fernet 密钥，并填入 `.env` 的 `AES_KEY`：

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

`.env` 示例：

```bash
DB_HOST=localhost
DB_PORT=15432
DB_NAME=PINN4Science
DB_USER=postgres
DB_PASSWORD=your_db_password
AES_KEY=your_fernet_key
```

## 本地运行

1. 安装依赖：

```bash
pip install -r requirements.txt
```

2. 启动 PostgreSQL：

```bash
docker compose up -d postgres
```

3. 初始化数据库：

```bash
python -m app.db
```

4. 扫描整个 `PINN4Science` 文件夹并上传数据库：

```bash
python -m app.scan_and_upload \
  --root-dir /data/PINN4Science
```

数据库中的路径会保存为 POSIX 风格相对路径，例如：

```text
PINN4Science/Fluid_Mechanics/cylinder_flow/eval_main.py
PINN4Science/Fluid_Mechanics/cylinder_flow/src/eval_single_file.py
PINN4Science/Fluid_Mechanics/cylinder_flow/src/train_single_file.py
```

5. 从数据库恢复并运行某个小项目：

```bash
python -m app.runtime \
  --project-path PINN4Science/Fluid_Mechanics/cylinder_flow \
  --entry-file eval_main.py
```

6. 调试模式保留恢复目录：

```bash
python -m app.runtime \
  --project-path PINN4Science/Fluid_Mechanics/cylinder_flow \
  --entry-file eval_main.py \
  --keep
```

7. 向入口文件透传额外参数：

```bash
python -m app.runtime \
  --project-path PINN4Science/Fluid_Mechanics/cylinder_flow \
  --entry-file eval_main.py \
  -- --mode quick --data simul
```

## Docker 运行

`docker-compose.yml` 会让 `secure-runtime` 容器使用 `DB_HOST=postgres` 和 `DB_PORT=5432` 连接同一个 compose 网络里的 PostgreSQL。`.env` 中的 `localhost:15432` 仍用于宿主机本地运行。

1. 启动 PostgreSQL：

```bash
docker compose up -d postgres
```

2. 初始化数据库：

```bash
docker compose run --rm secure-runtime python -m app.db
```

3. 扫描并上传：

```bash
docker compose run --rm secure-runtime python -m app.scan_and_upload --root-dir /data/PINN4Science
```

4. 恢复并运行：

```bash
docker compose run --rm secure-runtime python -m app.runtime --project-path PINN4Science/Fluid_Mechanics/cylinder_flow --entry-file eval_main.py
```

## 临时恢复目录

恢复目录优先使用：

```text
/dev/shm/secure_runtime/
```

如果 `/dev/shm` 不存在，则使用：

```text
/tmp/secure_runtime/
```

例如项目 `PINN4Science/Fluid_Mechanics/cylinder_flow` 会恢复到：

```text
/dev/shm/secure_runtime/cylinder_flow
```

## 数据库初始化

建表 SQL 位于：

```text
sql/init.sql
```

包含：

- `folders`
- `files`
- `file_contents`

`file_contents.file_id` 带有 `UNIQUE` 约束，重复扫描时会更新旧内容，不会无限插入新内容。
