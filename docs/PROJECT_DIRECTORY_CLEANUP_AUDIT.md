# 项目目录全面审查与中间产物整理规划

- 审查日期：2026-10-17（Asia/Shanghai）
- 项目根目录：D:\workspace\workflow-platform
- 审查方式：只读扫描 Git 状态、目录/文件元数据、忽略规则、路径引用、运行挂载配置和敏感标记。
- 本次没有移动、删除、重命名或修改业务源码/运行配置，没有启动服务、Docker、数据库或模型运行，也没有执行测试。
- 本报告是本轮唯一新建的项目文件；报告创建后仍需保持所有其他文件原位。

> 分类口径：A 为有证据可在未来逐项归档；B 为需要确认后再决定；C 为本阶段必须保持原位。A 不表示本轮已移动，也不表示可以删除。

## 1. 项目结构与正式源码检查

### 1.1 根目录主要占用

统计包含被忽略的本地文件和缓存，递归跳过 .git 对象。大小为扫描时实际文件总字节数；大型目录仅汇总，没有列出其中数万条记录。

| 路径 | 文件数 | 大小（字节） | 用途与判断 |
|---|---:|---:|---|
| .runtime/ | 19,977 | 6,339,314,626 | 混合本地 Runtime、模型/上传/验证资产、实验包及数据库运行数据；C |
| frontend-web/ | 15,210 | 181,252,277 | Vue 源码、测试、依赖和构建输出；源码 C，依赖/构建缓存 B |
| service-java/ | 4,169 | 34,410,705 | Java 源码、SQL、Maven 缓存、target、业务上传资产；源码和资产 C，缓存 B |
| .m2repo/ | 2,728 | 191,218,035 | Maven 依赖缓存；B |
| service-python/ | 157 | 1,068,980 | FastAPI 源码、测试和作业状态文件；源码/运行状态 C |
| service-internimage-runtime/ | 61 | 601,743 | InternImage Runtime、构建支持、算子、Vendor 代码和测试；C |
| docs/ | 45 | 492,100 | 协议、SQL、部署资料及阶段报告；有长期价值的资料 C，一次性报告 B |
| stage5c_diagnostics/ | 24 | 916,675 | 近期历史 Runtime/Java/Python 诊断及错误日志；B |
| .m2/ | 1,140 | 61,111,162 | Maven 依赖缓存；B |
| .sandbox-home/ | 464 | 5,353,870 | 本地工具/测试 Home 状态，具体用途未完全确认；B |
| service-yolo-runtime/ | 21 | 195,742 | YOLO Runtime 与测试；C |
| backup/ | 1 | 219,034 | 历史 SQL 备份；含敏感业务记录，B |
| scripts/ | 7 | 32,459 | 部署、检查脚本；正式脚本 C，缓存文件单独处理 |
| tools/ | 2 | 16,329 | 项目工具；C |
| docker/ | 1 | 411 | MySQL 初始化脚本；C |
| storage/ | 0 | 0 | 当前为空的根级存储目录；保持路径 C |

以上目录统计不含根目录单文件。另有 frontend-web/dist 5 个文件/1,612,273 字节、service-java/target 401 个文件/3,338,589 字节，以及本地环境文件、历史日志和数据库导出文件。

### 1.2 正式业务源码和协议文件

| 正式目录 | 现场文件 | Git 跟踪文件 | 检查结果 |
|---|---:|---:|---|
| frontend-web/src | 55 | 55 | 源码均已跟踪 |
| frontend-web/tests | 12 | 12 | 测试均已跟踪 |
| service-java/src | 195 | 195 | Java 源码和测试均已跟踪 |
| service-java/sql | 2 | 2 | SQL 文件均已跟踪 |
| service-python/app | 118 | 41 | 差异经逐项扩展名检查为 Python 字节码缓存；另有 jobs.json 运行状态文件，必须保留 |
| service-python/tests | 22 | 8 | 差异为 Python 字节码缓存 |
| service-yolo-runtime | 21 | 11 | 差异为 Python 字节码缓存 |
| service-internimage-runtime | 61 | 35 | 差异为 Python 字节码缓存 |
| docs/sql | 6 | 6 | Schema/迁移与相关正式资料均已跟踪 |
| docs/weights-protocol | 26 | 24 | 协议和正式手工测试资料已跟踪；2 份 Stage5C 报告未跟踪 |
| scripts | 7 | 6 | 差异为 Python 字节码缓存 |

