# CentOS 7 无 GPU 部署可行性与 CPU Runtime 兼容性审查

审查日期：2026-10-17
项目：D:\workspace\workflow-platform
审查基准：snapshot/before-cpu-20261017，HEAD 3f1b3b16be738802be2c9f56970b4c003e2db4af
范围：本地源码、配置、SQL 和文档静态审查。本轮只新增本报告。

## 结论摘要

当前项目不能按现有配置直接在无 NVIDIA GPU 的服务器上启动完整功能。前端、Gateway、Java、MySQL、FastAPI 控制服务和 weights-only FedAvg 有 CPU 运行基础；YOLO Runtime 的镜像、健康探针和权重验证代码强制 CUDA；InternImage Runtime 除 CUDA 镜像与探针外，还必须在构建期编译 CUDA DCNv3/MMCV，仓库内 CPU DCNv3 扩展明确未实现 CPU 算子。

目标服务器 Compose standalone 2.27.0 低于项目 Compose 文件中 gpus 字段要求的 2.30.0。只换 PyTorch 镜像不足以支持 InternImage。CentOS Linux 7 已于 2024-06-30 结束生命周期，应把内核、Docker 存储驱动和安全维护状态列为上线前置条件。[CentOS 生命周期](https://www.centos.org/centos-linux/)

建议先离线完成 Linux amd64 构建、真实 YOLO 权重 CPU 验证、FedAvg 跨 Torch 版本互操作和 InternImage/DCNv3 算子及整网对照。InternImage 未通过之前可保持该 Runtime 关闭；若业务必须保留当前 InternImage 功能，可短期放在独立 GPU 主机，通过受控内网服务调用。

## 1. 当前服务架构

浏览器 → Nginx Gateway（Vue 静态页面、反向代理）→ Spring Boot Java API → MySQL；Java 调用 FastAPI。FastAPI 执行 Manifest/Descriptor/哈希检查、联邦聚合、资产登记及 Runtime 调度，并通过 Compose 网络调用 YOLO Runtime（8010）和 InternImage Runtime（8020）。

Java、Python 和 Runtime 共享宿主机业务存储目录；Runtime 对该目录只读挂载。Compose 中模型 Runtime 属于 model-runtime profile；InternImage V1 默认关闭，Runtime Registry 默认只注册 YOLO。主机端发布 Gateway 和 MySQL（MySQL 默认绑定 127.0.0.1），Java、Python、Runtime 通过项目网络通信。服务没有固定 container_name，重启策略为 unless-stopped。

没有连接目标服务器，内核版本、Docker Root Dir、磁盘实际空间、文件系统、活动进程、端口占用和其他项目容器状态均未核实。

## 2. 服务 CPU 兼容性矩阵

| 服务 | 静态审查结论 | CPU 判断 | 等级 |
|---|---|---|---|
| Vue / Gateway | Node 22 Alpine 构建、Nginx 1.27 Alpine 运行，无 GPU 依赖 | 可部署，需检查代理地址、端口和构建上下文 | A/B |
| Java API | Maven 3.9.9 + Temurin 21 构建，Temurin 21 JRE 运行，无 GPU 依赖 | 可 CPU 运行，需配置环境与存储 | A/B |
| MySQL | MySQL 8.4，数据目录 bind mount | 可运行，需空目录初始化和完整迁移 | B |
| FastAPI 控制服务 | Python 3.11、Torch 2.6.0；检查与 FedAvg 张量在 CPU | 主链路可 CPU 执行；需验证 CPU wheel 和权重互操作 | A/B |
| YOLO Runtime | CUDA 12.8 PyTorch 镜像，探针要求 CUDA，验证代码调用 .cuda() / device 0 | 当前不能运行，需 CPU 镜像及设备/Profile调整 | C |
| InternImage Runtime | CUDA builder 编译 DCNv3/MMCV；CPU算子未实现；模型固定使用 DCNv3 | 当前 CPU 不可构建/运行；已有 Python 候选未被正式模型选择且未验证 | D |
| Compose | 两个服务包含 gpus: all，目标 Compose 2.27.0 | 字段版本不匹配 | B |
| 新库/账号 | 仅挂载基础 schema，缺部分迁移和 Model Definition seeds；无 SERVER 初始化 | 需迁移方案及注册角色安全调整 | C |

A：无需源码改动；B：部署配置/镜像调整；C：少量 Runtime 或安全代码调整；D：核心算子正确性与性能尚未验证。

## 3. Gateway 与前端

- Gateway 使用 Node 22 Alpine 构建 Vue 静态资源，Nginx 1.27 Alpine 提供页面与代理。未发现正式部署配置写死 Windows 盘符；Windows 路径样例在测试 fixture。
- Java、Python、Runtime 地址使用 Compose 服务名。应只发布经检查未占用的 Gateway 端口；MySQL默认仅绑定回环地址。
- 根 .dockerignore 排除 .env，但没有排除 .env.*；.gitignore 已排除 .env.* 并保留部分模板。Gateway 将 frontend-web 内容作为 COPY 输入，前端目录下环境文件存在进入镜像层的风险。Dockerfile 未把根环境文件作为构建依赖。
- 建议根 .dockerignore 增加 .env.* 和 **/.env.*。静态检查未发现 Dockerfile 必须 COPY 环境文件；若后续有非敏感模板构建依赖，应按准确路径增加例外并核实 COPY 源。本轮未改忽略规则。
- 端口、DB连接、存储路径、Runtime URL 和若干超时可由环境配置；GPU字段、Runtime镜像和设备代码不能只靠环境变量适配。

## 4. Java 后端

service-java/Dockerfile 使用 Java 21 构建和运行，宿主机不需另装 Java。application.yml 通过环境变量读取数据库凭据、Python 地址、持久化路径和回调密钥。Java 与 Python 通过 Compose 网络调用。

文件上传、加解密、SHA-256、Manifest/Descriptor校验和模型资产流程不依赖 GPU。存储可 bind mount 到服务器 /home 下独立目录；需检查容器 UID/GID 权限，并保持 Runtime 只读挂载。静态代码未发现 Java 主业务必需 CUDA。DB密码和回调密钥需通过受保护配置提供，不能使用空默认值。

## 5. FastAPI、权重协议和 FedAvg

### 完整业务链路

客户端上传 → Java 接收/登记/解密 → Python V1 package inspector 校验 Manifest、Descriptor、摘要、模型定义和张量 → Python V1 FedAvg → Global Weights 及资产登记 → Runtime 按 Model Definition 重建、strict load → YOLO/InternImage验证 → 结果回写并由前端展示。

service-python/app/services/weights_package_inspector.py 使用 torch.load(..., map_location="cpu", weights_only=True)。weights_fedavg_v1_service.py 将张量转换为 CPU 后聚合。float16 使用 float32 累加，float32 使用 float64 累加后转回 float32，int64 要求参与方一致。加密、SHA-256、协议字段、模型签名与版本检查不依赖 CUDA。

CPU适配应保留 Manifest/Descriptor字段、state_dict 键/shape/dtype 签名、模型定义版本、FedAvg语义和加密协议。FastAPI requirements 使用 Torch 2.6.0，Runtime 使用 Torch 2.7.1 与 torchvision 0.22.1。进程/容器隔离避免包冲突，但这两个版本间真实权重互操作尚未测试。

Runtime Profile 当前把 YOLO_RUNTIME_V1 和 INTERNIMAGE_RUNTIME_V1 都声明为 CUDA 12.8、GPU必需。Python开关默认关闭 InternImage，Registry 默认只注册 YOLO。换 CPU 镜像后仍需同步调整 readiness、Profile 和 Model Definition 能力声明。

## 6. YOLO CPU 可行性

当前阻塞证据：
- service-yolo-runtime/Dockerfile 基于 pytorch/pytorch:2.7.1-cuda12.8-cudnn9-runtime，校验 CUDA 12.8、Torch 2.7.1、torchvision 0.22.1、Ultralytics 8.4.41。
- app/runtime_probe.py 将 CUDA 版本和可用 GPU 作为 readiness 条件。
- app/weights_validation.py 先将 state_dict 映射到 CPU，随后无条件调用 model.float().eval().cuda()；预测设备固定为 0。Runtime Profile/Definition也声明 GPU必需。
- Compose 对服务请求 gpus: all。

标准 YOLOv8/Ultralytics路径没有仓库内自定义 CUDA 算子。CPU PyTorch wheel可运行相同模型结构。建议提供 CPU-only 镜像、保留已验证版本组合；将设备放置、预测 device、探针改为通用 CPU/CUDA；新增 CPU Profile/Definition 能力声明，同时保留 GPU Profile供 Windows使用。不要先假定权重必须转换；用真实上传包验证 strict load。

预处理、LetterBox、颜色变换、NMS、类别和指标路径可保持，但浮点差异、速度和指标仍需实测。PyTorch官方列出2.7.1/torchvision 0.22.1安装组合，本次未安装或运行。[PyTorch 历史版本](https://pytorch.org/get-started/previous-versions/)

主要源码范围：service-yolo-runtime/app/runtime_probe.py、service-yolo-runtime/app/weights_validation.py、Runtime Profile/Model Definition 和 Dockerfile。legacy YOLO(model_path).predict 自动选择 CPU 的代码不能证明 V1 权重验证路径可运行，因为后者明确调用 .cuda()。

## 7. InternImage / DCNv3 CPU 可行性

这是完整 CPU 部署的最大阻塞点。

### 代码证据

- service-internimage-runtime/app/model_template.py 使用 InternImage-T + UPerNet，core_op 固定 DCNv3，输入 480×480、3类，state contract 为728个float32张量、58,963,958个元素，并声明 CUDA必需。float32参数约236 MB，推理中间张量还会增加内存。
- runtime_vendor/intern_image.py 以 getattr(dcnv3, core_op) 选择扩展，模板没有选择 Python 实现的配置。
- Dockerfile 使用 CUDA 12.8 devel builder、FORCE_CUDA=1编译 DCNv3 和 MMCV，运行阶段仍使用 CUDA runtime。
- ops_dcnv3/setup.py 在没有 CUDA 编译环境时不能构建当前扩展。
- ops_dcnv3/src/cpu/dcnv3_cpu.cpp 的CPU前向/反向明确报 Not implement on cpu；ops_dcnv3/src/dcnv3.h 的 CPU 分支也未实现。
- 仓库有 DCNv3_pytorch / dcnv3_core_pytorch，使用 grid_sample；注释将其描述为 debug/test 路径并提示使用 CUDA版本。正式模型未选择该实现。
- Runtime probe要求CUDA和扩展；weights_validation.py strict load 后仍调用 .cuda()、CUDA输入及同步；Profile和Definition也要求GPU。

### 权重与算子风险

Python grid_sample模块与CUDA DCNv3可能有相近的可训练参数，但未对比完整 state_dict key、shape、顺序和 dtype。即使结构一致，offset坐标、padding、边界采样、插值、数值误差、布局及梯度语义也可能不同。state_dict可加载不等于预测等价。真实 checkpoint 与验证集未实测，不能确认CPU权重兼容、指标保持或可接受性能。

### 可选路线

| 路线 | 改动量 | 权重兼容性 | 风险 |
|---|---:|---|---|
| 1. 让可信模型选择已有 grid_sample CPU实现，做隔离 CPU Profile | 中 | 若参数键/shape一致，可能原权重直接加载，必须 strict load | 实现未证明生产等价和性能；推荐作为离线原型 |
| 2. 实现/引入生产级 CPU DCNv3并保留参数合同 | 中到大 | 最有机会保持 state_dict | 需验证算子语义、Torch/MMCV ABI、精度和性能 |
| 3. 更换CPU友好骨干 | 大 | 原InternImage权重不能直接使用，需要重训/迁移 | 改变定义、签名和指标 |
| 4. Runtime放独立GPU主机，内网调用 | 运维网络改造中等 | 保持现有权重和CUDA Runtime | 需内网认证/TLS、超时和故障处理，跨主机未验证 |

建议先试路线1的隔离原型。加载、算子、分割指标或性能任一不达标，就不启用CPU InternImage；若近期必须完整保留功能，路线4更稳妥。

必须验证：真实checkpoint全量strict state_dict；DCNv3单层及backbone CPU/GPU前向；完整UPerNet真实分割集、类别、ignoreIndex、指标及结果文件；CPU延迟、最大RSS、线程数、并发与稳定性。验证完成前不能称现有InternImage支持CPU。

## 8. Docker、CentOS 7、磁盘与隔离

Compose standalone使用 docker-compose 命令。Docker文档规定 gpus 服务属性需要Compose 2.30.0+，目标2.27不满足；项目文件即便不启用模型profile也需要解析服务定义。[Standalone命令](https://docs.docker.com/compose/install/standalone/) [gpus版本要求](https://docs.docker.com/reference/compose-file/services/#gpus)

建议单独准备CPU Compose配置，不声明GPU，明确仅构建/启用CPU Runtime，配置独立项目名、端口和/home数据目录。升级Compose也不能解决Runtime内CUDA代码问题。CPU镜像宜在Linux amd64且空间充足的构建机制作，再经受控镜像仓库或离线镜像交付。

Docker官方overlay2要求CentOS/RHEL内核至少3.10.0-514，XFS后端需ftype=1。目标内核和文件系统未核验；Docker 20.10.16版本号不能单独证明满足要求。[overlay2要求](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/) CentOS 7 EOL的安全风险需系统负责人确认。

用户提供 / 空间较小、/home约944 GiB空闲，此数值未在服务器验证。数据库、应用storage、模型资产和验证结果可放/home下独立目录；bind mount到/home不会迁移Docker daemon Root Dir，镜像层、构建缓存、容器可写层和日志仍占daemon存储。先核实Root Dir和空间。[Docker存储说明](https://docs.docker.com/engine/storage/drivers/)

Compose每个容器的json-file日志限额为10 MB×3个文件；六个常驻服务粗略上限约180 MB，但应用日志、数据库日志和构建层未必计入此估值。用独立项目名如 workflow-platform-cpu-prod，先检查端口，不设固定container_name。共享daemon下CPU、内存、磁盘、缓存与其他项目竞争；不要随意改全局Root Dir/storage driver或执行全局清理。unless-stopped意味着停止服务时需明确指定本项目。

### Docker忽略规则建议（未修改）

根 .dockerignore 已排除 /zhongjianchanwu/，但遗漏 .env.*。建议增加 .env.* 与 **/.env.* 精确排除，防止真实配置进入build context。当前Dockerfile未引用环境文件；若未来非敏感模板被显式COPY，再按准确路径增加例外并验证。本轮未修改 .dockerignore 或 .gitignore。

## 9. 全新数据库和账号初始化

### Schema与迁移

docker/mysql/init/000_init_workflow_platform_schema.sh 执行 docs/sql/000_init_workflow_platform_schema.sql。基础schema含主要业务表及部分新字段，但包含 DROP TABLE IF EXISTS，只能对确认空的新数据目录初始化。

Compose当前仅挂基础初始化。新系统还需核对：
- docs/weights-protocol/STAGE1B_SQL.sql：Model Definition和YOLO定义；
- docs/weights-protocol/STAGE5A_SQL.sql：InternImage定义；
- docs/sql/20260419_local_registry_and_temp_validation.sql：record_mode、last_check_*、input_mode、input_root_path、retain_input及清理字段。
早期迁移的部分列已进入基础schema，不可盲目重跑全部历史SQL。代码未发现Flyway/Liquibase；DeploymentStartupRunner只建目录并清理，不执行迁移或账号/定义seed。应先按当前Entity/Mapper核对每列和索引，再明确空库初始化顺序。SQL使用utf8mb4；当前配置按MySQL 8及Asia/Shanghai时区连接。

### SERVER与CLIENT账号

基础SQL没有SERVER账号seed或自动初始化。AuthController公开注册，AuthServiceImpl.register读取请求roleCode并创建用户；不能只靠前端隐藏SERVER选项。为实现一个初始SERVER、以后仅注册CLIENT，需服务端强制公开注册为CLIENT；受控一次性创建唯一SERVER，密码安全输入并仅保存bcrypt hash；核对系统角色/权限记录及登录。角色约束修复前不要把注册API开放给非可信网络。

新数据库必须挂载全新的空目录，不迁移旧账号、工作流、客户端、数据集、权重或结果。不执行SQL。

## 10. 模型权重与协议风险

- CPU map_location读取有代码证据；能否推理取决于模型构建、算子、strict张量合同和输出验证。
- YOLO不应先认定必须转换；用当前trusted weights包strict load确认。legacy YOLO(model_path)路径不证明V1 state_dict路径兼容。
- InternImage不可用strict=False、丢key或随意改key绕过不匹配。
- Python控制端Torch 2.6.0与Runtime Torch 2.7.1的weights-only反序列化、聚合结果和模型定义隔离需离线测试。
- 新系统只导入经批准的模型权重，不迁移历史业务数据、数据集或验证图片。

## 11. 分级最小改造清单

| 等级 | 范围 | 证据与建议 | 风险/验证 |
|---|---|---|---|
| A | Vue/Gateway | 无GPU依赖；检查端口和代理 | Linux amd64构建、路由检查 |
| A/B | Java | Java21，无GPU；配置密钥和挂载 | DB/Python连通和健康检查 |
| A/B | Python/FedAvg | CPU张量检查与聚合；保持协议，锁定CPU依赖 | 真实包、Torch2.6→2.7.1加载 |
| B | Compose | gpus属性要求2.30，目标2.27；提供CPU部署文件/版本策略 | config解析、端口、卷、网络 |
| B | .dockerignore | 缺少.env.*；精确排除并检查COPY | 构建上下文核验 |
| C | YOLO | CUDA探针、.cuda()、GPU Profile；增加CPU镜像/设备路径/Profile，保留GPU Profile | 实权重strict load、指标、延迟、内存 |
| D | InternImage | CUDA构建；CPU DCNv3桩；Python候选未验证 | 算子、state_dict、分割指标、性能 |
| C | DB/Auth | 缺迁移/seed；注册接受roleCode；补空库顺序、唯一SERVER和CLIENT限制 | 空库、角色越权及业务测试 |
| B/D | 主机 | CentOS EOL、内核与Root Dir未知；管理员检查或迁移支持系统 | kernel、overlay2、空间、端口 |

## 12. 推荐的最小可行路线

1. 管理员只读确认OS/kernel、Docker Root Dir、Storage Driver、XFS ftype、/与/home空间、端口及现有容器；明确CentOS 7安全风险接受条件。内核/存储不满足或Root Dir容量不足时，先更换支持的主机系统或安排存储。
2. 准备CPU Compose、非敏感环境模板、唯一项目名、空MySQL目录和/home下独立业务storage。用Linux amd64构建机生成镜像，核对build context。
3. 先启动Gateway、Java、FastAPI、MySQL；建立完整空库迁移和Model Definition seed；修复注册强制CLIENT并安全创建唯一SERVER。
4. CPU YOLO真实权重离线验收后接入。
5. InternImage单独测试CPU算子；通过后再启用CPU Runtime，未通过则部署在独立GPU Runtime主机并内网调用。
6. 在隔离空库/storage中验收CLIENT上传、加密、协议检查、FedAvg、多模型隔离、Global Weights、Runtime重建、结果展示和权限。

## 13. 离线测试计划（本轮未执行）

1. Compose 2.27 CPU配置解析；在Linux amd64构建各镜像，检查真实env未进build context。
2. 新MySQL 8.4空目录执行前先核对脚本；验证表/字段/index、定义seed、utf8mb4和时区。
3. 用真实V1上传包验证Torch 2.6 CPU检查/FedAvg，结果在Torch 2.7.1 CPU Runtime strict load；覆盖多客户端、float16/32/int64及YOLO/InternImage签名。
4. 对当前YOLO Global Weights和验证图片测试strict load、LetterBox/RGB归一化、NMS、类别、指标、输出文件，并比较GPU基准、速度和内存。
5. InternImage测试DCNv3单层、backbone、UPerNet CPU/GPU数值；完整checkpoint合同strict比较；真实验证集比较类别、ignoreIndex、分割指标、输出、延迟、RSS、线程和稳定性。
6. 空库端到端验证SERVER创建、CLIENT注册权限、加密上传、Manifest/Descriptor、FedAvg、Global Weights、Runtime回调及前端结果。
7. 验证本项目启停不触及其他Compose项目，storage恢复正确，并跟踪Docker Root Dir空间。

本轮未安装依赖、构建镜像、运行测试、执行SQL/Docker、访问服务器或进行模型推理。

## 14. 待人工核验与操作

管理员确认CentOS风险、内核、overlay2/XFS、Docker Root Dir、磁盘、端口、现有容器和构建空间。业务负责人通过安全渠道设置DB密码、回调密钥和SERVER初始密码。后续开发需要完成CPU Runtime、角色注册约束和空库迁移清单；部署及业务验收尚未进行。

只读检查命令建议：uname -r；docker-compose version；docker info --format '{{.DockerRootDir}} {{.Driver}} {{.Architecture}}'；df -h / /home；ss -lnt。后续使用CPU Compose和临时服务器环境文件执行 docker-compose -p workflow-platform-cpu-prod --env-file <服务器环境文件> config。

## 15. 五个问题的直接回答

**问题一：现有项目能否不改代码部署到无 NVIDIA GPU 服务器？**
不能。基础服务和FedAvg有CPU基础，但模型Runtime、Compose字段和新库/账号初始化均不满足目标环境。

**问题二：具体哪些组件阻塞？**
YOLO Runtime的CUDA镜像、探针、.cuda()和GPU Profile；InternImage的CUDA构建与运行依赖及未实现CPU DCNv3；Compose 2.27不满足gpus字段版本；数据库缺当前迁移/定义初始化；注册API允许请求传入roleCode，不能安全保证唯一SERVER。

**问题三：保留完整YOLO与InternImage功能最少改什么？**
YOLO需CPU镜像、设备通用验证/探针和CPU Profile，同时保留GPU Profile。InternImage需切换到验证过的CPU DCNv3或实现生产级CPU算子，并验证现有checkpoint参数合同、分割结果与性能；还要提供CPU Compose、空库迁移和CLIENT角色约束。

**问题四：推荐何种部署架构？**
独立Compose项目运行Gateway、Java、FastAPI、MySQL和CPU YOLO；数据库及storage放/home，新建空目录；只发布核实过的Gateway端口，MySQL仅回环绑定。InternImage暂不在CPU主机启用；CPU验证不达标时保留独立GPU Runtime并受控内网调用。先确认CentOS 7和Docker存储风险。

**问题五：先做哪些离线测试？**
Compose 2.27配置解析及Linux amd64镜像构建、空库初始化、Torch 2.6→2.7.1权重互操作/FedAvg、真实YOLO权重与性能、InternImage DCNv3和整网/GPU对照，最后在隔离空库环境验证上传到结果展示全链路。详见第13节。

## 参考资料

- [CentOS Linux 7生命周期](https://www.centos.org/centos-linux/)
- [Docker Compose standalone命令](https://docs.docker.com/compose/install/standalone/)
- [Compose gpus字段版本要求](https://docs.docker.com/reference/compose-file/services/#gpus)
- [Docker overlay2内核和XFS要求](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/)
- [Docker存储占用说明](https://docs.docker.com/engine/storage/drivers/)
- [PyTorch 2.7.1安装组合](https://pytorch.org/get-started/previous-versions/)

---
审查限制：结论基于本地源码、配置、SQL和文档静态检查；未连接目标服务器、未读取实时进程/磁盘/端口，未安装依赖、运行构建/测试/Docker/SQL或模型推理。真实checkpoint与CPU算子兼容性、耗时和主机容量仍需实测。
