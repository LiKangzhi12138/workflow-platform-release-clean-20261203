# workflow-platform 恢复指南

本归档源自原项目最新本地工作区。历史部署记录和项目维护者确认，CentOS 7 CPU 环境已跑通 YOLO 和 InternImage 联邦学习与验证。归档静态核对了源码、Docker 构建输入、Compose、模板、测试和 SQL；实际冷启动、真实服务器配置及镜像与源码的逐字节对应关系仍待验证。

## 1. 克隆与 Windows 环境

新私有 GitHub 仓库建立并确认地址后，按以下方式克隆。

```powershell
git clone --branch main git@github.com:OWNER/PRIVATE_REPOSITORY.git workflow-platform
Set-Location -LiteralPath .\workflow-platform
Copy-Item -LiteralPath .env.cpu-local.template -Destination .env.cpu-local
```

Windows 容器构建需 Git、PowerShell、可运行 Linux 容器的 Docker Desktop 与 Compose。裸跑开发需按模块准备 JDK 21 与 Maven、Node 22 与 npm、Python 3.11。构建机还须能访问基础镜像、npm/Maven/Python 包、APT 和 PyTorch wheel 来源，离线环境须准备缓存或镜像源。

在新建的 `.env.cpu-local` 中替换所有凭据占位值，MySQL 应用密码与 root 密码使用不同值，Java 数据源密码与 MySQL 应用密码使用同一个值。CPU 模板默认绑定回环，数据置于 `.runtime/cpu-local/`。准备复制已有 Windows 本地数据时，可使用 `scripts/prepare_cpu_local_clone.ps1`。使用前应停止源栈写入，并确认目标环境文件和目录尚未存在。空环境使用模板即可。

`.env.local-server.example` 供 `start-local-server.ps1` 使用。首次调用会生成 `.env.local-server` 后退出，填写配置后再调用。该入口默认使用标准 Compose；若需要两个 GPU Runtime，需显式使用 `--profile model-runtime`。GPU 依赖支持 CUDA 的设备、容器 GPU 支持及兼容的 Compose 版本。参见 [Windows 本地运行](README_LOCAL_SERVER.md)。

## 2. 配置项