源码目录对比没有发现被忽略的未跟踪 Java、Python、Vue/TypeScript 正式实现。正式源码目录中 129 个 Python .pyc 文件共 1,215,498 字节，属于可再生成缓存，列入 A。这个统计不包含 .runtime 内的 16 个 .pyc；它们留在 C 类混合 Runtime 目录中，不作单文件归档。

### 1.3 长期保留的文档

必须保留在原位的资料包括 README 和部署/交接说明、docs/sql 中的 Schema 与迁移、权重协议、打包指南、阶段手工测试资料、Model Definition/Runtime 技术说明及与 YOLO、InternImage、数据库和 Docker 部署有关的正式资料。不要把 docs 下的所有 Markdown 当作中间产物。

## 2. Git 工作区检查

- 当前分支：snapshot/before-cpu-20261017，HEAD 为 3f1b3b1。
- 本地 origin/snapshot/before-cpu-20261017 跟踪引用当前显示同一短 SHA；origin/main 与本地 main 当前显示为 273bb65。
- 本轮观察到 git diff 和暂存区 diff 均为空；正式源码没有工作区修改。
- 当前非忽略未跟踪文件为 15 个：3 份文档、4 个根目录异常命名文件、stage5c_diagnostics 内 9 个非日志文件。诊断目录内另有 15 个 .log 文件被现有 *.log 规则忽略。
- 该检查只读取已有的 origin 跟踪引用，没有执行 fetch；本轮未重新验证远端 Tag 或 GitHub 仓库可见性。
- 本地 Git 忽略规则已经排除 .runtime、node_modules、dist、target、Python 缓存、日志、部分 storage、SQL 导出等。异常命名文件和诊断目录中的 .txt/.json 尚没有精确忽略规则。

## 3. A 类：确认可在后续逐项归档

以下合计 138 个文件、3,951,996 字节（约 3.95 MB）。程序/配置/测试/Compose 搜索未发现这些路径被运行时或构建流程读取；Python 字节码可从已有源码重新生成。迁移前仍需按第 7 节留存清单和校验哈希。本轮未执行迁移。

| 原始路径 | 数量 / 大小 | 用途 | Git 状态与程序引用 | 可归档依据 | 建议新路径 |
|---|---:|---|---|---|---|
| 根目录 4 个以 e --env-file 开头的文件 | 4 / 42,246 字节 | 疑似终端重定向/Compose 命令输出；其中 3 个文件 SHA-256 前缀相同，内容完全相同 | 未跟踪；代码、测试、Dockerfile、Compose 和脚本无路径引用；只读扫描未发现凭据字段、带凭据数据库 URL 或私钥标记 | 文件名呈现命令参数而非配置/源码路径，3 份重复输出，内容不含 Compose services/image 结构 | zhongjianchanwu/temporary/command-output/ |
| stage5a_internimage_build.log 与 3 个 fix 日志 | 4 / 2,677,567 字节 | 2026-09-10 至 2026-09-11 的历史构建输出 | 被 *.log 忽略；未发现程序引用；最后修改时间早于本次审查 | 构建诊断已结束；未发现当前进程；启发式扫描未发现凭据、Cookie 或私钥标记 | zhongjianchanwu/logs/internimage-build/ |
| stage5b_internimage_runtime.log | 1 / 16,685 字节 | 2026-09-14 的历史 Runtime 输出 | 被 *.log 忽略；未发现程序引用；无相关进程 | 历史测试输出，启发式敏感标记扫描未发现凭据/Cookie/私钥标记 | zhongjianchanwu/logs/runtime/ |
| 业务源码目录内的 __pycache__/**/*.pyc | 129 / 1,215,498 字节 | CPython 字节码缓存 | 被 **/__pycache__/ 和 *.py[cod] 忽略 | 均有对应已跟踪源码；不是打包/运行的唯一实现；Python 可从源码再生成 | zhongjianchanwu/temporary/python-bytecode/ |

A 类建议在后续实际整理前再次确认所有相关服务未启动。若采用清理而非归档，应另行授权；本报告不建议删除这些文件。

## 4. B 类：需进一步确认，当前不要移动

