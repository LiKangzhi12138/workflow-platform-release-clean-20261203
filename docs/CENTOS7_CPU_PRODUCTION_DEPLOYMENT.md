# CentOS 7 CPU 发布准备（2026-10-18）

## 结论与边界

本地已经由用户完成六服务 CPU Docker 启动、Healthy 和前端人工验收；YOLO / InternImage 已在 Linux CPU 容器经正式 HTTP API 使用真实 Global Weights 推理。本报告仅对现有文件做静态检查，并准备服务器配置；**没有连接目标服务器、运行 Docker、执行 SQL、构建镜像或提交 Git**。服务器适配尚未通过现场验证。

拟用目录 `/home/workflow-platform-prod`、项目名 `workflow-platform-cpu-prod`。目标机此前报告双 Intel Xeon Gold 5218、约 125 GiB 内存、Docker 20.10.16、独立 `docker-compose` 2.27.0、`/home` 约 944 GiB 可用且 Docker Data Root 在 `/home/dockerData/lib`；这些信息部署前必须重新核对。CentOS 7 已停止维护，需由运维确认隔离、补丁与安全维护策略。[CentOS 生命周期](https://www.centos.org/centos-linux/)

**上线门槛**：当前基础 SQL 包含 `DROP TABLE`，且单独执行后缺少 `model_definition` 等迁移与一个受控 SERVER 账号；本轮不自动运行它。`/api/auth/register` 仍公开且接受请求中的角色字段，不能在未修正或受控隔离前直接对公网开放。服务器 Compose 只把 Gateway 绑定到 `127.0.0.1`，先用 SSH 隧道验收。完整新库迁移顺序和 SERVER 初始化必须经过专门审查与批准，不能用本文件命令代替。

## 发布范围与配置

| 类别 | 文件 / 内容 | 处理 |
|---|---|---|
| 生产配置 | `docker-compose.cpu.prod.yml`、`.env.cpu-prod.template` | 新增；独立于本地 `docker-compose.cpu.yml` 和原 GPU `docker-compose.yml` |
| 五个自建镜像 | Gateway、Java、Python、YOLO CPU、InternImage CPU | 从本地已验收的 Linux amd64 容器对应镜像按 ID 标记为同一 `CPU_RELEASE_TAG`，导出镜像包；镜像包不进 Git |
| MySQL 镜像 | 从本地 `mysql:8.4` 的真实 ID 标记为本项目 `workflow-platform/mysql:CPU_RELEASE_TAG` | 一并导出、传输并核对架构与镜像 ID；不覆盖服务器已有的 `mysql:8.4` 标签 |
| 服务器持久化 | `/home/workflow-platform-prod/data/mysql`、`data/storage` | 新目录，分别供 MySQL 和 Java/Python；Runtime 对 storage 只读；两项资产都要独立备份 |
| 正式源码 | 前端、Java、Python、两个 Runtime、Dockerfile、依赖锁定文件、SQL/Model Definition | 保留在 Git 发布提交中；镜像部署不需要把整个工作区复制到服务器 |
| 不发布 | `.env.cpu-local`、`.env.cpu-prod`、`.runtime/`、数据库目录/备份、模型权重、数据集、上传文件、`zhongjianchanwu/`、日志及实验图片 | 本地保留，绝不放进 Git 或镜像包；如业务需要，单独受控迁移 |
| 文档和脚本 | CPU 验证报告、冒烟脚本、实验工具 | 可作为测试证据入 Git，非服务器启动所需；历史 Stage 报告逐份审查 |

生产 Compose 为六服务单文件、仅引用镜像，不合并 GPU Compose。没有 `gpus`、`build`、固定容器名、宿主机 MySQL/Java/Python/Runtime 端口；Nginx `/api` 转发 `service-java:8080`，Java 使用 `service-python:8000`，Python 使用 `yolo-runtime:8010` 和 `internimage-runtime:8020`，回调为 `service-java:8080`。Java/Python 共享 `/opt/workflow-platform/storage`；Runtime 只读挂载。数据库、回调密钥由服务器私有 `.env.cpu-prod` 插值；该文件不放进各容器的通用 `env_file`，避免把 MySQL root 密码传给应用容器。生产文件没有自动执行数据库初始化脚本。Gateway 镜像必须是在本地以 `VITE_API_BASE_URL=/api` 构建并验收的同一镜像。

`.gitignore` 当前排除 `.env.*`、保留 `*.template`；`.dockerignore` 当前排除 `.env.*`、`.runtime`、`backup` 和 `zhongjianchanwu`。真实密钥和模型资产不应复制进 Docker build context；镜像交付时直接导出已有镜像，不在服务器构建。

## CentOS 7 兼容检查

| 项目 | 本地静态结果 | 服务器通过标准 |
|---|---|---|
| Compose 2.27 | 生产 YAML 六服务、镜像模式、`platform: linux/amd64`、`pull_policy: never`、`depends_on: service_healthy`、bind `create_host_path: false` / `selinux: z,Z` | 现场 `docker-compose ... config --quiet` 成功；`up` 不拉取、不构建其他项目。Compose 当前规范支持这些字段，但 2.27 实机解析未测。[Compose 服务规范](https://docs.docker.com/reference/compose-file/services/) |
| Docker 20.10 / 镜像 | 本地 Linux Docker 已运行；本轮不验证旧 Engine 加载 | 六镜像 `linux/amd64`，服务器 `docker load`、`docker image inspect`、容器实际启动成功；勿在旧 Engine 使用较新 `docker load --platform` 参数。[镜像保存](https://docs.docker.com/reference/cli/docker/image/save/) / [加载](https://docs.docker.com/reference/cli/docker/image/load/) |
| 宿主内核与磁盘 | 容器带 Python/Java/C 库，宿主不需要同版本 glibc；共享内核仍是风险 | 核对内核、Docker Root Dir 位于 `/home`、OverlayFS/XFS `d_type`、SELinux、`/` 与 `/home` 空间。CentOS/RHEL OverlayFS 有内核与底层文件系统要求。[Docker OverlayFS](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/) |
| CPU 推理 | 两个 CPU Dockerfile 无 NVIDIA 基础镜像或 GPU 设备；InternImage 镜像装有 `libgl1`、headless OpenCV、Python DCNv3 | 健康接口 `runtimeReady=true`、`runtimeDevice=cpu`；真实权重 strict load、实际业务推理、时延和 RSS 现场复核 |
| 网络/权限 | 只有 Gateway 绑定回环；无已有项目容器名复用；MySQL 在项目网络内 | 选定未占用端口；检查项目名、目录、其他容器、SELinux bind mount、容器 UID 写权限；六项 Healthy 与服务间回调成功 |
| Windows/Linux 差异 | 服务器 Compose 使用绝对 Linux 路径；服务器不执行 Windows 脚本 | 若将来改为服务器构建，核对 `.sh` LF 换行、执行权限和完整构建上下文；本次镜像交付无此依赖 |

容器默认没有足以保护其他项目的自动资源上限；先核对现有 CPU/内存负载和磁盘余量，再给项目设置经测量的资源配额。重型推理并发受 CPU Runtime 配置约束，但服务器上仍要观察峰值 RSS。[Docker 资源约束](https://docs.docker.com/engine/containers/resource_constraints/)

## 镜像与数据路线

**优先 B：本地已验证的 Docker Desktop Linux amd64 镜像按 ID 打标签、`docker image save`，传输校验 SHA-256 后在服务器 `docker load`。** 原因是六项服务已本地验收，而服务器网络未知；MySQL 官方镜像也必须放入同一包。旧 Docker 能否加载本地导出的具体镜像，要以现场加载与运行结果为准。[MySQL 官方镜像](https://hub.docker.com/_/mysql/)

A：服务器直接构建需要 Node/npm、Maven、PyPI、PyTorch CPU index、apt 和各基础镜像网络；成本和失败面更大。只有当镜像加载不兼容，且服务器网络/缓存可用时，再审批采用 A。禁止把 Windows Docker 的 MySQL 原始数据目录直接拷到 CentOS。若批准迁移业务数据，用 MySQL 逻辑备份（例如 `mysqldump --single-transaction --quick`）和一致时间点的 storage 资产副本；同时核对 DB 中模型/数据集路径、Manifest 与权重关联。目标当前计划为**新库**，不默认迁移任何历史工作流或资产。[MySQL 8.4 mysqldump](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html)

新库方案必须先审查 `docs/sql/000_init_workflow_platform_schema.sql`、`docs/sql/20*.sql`、`docs/weights-protocol/STAGE1B_SQL.sql`、`STAGE5A_SQL.sql`，生成可重复验证的 MySQL 8.4 迁移及唯一 SERVER 初始化方案。基础脚本含 `DROP TABLE`，仅限已确认空库；不能盲目对已有库运行。部分迁移含 `ADD COLUMN IF NOT EXISTS`，需在目标 MySQL 上先验证语法与已有 schema。空库初始账号、密码哈希和角色权限也需单独处理。本轮**未形成已验证的新库初始化包**，这是六服务完整业务上线的明确阻塞。

## 后续人工操作顺序（本轮均未执行）

以下命令分为 Windows PowerShell 和 CentOS 7 Bash。先填写实际 SSH 用户、未占用的回环端口、镜像标签与密钥；命令不会删除任何其他 Docker 项目。所有 `docker-compose` 指独立可执行文件，不是 `docker compose`。[Compose standalone](https://docs.docker.com/compose/install/standalone/)

### 1. 服务器只读核验（Bash）

```bash
cat /etc/centos-release
uname -m; uname -r
docker version
docker-compose version
docker info --format 'root={{.DockerRootDir}} driver={{.Driver}} arch={{.Architecture}}'
docker info | grep -E 'Backing Filesystem|Supports d_type|Cgroup Driver'
df -h / /home /home/dockerData/lib
findmnt -T /home
getenforce
ss -lntp
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker ps -a --filter label=com.docker.compose.project=workflow-platform-cpu-prod
docker network ls
docker volume ls
```

确认 `x86_64`、Docker Root Dir 仍在 `/home/dockerData/lib`、无同名 Compose 项目、选定的本机端口未占用、SELinux/存储驱动可用于绑定目录，且 `/` 不会被镜像临时文件填满。若任何项不符，先停止部署并调整方案；不要更改已有项目或 Docker 全局配置。

### 2. 创建独立目录（Bash），然后本地封装镜像（PowerShell）

仅在确认 `/home/workflow-platform-prod` 未被占用后执行；若已存在先检查其用途，不能覆盖：

```bash
test ! -e /home/workflow-platform-prod || { echo 'target exists; inspect before continuing' >&2; exit 1; }
sudo install -d -m 0750 -o "$USER" -g "$(id -gn)" /home/workflow-platform-prod
install -d -m 0750 /home/workflow-platform-prod/releases
install -d -m 0700 /home/workflow-platform-prod/data/mysql
install -d -m 0750 /home/workflow-platform-prod/data/storage
```

在本地 PowerShell 中，以下操作只增加镜像标签和忽略的发布 tar，不启动/停止容器。确认当前本地六服务为此前验收通过的实例，再运行：

```powershell
Set-Location D:\workspace\workflow-platform
$releaseTag = 'cpu-20261018-rc1'
$composeArgs = @('compose','--env-file','.env.cpu-local','-f','docker-compose.cpu.yml')
$services = @('gateway','service-java','service-python','yolo-runtime','internimage-runtime')
$refs = @()
foreach ($svc in $services) {
  $cid = (& docker @composeArgs ps -a -q $svc).Trim()
  if (-not $cid) { throw "No tested container for $svc" }
  $id = (& docker inspect --format '{{.Image}}' $cid).Trim()
  $platform = (& docker image inspect --format '{{.Os}}/{{.Architecture}}' $id).Trim()
  if ($platform -ne 'linux/amd64') { throw "$svc platform: $platform" }
  $ref = "workflow-platform/${svc}:$releaseTag"
  docker image inspect $ref *> $null
  if ($LASTEXITCODE -eq 0) { throw "Release tag already exists: $ref; choose a new tag" }
  docker image tag $id $ref
  $refs += $ref
  Write-Output "$svc $id $ref"
}
$mysqlPlatform = (& docker image inspect --format '{{.Os}}/{{.Architecture}}' mysql:8.4).Trim()
if ($mysqlPlatform -ne 'linux/amd64') { throw "mysql platform: $mysqlPlatform" }
$mysqlRef = "workflow-platform/mysql:$releaseTag"
docker image inspect $mysqlRef *> $null
if ($LASTEXITCODE -eq 0) { throw "Release tag already exists: $mysqlRef; choose a new tag" }
docker image tag mysql:8.4 $mysqlRef
$refs += $mysqlRef
Write-Output "mysql $(& docker image inspect --format '{{.Id}}' mysql:8.4) $mysqlRef"
New-Item -ItemType Directory -Force .runtime\cpu-release | Out-Null
$archive = ".runtime\cpu-release\workflow-$releaseTag.tar"
docker image save -o $archive @refs
$hash = (Get-FileHash -Algorithm SHA256 $archive).Hash.ToLowerInvariant()
$leaf = Split-Path -Leaf $archive
[System.IO.File]::WriteAllText((Join-Path (Get-Location).Path ".runtime\cpu-release\$leaf.sha256"), "$hash  $leaf`n", [System.Text.Encoding]::ASCII)
Write-Output "$hash  $leaf"
```

记录五个自建镜像 ID、MySQL 镜像 ID 和 tar 的 SHA-256；检查 tar 体积，确认传输目标 `/home` 足够。镜像标签使用已验证容器的真实 image ID，避免意外打包其他版本。导出文件保持在 `.runtime/`，不加入 Git。

### 3. 上传、校验、加载（PowerShell → Bash）

PowerShell 中把 SSH 用户替换为真实账号；只上传镜像包、Compose 和无密钥模板。本次不传本地 `.env.cpu-local`、数据库或模型资产：

```powershell
$remoteUser = '<实际 SSH 用户>'
$remote = "${remoteUser}@deploy.example.invalid:/home/workflow-platform-prod/"
scp .runtime\cpu-release\workflow-cpu-20261018-rc1.tar .runtime\cpu-release\workflow-cpu-20261018-rc1.tar.sha256 docker-compose.cpu.prod.yml .env.cpu-prod.template $remote
```

服务器 Bash 中校验传输摘要：

```bash
cd /home/workflow-platform-prod
ARCHIVE=releases/workflow-cpu-20261018-rc1.tar
mv -- workflow-cpu-20261018-rc1.tar "$ARCHIVE"
mv -- workflow-cpu-20261018-rc1.tar.sha256 releases/
(cd releases && sha256sum -c workflow-cpu-20261018-rc1.tar.sha256) || exit 1
for svc in gateway service-java service-python yolo-runtime internimage-runtime mysql; do
  if docker image inspect "workflow-platform/$svc:cpu-20261018-rc1" >/dev/null 2>&1; then
    echo "release tag already exists for $svc; inspect before loading" >&2
    exit 1
  fi
done
docker load -i "$ARCHIVE"
for svc in gateway service-java service-python yolo-runtime internimage-runtime mysql; do
  docker image inspect "workflow-platform/$svc:cpu-20261018-rc1" --format '{{.Os}}/{{.Architecture}} {{.Id}}' || exit 1
done
```

六个检查结果都应为 `linux/amd64`；加载失败、镜像 ID 不符或根分区空间不足时停止，不清理服务器原有镜像。旧 Engine 不使用 `docker load --platform`。

### 4. 配置、Compose 解析和数据准备（Bash）

```bash
cd /home/workflow-platform-prod
umask 077
cp -- .env.cpu-prod.template .env.cpu-prod
chmod 600 .env.cpu-prod
vi .env.cpu-prod
# 填入现场确认未占用的 PUBLIC_HTTP_PORT、两个不同的 MySQL 密码、回调密钥。
# MYSQL_PASSWORD 同时供 MySQL 与 Java 使用；不要把密钥贴到终端日志或工单。
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml config --quiet
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml config --services
```

只要解析错误、缺变量、路径错误或服务不是六项，就停止。不要打印完整 `config`，它可能展开密钥。Compose env 插值可能解释 `$`；填写随机密钥时需按 Compose 规则转义，优先使用不含 `$`、换行的长随机值。[Compose 变量插值](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)

### 5. 数据库审批关口（Bash，批准后执行）

先由数据库负责人决定 **A：新空库与经审核的完整 schema/Model Definition/唯一 SERVER seed**，或 **B：另行批准的逻辑迁移**。新库优先；未经审查的 SQL 不能执行。生产 Compose 不自动运行初始化 SQL，因此可先启动独立 MySQL 容器并核实 Healthy：

```bash
cd /home/workflow-platform-prod
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml up -d mysql
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml ps mysql
```

待正式 SQL 脚本在隔离 MySQL 8.4 上通过语法、表结构、Model Definition 和账号权限核验后，由负责人执行并留存备份/审批记录。不得用 `DROP TABLE` 脚本覆盖已有数据；也不要复制 Windows MySQL 原始卷。若选 B，按业务一致时间点制作逻辑 SQL 备份和 storage 快照，并校验上传权重、Manifest、数据集、验证结果及数据库路径引用后再恢复。**本报告没有提供未经验证的破坏性 SQL 命令。**

### 6. 六服务启动与健康验收（Bash）

数据库 schema 与账号关口通过之后：

```bash
cd /home/workflow-platform-prod
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml up -d
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml ps
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml logs --tail=100 gateway service-java service-python yolo-runtime internimage-runtime mysql
# 将下面端口替换成 .env.cpu-prod 中现场填写的 PUBLIC_HTTP_PORT：
curl -fsS http://127.0.0.1:<实际端口>/healthz
curl -fsS http://127.0.0.1:<实际端口>/api/health
curl -fsS http://127.0.0.1:<实际端口>/api/health/python
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml exec -T yolo-runtime python -c "import json,urllib.request; print(json.load(urllib.request.urlopen('http://127.0.0.1:8010/internal/runtime/health'))['runtimeDevice'])"
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml exec -T internimage-runtime python -c "import json,urllib.request; print(json.load(urllib.request.urlopen('http://127.0.0.1:8020/internal/runtime/health'))['runtimeDevice'])"
```

六项应 Healthy、三个 HTTP 检查成功、两项设备均为 `cpu`；失败只看本项目日志和挂载/权限/内存状态，不动其他项目。主机不发布 3306、8080、8000、8010、8020。

### 7. 浏览器人工业务验收与回滚

从 Windows PowerShell 建隧道（用真实账号、现场端口替换占位符），保持终端打开，浏览器访问 `http://127.0.0.1:18082`：

```powershell
ssh -L 18082:127.0.0.1:<服务器实际端口> <实际 SSH 用户>@deploy.example.invalid
```

按已批准的测试账号与资产范围执行登录、CLIENT 创建 YOLO / InternImage 工作流、上传多客户端权重、FedAvg、SERVER 验证，检查任务状态、严格权重加载、模型资产、三类分割/检测框、指标及图片。新库若没有历史权重和数据集，需要由用户提供或重新上传经许可的正式测试资产；仅六服务 Healthy 不能代表完整联邦业务通过。观察 Java/Python/Runtime 日志、存储目录和容器 RSS，不在公网开放注册入口。

故障时先保存本项目日志和版本/镜像 ID。只停止本项目：

```bash
cd /home/workflow-platform-prod
docker-compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml stop
```

不要使用 `down -v`、`docker system prune` 或删除数据目录。镜像回滚只能使用预留的上一版镜像标签和对应 Compose/环境文件；数据库结构或业务记录变化需使用独立、已验证的逻辑备份恢复方案，不能靠换镜像自动回滚。[Compose 启动与依赖](https://docs.docker.com/compose/how-tos/startup-order/)

## Git 发布建议与当前遗留

当前分支 `feature/cpu-runtime-20261017`，HEAD 仍为快照 `3f1b3b1`，工作区已有大量用户开发修改和未跟踪文件；本轮未暂存、提交、切分支或丢弃。提交前逐份复核差异和敏感信息，**白名单暂存**生产 Compose、模板、两 CPU Dockerfile、`service-internimage-runtime/requirements.cpu.txt`、两 Runtime CPU 设备/健康/权重加载代码与必要测试、Python Runtime Profile/协议兼容代码与测试，以及本报告。候选路径：

```text
docker-compose.cpu.yml
docker-compose.cpu.prod.yml
.env.cpu-prod.template
.dockerignore
.gitignore
service-yolo-runtime/Dockerfile.cpu
service-yolo-runtime/app/main.py
service-yolo-runtime/app/runtime_device.py
service-yolo-runtime/app/runtime_probe.py
service-yolo-runtime/app/schemas.py
service-yolo-runtime/app/weights_validation.py
service-yolo-runtime/certify_runtime.py
service-yolo-runtime/tests/test_runtime.py
service-internimage-runtime/Dockerfile.cpu
service-internimage-runtime/requirements.cpu.txt
service-internimage-runtime/app/cpu_compat.py
service-internimage-runtime/app/runtime_device.py
service-internimage-runtime/app/model_template.py
service-internimage-runtime/app/runtime_probe.py
service-internimage-runtime/app/schemas.py
service-internimage-runtime/app/weights_validation.py
service-internimage-runtime/tests/test_cpu_mode.py
service-python/app/schemas/model_protocol.py
service-python/app/services/runtime_capability_probe.py
service-python/app/services/runtime_profile_registry.py
service-python/tests/test_internimage_runtime_registry.py
service-python/tests/test_model_definition_registry.py
docs/CENTOS7_CPU_PRODUCTION_DEPLOYMENT.md
```

独立 CPU 实验工具、HTTP 冒烟脚本和 CPU 实测报告可另作为证据提交，但非生产容器必需；原 GPU Dockerfile、Compose、正式业务源码及锁文件仍随仓库保留。历史诊断报告和两批归档资料按长期价值逐项决定，不能因未跟踪就忽略正式源码。提交前执行 `git diff --check`、`git diff --cached --name-status`、`git diff --cached --check`，审查暂存树中没有 `.env.cpu-local`、真实权重/数据集、SQL 业务备份及临时归档。**本轮不自动提交或推送。**

未解决阻塞：目标服务器版本/端口/SELinux/资源未现场检查；Compose 2.27 与 Docker 20.10 加载运行尚未实测；新库完整迁移与受控 SERVER 初始化尚未审核；公开注册角色权限不适合直接暴露。所有结论以现场检查和最终业务验收为准。