| 配置 | 用途 |
|---|---|
| `ENV_FILE_PATH`、`COMPOSE_PROJECT_NAME` | 本地业务容器读取的私有环境文件与栈名称 |
| `MYSQL_DATABASE`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_ROOT_PASSWORD` | 库名、应用账号与 MySQL 初始化凭据 |
| `SPRING_DATASOURCE_URL`、`SPRING_DATASOURCE_USERNAME`、`SPRING_DATASOURCE_PASSWORD` | Java 数据库连接。生产 Compose 复用 `MYSQL_USER` 和 `MYSQL_PASSWORD`，默认连接 `mysql:3306` |
| `PYTHON_CALLBACK_SECRET` | Java 与 Python 共享的回调凭据 |
| `HOST_STORAGE_ROOT`、`HOST_MYSQL_DATA_ROOT`、`WORKFLOW_STORAGE_ROOT` | 宿主机应用数据、宿主机 MySQL 数据及容器内共享挂载；Java、Python 与两个 Runtime 必须看到同一应用存储 |
| `PUBLIC_HTTP_BIND_IP`、`PUBLIC_HTTP_PORT`、`MYSQL_HOST_BIND_IP`、`MYSQL_HOST_PORT` | 本地监听与映射端口。CPU 生产 Compose 的 HTTP 绑定回环，数据库不对宿主机发布端口 |
| `CPU_RELEASE_TAG`、`VITE_API_BASE_URL`、`VITE_API_TIMEOUT_MS` | 生产镜像标签与前端构建参数。生产 Gateway 使用 `/api` |
| `NGINX_SERVER_NAME`、`SESSION_COOKIE_*`、`APP_ALLOWED_ORIGINS`、`APP_ALLOWED_ORIGIN_PATTERNS` | 按现场反向代理、HTTPS 域名、会话与跨域要求配置 |
| `MODEL_DEFINITION_REGISTRY_V1_ENABLED`、`WEIGHTS_PROTOCOL_V1_ENABLED`、`WEIGHTS_FEDAVG_V1_ENABLED`、`WEIGHTS_VALIDATION_V1_ENABLED` | 模型注册、权重协议、FedAvg 与验证开关，CPU 本地模板及 CPU 生产 Compose 已提供对应设置 |
| `YOLO_RUNTIME_*`、`INTERNIMAGE_RUNTIME_*` | Runtime 地址、设备、线程及超时。CPU Compose 明确选择 CPU |

其他变量和默认值见各模板及 Compose。生产模板中留空的必填项必须填写；实际凭据、环境文件和备份留在 Git 之外。

## 3. CPU/GPU 构建、启动和健康检查

从仓库根目录执行，根目录是 Docker 构建上下文。CPU Dockerfile 使用 CPU PyTorch，GPU Dockerfile 使用 CUDA 基础镜像。CPU 运行时冒烟栈只有两个 Runtime，完整本地 CPU 栈包含六个服务。

```powershell
docker compose --env-file .env.cpu-local -f docker-compose.cpu.yml build
docker compose --env-file .env.cpu-local -f docker-compose.cpu.yml up -d
docker compose --env-file .env.cpu-local -f docker-compose.cpu.yml ps
Invoke-RestMethod http://127.0.0.1:18081/healthz
Invoke-RestMethod http://127.0.0.1:18081/api/health
Invoke-RestMethod http://127.0.0.1:18081/api/health/python
```

六个服务为 `gateway`、`service-java`、`service-python`、`yolo-runtime`、`internimage-runtime`、`mysql`。通过 Compose `ps` 查看各健康检查，同时在两个 Runtime 容器内访问 `/internal/runtime/health`，端口分别为 8010 和 8020。CPU 响应应包含 `runtimeDevice=cpu`、`runtimeReady=true`。

需使用 GPU 时，准备 `.env.local-server` 后使用以下入口。需要业务回归时也须配置对应的模型协议开关。

```powershell
docker compose --env-file .env.local-server -f docker-compose.yml --profile model-runtime up -d --build
```

## 4. 生产 CPU 镜像和现有镜像归档

`docker-compose.cpu.prod.yml` 使用六个 `workflow-platform/<service>:<CPU_RELEASE_TAG>` 镜像。可在构建机用 CPU Compose 构建五个项目镜像，再将它们与 `mysql:8.4` 标成同一个部署标签。以下示例在已配置 `.env.cpu-local` 的构建机执行。

```powershell
$releaseTag = 'cpu-local-build'
docker compose --project-name workflow-build-cpu --env-file .env.cpu-local -f docker-compose.cpu.yml build --build-arg VITE_API_BASE_URL=/api gateway
docker compose --project-name workflow-build-cpu --env-file .env.cpu-local -f docker-compose.cpu.yml build service-java service-python yolo-runtime internimage-runtime
docker pull mysql:8.4
foreach ($service in @('gateway', 'service-java', 'service-python', 'yolo-runtime', 'internimage-runtime')) {
    docker tag ('workflow-build-cpu-{0}:latest' -f $service) ('workflow-platform/{0}:{1}' -f $service, $releaseTag)
}
docker tag mysql:8.4 "workflow-platform/mysql:$releaseTag"
```

通过受控镜像仓库或离线归档交付镜像。已有的历史归档位于**原项目** `D:/workspace/workflow-platform/.runtime/cpu-release/workflow-cpu-20261018-rc1.tar`，大小为 2,009,626,112 字节。前置审查对照同目录 `.tar.sha256` 验证通过，并确认内含六个生产镜像。恢复前应再次校验。

```powershell
$imageArchive = 'D:/workspace/workflow-platform/.runtime/cpu-release/workflow-cpu-20261018-rc1.tar'
$checksumLine = Get-Content -LiteralPath "$imageArchive.sha256" -Raw
$expected = [regex]::Match($checksumLine, '\b[0-9a-fA-F]{64}\b').Value
if (-not $expected -or (Get-FileHash -LiteralPath $imageArchive -Algorithm SHA256).Hash -ine $expected) {
    throw 'CPU image archive checksum mismatch'
}
docker load --input $imageArchive
```

加载后核对六个镜像标签。历史归档的模板标签为 `cpu-20261018-rc1`。用新建镜像时填写实际构建标签。将 `.env.cpu-prod.template` 复制为私有 `.env.cpu-prod`，填写必需项。在目标主机先启动 MySQL、完成下一节的数据准备，再启动其他服务。

```bash
docker compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml up -d mysql
# 完成数据库初始化或恢复后，再启动其余服务。
docker compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml up -d
docker compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml ps
```

只有独立 `docker-compose` 命令的环境按 [CentOS 7 部署记录](docs/CENTOS7_CPU_PRODUCTION_DEPLOYMENT.md) 核对命令和兼容性。

## 5. 空库与既有数据恢复

- **本地或通用空库。** 两份构建型 Compose 将 MySQL 初始化脚本和基线建表 SQL 挂入容器。MySQL 入口在新数据卷首次启动时执行。基线 SQL 含 `DROP TABLE IF EXISTS`，不适用于已有业务库。需要完整 CPU 生产表结构和模型种子时，使用下一条的空库初始化流程。
- **CPU 生产空库。** 确认目标库 `workflow_platform` 没有业务表和记录。生产 Compose 未挂载初始化 SQL。启动 MySQL 后，用受控凭据将 `docs/sql/centos7_cpu_fresh_init.sql` 导入该空库。脚本创建八张表和两条模型定义种子记录。用现场流程建立初始账户，参见 [初始化 SQL 审计](docs/sql/CENTOS7_CPU_FRESH_DB_AUDIT.md)。
- **已有环境。** 使用来自同一备份窗口的 MySQL 逻辑备份与应用存储，恢复到兼容的 MySQL 和相同相对路径结构。核对校验和、权限、数据库记录与文件的一致性。Windows Docker 的 MySQL 原始数据目录不可直接作为 CentOS 的数据库迁移备份。

在已确认的生产空库上，从 Bash 项目根目录执行以下导入。命令从容器环境读取凭据。

```bash
docker compose --env-file .env.cpu-prod -f docker-compose.cpu.prod.yml exec -T mysql \
  sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql --user=root "$MYSQL_DATABASE"' \
  < docs/sql/centos7_cpu_fresh_init.sql