以下互不重叠的候选合计 23,454 个文件、645,293,951 字节（约 645.3 MB）。目录按递归文件数统计；空缓存目录不计入文件数量。该总量包含依赖缓存、构建产物、诊断资料、历史敏感文件和阶段报告，不能据此整批迁移。

| 原始路径 | 数量 / 大小 | Git 状态 | 用途、引用与风险 | 暂定建议 |
|---|---:|---|---|---|
| .sandbox-home/ | 464 / 5,353,870 字节 | 忽略 | 本地工具 Home 状态；用途未逐个确认，未确认是否含凭据、测试环境状态 | 保持原位；确认工具依赖和敏感性后再决定 |
| .m2/、.m2repo/、.m2home/，以及 service-java/.m2/、service-java/.m2repo/ | 7,399 / 454,427,974 字节 | 忽略 | Maven 缓存，删除/迁移会影响离线构建与当前本机编译能力；不是正式源码 | 先保留；确认可在线恢复且不需要离线构建后再归档 |
| frontend-web/node_modules、dist、.tmp、.vscode | 15,129 / 180,599,651 字节 | 忽略或本地配置 | 依赖安装、构建输出、TypeScript 增量状态和编辑器配置；.tmp 中 tsbuildinfo 是编译器状态文件 | 暂不移动；下一轮确认开发/部署方式与编辑器设置 |
| service-java/.idea、target、HELP.md、mockitoboot*.jar | 413 / 3,353,481 字节 | 忽略 | IDE 状态、Maven 构建输出、HELP 文档和 Mockito 测试引导产物；target 可能被本机运行命令使用 | 确认本地启动方式和 IDE 配置后再处理 |
| service-python/.idea 与各服务的空 .pytest_cache | 7 个文件 / 8,437 字节；pytest 缓存目录均为 0 文件 | 忽略 | IDE 本地设置；pytest 缓存当前为空 | 保持；.idea 是否保留由开发环境决定 |
| stage5c_diagnostics/ | 24 / 916,675 字节 | 目录中的文本/JSON 未跟踪，.log 被忽略 | 2026-10-16 的 InternImage、Java、Python、GPU 重试、Runtime 状态和失败日志；精确路径搜索未发现代码/脚本/测试/Compose 引用，但敏感标记扫描发现 credential/cookie 字段标记及长十六进制值 | 先做脱敏审阅；确认无 Token、Cookie、用户数据后可逐项归入 zhongjianchanwu/diagnostics/ |
| stage5b_java.log、stage5b_python.log | 2 / 103,068 字节 | 被 *.log 忽略 | 历史服务日志；扫描发现 Cookie/凭据字段标记，未证明其中是明文秘密 | 不进入普通日志归档；审阅并脱敏后再决定 |
| stage3-fedavg-error.txt、stage1c-cookie.txt | 2 / 152,800 字节 | 两者均已跟踪 | 历史 FedAvg 诊断；Cookie 文件具有凭据风险，FedAvg 日志含长十六进制字符串。移动已跟踪文件会在后续 Git 中形成改名/删除记录 | 保留原位；若确认敏感，单独制定本地保护和 Git 记录处理方案 |
| backup/workflow_before_stage1b.sql、dump-workflow_platform-202604171516.sql | 2 / 235,727 字节 | 前者已跟踪，后者被忽略 | 历史数据库备份/导出；前者扫描到 7 条 INSERT、30 个邮件样式值和 1 个手机号样式值。后者未扫描到 INSERT，但用途和内容完整性未确认 | 作为敏感备份单独保管；不得放入普通诊断归档或公开仓库 |
| docs 中 9 份近期 UI/上传/验证修复报告、2 份未跟踪 Stage5C 报告、PRE_DEPLOYMENT_GITHUB_SNAPSHOT.md | 12 / 142,268 字节 | 混合已跟踪与未跟踪 | 主要是阶段性审查、修复及交接证据；不被业务运行代码调用，但有复盘价值，个别内容可能与正式部署资料交叉 | 暂留 docs；确认交叉引用和长期价值后再决定是否迁到 experiment-reports/ |

特别说明：stage5c_diagnostics 内的标记计数仅是启发式扫描，不能证明实际泄露，也不能证明安全。日志中的字段可能是掩码值、ID 或哈希；在审阅原文时不要把可能的 Cookie、Token 或个人数据复制到普通报告。

## 5. C 类：必须保持原位

### 5.1 正式源码、测试和构建配置

- frontend-web/src、frontend-web/tests、Vue/TypeScript 配置和依赖锁文件。
- service-java/src、service-java/sql、Maven POM、Maven Wrapper、应用配置。
- service-python/app、service-python/tests、requirements 文件及服务启动配置。
- service-yolo-runtime、service-internimage-runtime，包括 app、tests、ops_dcnv3、build_support、runtime_vendor、Runtime Dockerfile/依赖。
- docker/、scripts/、docker-compose.yml、所有 Dockerfile、nginx.conf、.dockerignore、.gitignore。
- docs/sql 中正式 Schema/迁移，docs/weights-protocol 中协议、打包说明和正式手工测试文档。

这些路径内没有发现未跟踪的正式源码实现；Git 差异是字节码缓存、已忽略的本地构建/IDE文件或本报告所列诊断与文档。

### 5.2 运行数据、模型和敏感环境配置

| 路径 | 当前规模/状态 | 必须原位的依据 |
|---|---|---|
| .runtime/ | 19,977 文件 / 6,339,314,626 字节 | 混合本地实验结果、运行数据与资产，不能整目录归档 |
| .runtime/local-server/storage/ | 255 文件 / 4,543,054,315 字节 | 当前本地服务存储资产；与模型上传/验证/联邦输出可能相关 |
| .runtime/local-server/mysql-data/ | 205 文件 / 217,566,146 字节 | MySQL 运行数据，绝不能移动或按普通缓存处理 |
| .runtime/local-server/logs/ 与 tmp/ | 6 文件 / 2,955,321 字节；6 文件 / 716 字节 | 本地运行日志与临时工作区；是否仍被服务读取需要运行态核实 |
| service-java/storage/model-uploads/ | 21 个 .enc 文件 / 137,545,968 字节 | 客户端上传加密模型资产；属于正式业务数据 |
| service-python/app/storage/jobs.json | 1 / 21,038 字节 | 作业运行状态，不是可清理缓存 |
| service-python/app/storage/、service-python/app/storage/results/、result-samples/ | 目录当前部分为空 | 配置中的动态输出目录；运行时可创建验证结果和样本 |
| .env、.env.local-server 及阶段备份 | 本地真实配置/历史配置，未跟踪 | 可能包含数据库密码、回调 Secret、主机路径等；不能移动或写入普通归档 |
| .env.example、.env.local-server.example | 示例/模板路径 | 当前检测到与本地配置存在凭据值重合，必须原位并在后续安全修订前保持不公开暴露 |

数据库业务数据、真实模型权重、数据集、上传文件、Global Weights、Docker Volume、验证结果和图片资源全部按 C 类处理，不因体积或 Git 忽略状态改类。

### 5.3 正式与阶段性文档的分界

长期维护文档 C：README_DEPLOY.md、README_LOCAL_SERVER.md、README_DEPLOY_CHECKLIST.md、docs/PROJECT_HANDOVER_OVERVIEW.md、docs/reports 中正式部署审查、SQL Schema/迁移、权重协议和手工测试说明。

阶段性分析报告 B：仅在确认不再承担部署/协议说明、无文档交叉引用且已在 Git 留有可恢复版本后，才考虑迁入 experiment-reports。不得整批移动 docs。

## 6. Git 跟踪状态与敏感信息审查

### 6.1 当前文件状态

- 已跟踪的正式源码及配置在本地快照分支中没有未提交差异。
- 已跟踪但偏历史/敏感的候选：stage1c-cookie.txt、stage3-fedavg-error.txt、backup/workflow_before_stage1b.sql，以及 9 份阶段修复/审查报告。移动它们会产生 Git 改名或删除状态，需要未来专门处理。
- 未跟踪候选：4 个根目录异常文件、stage5c_diagnostics 内 9 个非日志文件、2 份 Stage5C 报告和本报告。
- 被忽略的候选：Python bytecode、构建/依赖缓存、*.log、Runtime/storage、数据库 dump 和环境配置。
- 对 root 文件和源码中的引用搜索没有发现 stage5c_diagnostics、异常命名文件、stage5a/b 历史日志被可执行代码/测试/Compose/启动脚本引用。存储路径则通过环境变量动态指定，不能仅依据文本搜索无命中推断可移动。