```

## 6. 模型与业务验收

| 资源 | 预期路径和准备方式 |
|---|---|
| YOLO 和 InternImage 模型定义 | `service-python/app/model_definitions/`。通过安全初始化 SQL 或受控注册流程使数据库记录与定义一致 |
| 客户端权重、manifest、descriptor | `/opt/workflow-platform/storage/weights-assets/<资产目录>/`。按资产登记恢复匹配的权重及元信息，校验定义、哈希和张量签名。参见 [权重打包指南](docs/weights-protocol/WEIGHTS_PACKAGING_GUIDE.md) |
| 全局权重和聚合记录 | 共享存储中的 `federated-models/<工作流>/weights-v1/<聚合键>/`。从备份恢复；授权输入可用时也可重新聚合 |
| 数据集、上传物和验证结果 | 共享存储中的 `datasets/`、`model-uploads/`、`models/`、`python/results/` 和 `python/result-samples/`。恢复索引记录对应的数据并核对读写权限 |
| CPU/权重回归夹具 | 冒烟 Compose 读取 `.runtime/local-server/storage`；`scripts/cpu_runtime_docker_http_smoke.py` 列出确切样本相对路径。权重回归的两个基准用例读取 `D:/workspace/federated-weights-lab/yolo/artifacts`，缺失时跳过。InternImage 工具接受定义、权重、manifest、图像与掩码路径作为参数 |

在隔离环境分别创建 YOLO 检测和 InternImage 分割工作流。各用至少两个授权客户端上传匹配定义的权重与协议文件，确认模型资产已纳管、FedAvg 产生全局权重和报告、全局模型能进入验证。YOLO 用已知检测样本核对类别和预测框，InternImage 用已知图像和掩码核对分割输出与逐类指标。记录设备、样本数、实际耗时及结果路径。CPU/GPU 的数值和性能差异需实测。

## 7. 单独保存的服务器配置

项目只包含容器 Gateway 的 `nginx.conf` 和 [HTTPS 审计文档](docs/deployment/CENTOS7_PUBLIC_HTTPS_AUDIT.md)。生产主机实际部署的 HTTP/HTTPS 代理配置、域名与端口映射、证书及私钥、真实生产环境文件均未归档。应从现场配置管理或私密备份恢复。对外开放前检查注册与角色授权、访问控制、TLS/Cookie、CORS、上传限制和日志脱敏。