### 6.2 敏感信息结果

发现以下高风险点，报告不记录任何密码、Token、Cookie 或密钥值：

1. 已跟踪的 .env.example 中，存在与本地 .env 的同名凭据项值重合；其中至少一个回调凭据值不是占位符。
2. 被 Git 忽略的 .env.local-server.example 也存在与本地 .env.local-server 的凭据项值重合；部分值不是占位符。
3. .dockerignore 只明确排除 .env，没有排除 .env.*。因此真实本地 env、备份 env 和环境示例可能进入 Docker build context。是否被某个具体 Dockerfile COPY 到镜像需区分：本次 Dockerfile 仅 COPY 指定业务目录，但构建上下文仍会传到 Docker 构建端。
4. stage1c-cookie.txt 已跟踪，应按潜在 Cookie/会话凭据处理。backup/workflow_before_stage1b.sql 已跟踪并包含个人信息样式数据。
5. stage5c_diagnostics 与 stage5b 服务日志含凭据/Cookie 字段标记和长十六进制值；不能仅以无 PEM 或无数据库 URL 标记断言安全。
6. service-python/app/core/config.py 的启动日志调用 masked_callback_secret()，代码路径显示此处使用掩码值；本次没有记录运行时日志中的值。

以上风险不通过修改忽略规则就能解决。特别是 .env.example 已跟踪，忽略文件不会清除当前快照或历史中的内容。建议后续由维护者在安全流程中轮换/撤销相关凭据、修订模板，并单独评估 Git 远端可见性及历史版本；本轮没有改动这些文件或 Git 历史。

## 7. 引用、Docker 挂载与路径风险

- docker-compose.yml 中多个服务使用项目根目录作为 build context；MySQL Schema 通过只读 bind mount 挂载，MySQL 数据目录和工作流 storage 由环境变量指定宿主机目录。
- .env.local-server 中 HOST_STORAGE_ROOT 和 HOST_MYSQL_DATA_ROOT 的路径值都包含 .runtime/local-server 路径段；项目当前 .runtime/local-server 同时存在 storage 与 mysql-data 子树。路径的最终解析应由后续部署操作者在实际使用的 env 文件下确认，不应移动这个子树。
- Java application.yml、Python config.py 通过 WORKFLOW_STORAGE_ROOT、PYTHON_STORAGE_ROOT 等变量动态选择上传、Global Weights、联邦模型、验证结果、样本及作业状态目录。对应 storage 路径全部属于 C。
- service-java/storage 中目前 21 个文件扩展名为 .enc，业务上属于上传加密文件。
- 当前无 Java、Python、Node、MySQL、Docker 或 Nginx 相关进程出现在本次进程快照中；stage5c_diagnostics 最后修改时间为 2026-10-16。由于进程快照是瞬时的，未来整理前仍须重新确认日志无进程写入。
- root context 中的 .runtime 虽已被 .dockerignore 排除，但 zhongjianchanwu、stage5c_diagnostics、backup、dump-*.sql、根目录命令输出、.env.*、通用日志与 Python 缓存当前没有全部精确排除。
- Dockerfile 使用显式 COPY 路径，但前端 Dockerfile 会 COPY frontend-web 整个目录；当前已排除 node_modules/dist，未精确排除所有 .tmp/IDE 文件和嵌套 Python bytecode。

## 8. 未来迁移安全建议

后续实际整理应分批逐项执行，不以目录名或 Git 忽略状态替代用途核查：

1. 每次只处理一个已列为 A 的文件/小组；开始前记录原路径、大小、修改时间、Git 状态及 SHA-256。
2. 先检查目标目录同名文件；不得覆盖。目标为 zhongjianchanwu 下按 logs、diagnostics、temporary、experiment-reports、migration-manifest 分层。
3. 先复制到目标并核对 SHA-256 和数量，确认一致后再由维护者决定是否移除原路径；本轮不执行任何步骤。
4. 失败时从已校验目标恢复原路径；不改变源码引用、配置、启动脚本、Docker 挂载和业务数据库。
5. 对 B 类先确认敏感性、Git 跟踪/历史、运行进程、程序引用、文档链接和是否为离线构建所需；确认前保持原位。
6. C 类不进入中间产物目录。尤其不要移动 .runtime、service-java/storage、service-python/app/storage、模型/数据集、MySQL 数据、环境配置或正式文档。
7. 移动已跟踪文件前，先确定是否应在 Git 中保留重命名历史；不得用删除式清理掩盖历史来源。

## 9. Git 和 Docker 忽略规则建议（仅建议，本轮未修改）

当前 .gitignore 已有通用日志、Python 缓存、node_modules、dist、target、.runtime、部分 storage 和 SQL dump 规则。未来可考虑追加精确根路径：

    /zhongjianchanwu/
    /stage5c_diagnostics/
    /e --env-file*

根目录异常路径规则仅用于防止误纳入快照，不会删除本地文件。Stage5C 文档是否应跟踪需逐份决定，不建议用全局 *.md 规则排除。

当前 .dockerignore 已有 .env、.runtime、docs、node_modules、dist、target 等规则。考虑追加：

    **/.env*
    /zhongjianchanwu/
    /stage5c_diagnostics/
    /e --env-file*
    /backup/
    /dump-*.sql
    *.log
    **/__pycache__/
    **/*.py[cod]
    **/.pytest_cache/
    /service-java/storage/

其中 .env.* 排除针对 build context，不影响 Compose 在宿主机解析 env 文件；实施前应按当前 Compose 启动方式核对。/service-java/storage/ 是为避免根 context 携带加密上传资产的精确保护规则。当前 service-python/app/storage 已在 .dockerignore 中列出，.runtime 也已排除。以上规则只供后续评审，未编辑任何忽略文件。

## 10. 风险与待确认事项

| 风险 | 级别 | 当前处置 |
|---|---|---|
| .env.example 已跟踪且与本地真实环境存在凭据值重合 | 高 | 未读取或记录值；本轮不修改。需要维护者执行凭据轮换及仓库可见性审查 |
| .env.local-server.example 与本地配置存在凭据值重合，且 .dockerignore 未排除 .env.* | 高 | 不移动/不改；后续先确认宿主机 build context 安全 |
| stage1c-cookie.txt 与含 INSERT 的历史 SQL 备份已跟踪 | 高 | 留原位，标为敏感；不要纳入普通归档或新增快照 |
| .runtime/local-server 有数 GB storage 和 MySQL 数据 | 高 | C，严禁整目录归档或清理 |
| 上传资产 service-java/storage/*.enc 与 jobs.json | 高 | C，业务运行数据原位保留 |
| Stage5C/Java/Python 日志含凭据或 Cookie 标记 | 中高 | B，脱敏审阅前不移动 |
| 动态 storage/env 路径和 Compose 宿主机 bind mount | 高 | C，移前必须解析实际运行 env 与宿主机路径 |
| 645 MB 缓存/历史候选尚未逐项确认 | 中 | B，不整批迁移 |
| .dockerignore 缺少归档目录和 .env.* 精确排除 | 中高 | 仅提出建议，未修改 |

## 11. 本轮结论

- A 类：138 个文件，3,951,996 字节，可供下一轮逐项归档评估。
- B 类：23,454 个文件，645,293,951 字节，待确认；其中包含敏感数据、Git 跟踪资料、依赖缓存和阶段报告，不能批量移动。
- C 类主要目录：正式源码和测试目录、docker/、scripts/、正式 SQL/协议文档、.runtime/、service-java/storage/、service-python/app/storage/、数据库/模型/数据集及全部环境配置。
- 特别高风险路径：.env.example、.env.local-server.example、stage1c-cookie.txt、backup/workflow_before_stage1b.sql、.runtime/local-server/mysql-data、.runtime/local-server/storage、service-java/storage/model-uploads、stage5c_diagnostics/。
- 本轮没有运行测试、部署或模型验证；本报告不代表全链路业务测试通过。
- GitHub 快照分支只依据当前本地远端跟踪引用记录；本轮没有推送、fetch 或重新验证远端 Tag/可见性。
- 所有被识别的缓存、日志、诊断资料、备份、模型和业务数据仍在原路径；本轮未执行文件迁移、删除或清理。

后续恢复/核对源码可使用现有 Git 快照分支；Git 快照不含本地数据库、MySQL Volume、真实权重、数据集、上传资产、.runtime 与 storage 业务数据，这些必须单独安全备份，不能把源码仓库视作完整业务数据备份。

