# 部署前 GitHub 快照审查报告

> 旧仓库历史记录。独立归档的构建与恢复方式见 [PROJECT_RECOVERY.md](../PROJECT_RECOVERY.md)。

审查日期：2026-10-17（Asia/Shanghai）
项目目录：D:\workspace\workflow-platform
结论：当前完整源码尚未生成快照提交，也未推送。安全检查发现公开 GitHub 历史中已有疑似会话凭据、与本地真实配置一致的凭据模板及含用户/业务记录的 SQL 备份。按本次任务的安全要求，停止创建可推送的快照，不重写历史、不修改真实配置、不删除或移动任何文件。

## 1. 项目结构与正式源码

### 主要目录

| 目录 | 职责 | 检查结论 |
|---|---|---|
| frontend-web | Vue 3、TypeScript、Vite、Element Plus 页面、API、交互状态与单元测试 | 正式源码完整；当前有 16 个已跟踪文件修改和 12 个新增源码/测试文件 |
| service-java | Spring Boot、MyBatis-Plus、控制器、DTO、服务、Mapper、SQL 与 Java 测试 | 正式源码完整；当前有 22 个已跟踪修改和 3 个新增 DTO/测试文件 |
| service-python | FastAPI 业务 API、协议、模型包检查、FedAvg、Runtime 客户端、任务处理与测试 | 正式源码完整；当前有 11 个已跟踪修改和 1 个新增测试文件 |
| service-yolo-runtime | YOLO Runtime、权重兼容性/验证、运行时探测与测试 | 正式源码已跟踪；本轮没有新增正式源码 |
| service-internimage-runtime | InternImage Runtime、模型模板、权重检查、分割指标、Runtime 测试 | 正式源码完整；当前有 6 个已跟踪修改和 4 个新增源码/测试文件 |
| docker、根目录配置 | Docker Compose、MySQL 初始化、Gateway/Nginx、部署与启动脚本 | 正式部署文件已跟踪；Compose 配置解析通过，未启动容器 |
| docs、service-java/sql | 技术说明、Schema、迁移和协议文档 | 已跟踪文档/迁移存在；新增专项修复审查文档已逐项分类（见下文） |

目前 Git 记录有 427 个已跟踪文件；逐项存在性检查为 427/427。HEAD 中包含工作流、Model Definition、客户端资产、权重协议、FedAvg、Global Weights、YOLO/InternImage Runtime、数据集与验证结果等正式业务代码。

### 已修改的正式源码（55 个文件）

前端 16 个：
- frontend-web/package.json
- frontend-web/src/api/validation.ts、frontend-web/src/api/workflow.ts
- frontend-web/src/components/StandaloneValidationWorkbench.vue、ValidationResultCard.vue
- frontend-web/src/components/dashboard/OverviewDashboard.vue
- frontend-web/src/components/dataset/DatasetManagePanel.vue
- frontend-web/src/components/model/ModelManagePanel.vue
- frontend-web/src/views/LoginView.vue、RegisterView.vue
- frontend-web/src/views/client/ClientValidationView.vue、ClientWorkflowManageView.vue、ClientWorkflowProgressView.vue
- frontend-web/src/views/server/ServerValidationView.vue、ServerWorkflowManageView.vue、ServerWorkflowProgressView.vue

InternImage Runtime 6 个：
- service-internimage-runtime/app/definition_check.py、main.py、model_template.py、schemas.py、weights_compatibility.py
- service-internimage-runtime/tests/test_runtime.py

Java 22 个：
- service-java/src/main/java/com/workflow/controller/ValidationResultController.java、WorkflowController.java
- service-java/src/main/java/com/workflow/dto/python/PythonCreateJobRequest.java
- service-java/src/main/java/com/workflow/dto/validation/ValidationResultSampleVO.java、ValidationResultViewVO.java
- service-java/src/main/java/com/workflow/dto/workflow/CreateWorkflowRequest.java
- service-java/src/main/java/com/workflow/mapper/WorkflowMapper.java
- service-java/src/main/java/com/workflow/service/ValidationResultService.java、WorkflowService.java
- service-java/src/main/java/com/workflow/service/impl/AssetStorageService.java、DatasetAssetServiceImpl.java、ValidationImageCacheService.java、ValidationResultServiceImpl.java、WorkflowServiceImpl.java、WorkflowWeightsValidationPreparationService.java
- service-java/src/main/java/com/workflow/service/python/PythonJobClient.java
- service-java/src/test/java/com/workflow/service/impl/WorkflowServiceImplCallbackTest.java、WorkflowServiceImplCreateWorkflowTest.java、WorkflowServiceImplReadModelDefinitionTest.java、WorkflowServiceImplStartPythonJobTest.java、WorkflowWeightsValidationPreparationServiceTest.java
- service-java/src/test/java/com/workflow/service/python/PythonJobClientTest.java

Python 11 个：
- service-python/app/api/jobs.py、model_definitions.py
- service-python/app/core/config.py
- service-python/app/models/request_models.py
- service-python/app/schemas/model_protocol.py
- service-python/app/services/internimage_runtime_client.py、result_service.py、weights_validation_v1_service.py
- service-python/app/workers/task_runner.py
- service-python/tests/test_internimage_runtime_registry.py、test_weights_validation_v1.py

### 新增的正式源码和测试（20 个文件）

这些文件均位于正式源代码或测试目录，按用途判断应保留：
- 前端工具函数：frontend-web/src/utils/datasetSelectionState.ts、validationResultPresentation.ts、workflowProgressState.ts、workflowUploadReadiness.ts、workflowUploadSelection.ts
- 前端测试：frontend-web/tests/datasetSelectionState.test.ts、validationResultCardContract.test.ts、validationResultPresentation.test.ts、workflowCreateAssetSelection.test.ts、workflowProgressState.test.ts、workflowUploadReadiness.test.ts、workflowUploadSelection.test.ts
- InternImage 源码：service-internimage-runtime/app/segmentation_metrics.py、weights_validation.py
- InternImage 测试：service-internimage-runtime/tests/test_model_template_test_cfg.py、test_weights_validation.py
- Java DTO：service-java/src/main/java/com/workflow/dto/validation/SegmentationClassMetricVO.java
- Java 测试：service-java/src/test/java/com/workflow/service/impl/ValidationResultServiceImplDualModelTest.java、ValidationResultServiceImplStage5CTest.java
- Python 测试：service-python/tests/test_stage5c_result.py

新增前端工具函数、DTO、InternImage Runtime 与上述测试未被忽略规则排除；它们不会因“未跟踪”而被当作垃圾文件。

### 测试、Schema、依赖和配置文件

- 正式测试位于 frontend-web/tests、service-java/src/test、service-python/tests、service-yolo-runtime/tests、service-internimage-runtime/tests。
- Schema/迁移包括 docs/sql 下 6 个文件、service-java/sql 下 2 个迁移、docs/weights-protocol 下的阶段 SQL，以及 docker/mysql/init/000_init_workflow_platform_schema.sh。
- 已有依赖描述包括 frontend-web/package.json 与 package-lock.json、service-java/pom.xml、service-python/requirements.txt 和 requirement.txt、两个 Runtime 的 requirements.txt。
- 已跟踪部署文件包括 docker-compose.yml、5 个服务 Dockerfile、nginx.conf、.dockerignore、.env.example、启动/停止/预检脚本。
- .env.example 虽被命名为示例文件，但其数据库密码和回调密钥字段与本机真实 .env 中的对应值逐项相同，因此不能作为安全模板上传或继续公开。不得在本报告中记录这些值。
- .env.local-server.example 被 .gitignore 忽略；其数据库字段与本机 .env.local-server 匹配，回调密钥字段与本机 .env 匹配。没有使用 git add -f 纳入快照。

### 新增专项技术文档（12 个文件）

判定为近期业务行为/修复维护记录，适合保留在正式文档区的 10 个文件：
- docs/CLIENT_MODEL_ASSET_UPLOAD_FIX.md：客户端模型资产与上传就绪状态，纳入
- docs/DUAL_MODEL_RESULT_UI_REFACTOR_REPORT.md：双模型结果与指标/图片契约，纳入
- docs/FINAL_VALIDATION_RESULT_UI_AUDIT.md：验证结果展示审查，纳入
- docs/MULTI_MODEL_UPLOAD_AND_SCORE_AUDIT.md：多模型上传及评分规则，纳入
- docs/STAGE5C_FINAL_FIX_REPORT.md：InternImage 代码交接记录；文档明确不是生产验收，纳入时也不能据此宣称生产稳定
- docs/UPLOAD_BUTTON_ROOT_CAUSE_AND_FIX.md：上传按钮诊断与修复，纳入
- docs/WORKFLOW_UI_ISSUES_AUDIT_AND_FIX.md：工作流 UI 问题及修复，纳入
- docs/YOLO_ACCURACY_DISPLAY_FIX.md：YOLO 指标显示规则，纳入
- docs/YOLO_SCORE_AND_WORKFLOW_CREATE_UI_FIX.md：YOLO 评分与工作流创建，纳入
- docs/weights-protocol/STAGE5C_MANUAL_TEST.md：手动测试说明，纳入文档候选；本轮没有执行其中的 Docker/GPU 步骤

判定为单次实验/故障报告，不进入正式源码快照，但保留原位：
- docs/weights-protocol/STAGE5C_INFERENCE_FAILURE_REPORT.md：一次推理失败的诊断报告
- docs/weights-protocol/STAGE5C_REPORT.md：Stage5C 实验结果记录，可能随实验变化，不作为长期部署文档

## 2. Git 工作区与文件去向

### Git 基线

- 当前分支：main
- 本地 HEAD：273bb650446a7805db131cbd1fa91ddaff21ef4f
- 本地 origin/main：273bb650446a7805db131cbd1fa91ddaff21ef4f
- GitHub API 查询的公开 main：273bb650446a7805db131cbd1fa91ddaff21ef4f
- 本地 main 与远程 main 基线一致。git log -5 实际只有 2 个提交。

### 必须进入安全快照的正式改动

预期包括上面列出的 55 个已修改正式源码/测试文件、20 个新增正式源码/测试文件、判定保留的 10 个技术文档，以及经过安全处理的非敏感部署模板。当前没有暂存文件；由于安全门禁未通过，这些项目改动仍保留在工作区，尚未生成提交。

### 中间产物、日志和无效文件

本轮只识别，不移动或删除：

- stage5c_diagnostics/ 下的日志、错误摘要、健康检查与运行状态文件：
  - 根目录：internimage-errors.txt、internimage-runtime.log、java-errors.txt、python-errors.txt、runtime-health.txt、service-java.log、service-python.log、services.txt
  - gpu_retest/：internimage-runtime.log、service-python.log
  - inference_failed/：gpu-status.txt、internimage-runtime.log、runtime-state.json、service-java.log、service-python.log、services.txt
  - inference_full/：internimage-full.log、java-full.log、python-full.log
  - latest_failure/：internimage-runtime.log、service-java.log、service-python.log、services.txt、yolo-runtime.log
  - 这些是 Stage5C 诊断与实验记录，不是源码，全部排除。
- 根目录 4 个异常命名文件：
  - e --env-file .env.local-server --profile model-runtime build --progress=plain gateway
  - e --env-file .env.local-server --profile model-runtime build --progress=plain service-java gateway
  - e --env-file .env.local-server --profile model-runtime config --quiet
  - e --env-file .env.local-server --profile model-runtime config --services
  - 根据文件名与内容特征判定为 Compose 命令输出/终端重定向误操作产物，全部排除。
- stage1c-cookie.txt：已跟踪的 Cookie/不透明字段文件，安全风险，不应进入新的快照。
- stage3-fedavg-error.txt：已跟踪的调试错误输出，不是正式源码。
- backup/workflow_before_stage1b.sql：已跟踪的历史数据库备份，不是 Schema。
- 本机数据库转储 dump-workflow_platform-202604171516.sql：被 .gitignore 排除，保留原位，不纳入快照。
- 本机真实配置 .env、.env.local-server 及阶段备份：被 .gitignore 排除，保留原位，不纳入快照。
- .runtime/ 当前约 6.34 GB，含真实权重/联邦输出；service-java/storage 约 138 MB；service-python/app/storage 存在本地资产；均排除。
- frontend-web/node_modules 约 179 MB、frontend-web/dist 约 1.6 MB、service-java/target 约 3.3 MB、.m2/.m2home/.m2repo、pytest 缓存与本地沙盒均为生成物/缓存，排除。
- 数据集、上传权重、Global Weights、Docker Volume、验证图片等只保留本地；没有启动或清理它们。
- 本轮未发现其他无法判断用途的未跟踪文件：未跟踪候选已按正式源码/测试、技术文档、Stage5C 诊断、异常命令输出分类。

### .gitignore 与 .dockerignore

- .gitignore 正确排除了 .env、.env.*、数据库转储、运行时存储、模型缓存、构建目录和语言缓存；.env.example 是显式例外，但当前文件内容与真实配置相同，不能因此认定安全。
- Compose 的服务 build context 为项目根目录；.dockerignore 只排除 .env，没有排除 .env.*。因此 .env.local-server 及阶段备份可能进入 Docker 构建上下文并传给构建引擎。Dockerfile 没有把根目录配置文件 COPY 进镜像，但构建上下文仍有暴露风险。此项本轮仅记录，未改配置、未启动 Docker。
- 有源码文件不在 Git 忽略规则内；新增的 20 个源码/测试文件都能由 Git 作为非忽略文件识别。

## 3. 敏感信息与完整性

### 阻塞 GitHub 推送的发现

1. 远程 origin 是 https://github.com/OWNER/PRIVATE_REPOSITORY.git，GitHub API 确认仓库 visibility 为 public。
2. 公共仓库 main 与本地 HEAD 完全相同，因此以下已跟踪内容存在于公开历史：
   - .env.example 中数据库密码和回调密钥字段，与本机真实 .env 中的对应值逐项匹配。
   - stage1c-cookie.txt 是非空 Cookie/不透明字段文件，按可能的会话凭据处理。
   - backup/workflow_before_stage1b.sql 含 7 条 INSERT 语句，覆盖 sys_user、dataset_asset、model_asset、workflow 等表；检测到邮箱/手机号样式内容及密码哈希样式内容。未在报告中记录字段值。
3. .env.local-server.example 虽未跟踪，但其数据库凭据字段与本机 .env.local-server 对应值相同，回调密钥字段与本机 .env 对应值相同，不能上传。
4. stage3-fedavg-error.txt 是已跟踪诊断日志。虽未发现上述模式匹配，仍不属于项目正式源码。
5. 对新增/修改候选文件的模式扫描未发现私钥、AWS/GitHub Token、JWT、密码哈希、邮箱或手机号样式内容；此扫描不替代凭据审查。环境中未安装 gitleaks、trufflehog 或 detect-secrets。
6. 由于已提交敏感材料位于公开历史中，仅在新提交里移除文件、增加忽略规则或删掉工作区文件都不能消除历史暴露。本轮没有重写历史、修改真实配置或推送。

### 建议的安全处理

- 将 .env.example 和 .env.local-server.example 中疑似已公开/复用的数据库密码、回调密钥视为已泄露，尽快轮换；如 SQL 中的用户记录不是纯合成数据，按相应的数据暴露流程处理，并重置受影响账户凭据。
- 使 stage1c-cookie.txt 中可能仍有效的会话失效。报告不包含其值。
- 由仓库所有者确认公开仓库是否符合项目保密要求。当前状态不能视为符合“不得公开凭据和业务数据”的要求。
- 不要直接推送本次工作树。先由所有者决定私有化现有仓库、通过授权流程处理历史暴露，或使用经审核的私有干净仓库；本轮未代为改可见性或重写历史。
- 另外恢复本地 Git 推送认证后再执行远程操作。本次 gh auth status 显示本机 GitHub CLI token 无效；git ls-remote 的 SSH 子进程因 Windows ACL 错误 NtCreateDirectoryObject 失败。没有尝试 push，也没有反复修改 Git 配置。

## 4. 本地验证结果

| 项目 | 结果 | 说明 |
|---|---|---|
| 前端现有单元测试 | 通过 | npm run test:model-definition：64 passed |
| 前端 TypeScript 检查 | 通过 | npm run type-check，vue-tsc --build |
| Vite 构建 | 通过 | 输出到任务临时目录，没有覆盖 frontend-web/dist；存在大于 500 KB 的 chunk 警告 |
| Java JDK 检查 | 未满足项目版本 | 当前 java 为 1.8.0_482；pom.xml 配置 Java 21 |
| Java Maven 主源码编译 | 未验证当前源码 | 普通离线 compile 报 BUILD SUCCESS，但日志显示 Nothing to compile；隔离输出触发完整编译后，现有 JDK 无法编译 Java 21 源码 |
| Java 定向测试 | 未执行成功 | WorkflowServiceImplCreateWorkflowTest 需要的 Surefire 3.5.3 依赖不在本地缓存；离线模式不能下载，未安装依赖 |
| Python 语法 | 通过 | 对 55 个 service-python、YOLO、InternImage app Python 文件做 AST 解析，0 个语法错误 |
| service-python 测试 | 通过 | 95 passed、1 skipped、3 subtests passed |
| InternImage Runtime 测试 | 通过 | 54 passed、1 skipped |
| YOLO Runtime 测试 | 通过 | 17 passed、3 subtests passed |
| Docker Compose 静态配置 | 通过 | docker compose --profile model-runtime config --quiet；没有启动容器或服务 |
| Git 差异格式 | 通过 | git diff --check 无空白错误 |
| 跟踪文件存在性 | 通过 | 427 个已跟踪路径全部存在 |

Python 测试初次运行受沙盒临时目录权限影响；改用已允许的任务临时目录并禁用 pytest 缓存后，上表所列测试通过。测试范围不包括 Docker 服务、数据库、真实 FedAvg、GPU 推理或全链路业务验收。本报告不把当前版本称为全链路测试通过或生产稳定版本。

## 5. Git 快照信息

- 计划分支：snapshot/before-cpu-20261017
- 计划 Tag：snapshot-before-cpu-20261017
- 本地名冲突检查：分支和 Tag 当前都不存在。
- GitHub API 分支检查：远端目前只有 main；对应快照分支和 Tag 匹配查询为空。
- 快照 Commit SHA：未生成。
- 暂存文件数量：0。
- Commit 与 Tag：未创建。敏感信息检查未通过，因此没有执行暂存、提交或 Tag 操作；main 与当前工作区改动保持不变。
- 当前主分支基线 SHA：273bb650446a7805db131cbd1fa91ddaff21ef4f。
- 本地工作区仍有 55 个已跟踪正式文件修改、20 个新增正式源码/测试文件、12 个新增专项文档、9 个未被忽略的 Stage5C 诊断文件、4 个异常命令输出文件，以及本报告。无需提交的本地资产见第 2 节。
- 由于未暂存，git diff --cached --name-status 和 git diff --cached --check 尚未执行。

## 6. GitHub 上传结果

- 快照分支推送：否，未尝试。
- 快照 Tag 推送：否，未尝试。
- 远端快照 Commit SHA 一致性：不适用，远端快照引用不存在。
- 当前代码能否从 GitHub 快照恢复：不能。GitHub 目前只能恢复到基线 main 的 273bb650446a7805db131cbd1fa91ddaff21ef4f；本工作区的正式修改和新增文件仍仅在本机。
- GitHub 远程仓库地址与 origin 匹配，但其公开属性及公开历史中的凭据/业务数据使本次推送被安全门禁阻止。CLI/SSH 认证状态也未通过检查。
- 因此不能宣布 GitHub 版本备份成功。

待所有者完成安全处置、确认目标仓库为安全可用的私有仓库，并重新生成已审核的本地分支和 Tag 后，Windows CMD 的远端操作命令为：

    cd /d D:\workspace\workflow-platform
    git push origin snapshot/before-cpu-20261017
    git push origin refs/tags/snapshot-before-cpu-20261017
    git ls-remote origin refs/heads/snapshot/before-cpu-20261017 refs/tags/snapshot-before-cpu-20261017

这些命令现在不能执行：本地尚无快照分支或 Tag，当前目标仓库公开历史也未通过安全审查。任何认证错误或远端拒绝都应停止，不要强推、覆盖 main 或覆盖 Tag。

## 7. 后续待整理清单

按“先备份，再整理”的决定，本轮没有移动或删除以下项目：

- stage5c_diagnostics/ 下所有诊断日志、健康状态和实验输出。
- 根目录 4 个以 e --env-file 开头的异常命令输出文件。
- 根目录 stage1c-cookie.txt、stage3-fedavg-error.txt 和 backup/workflow_before_stage1b.sql；它们仍在原位。前两项及 SQL 备份当前已跟踪，不能靠本轮忽略规则消除远端历史。
- 根目录 dump-workflow_platform-202604171516.sql、本机 .env/.env.local-server 与阶段备份。
- .runtime/ 下真实权重、Global Weights、上传模型和验证产物。
- service-java/storage、service-python/app/storage 下本地存储。
- frontend-web/node_modules、frontend-web/dist、service-java/target、Maven 缓存、Python 缓存及本地沙盒。

后续目录整理前，先完成 Git 历史和远程仓库安全处置；整理目录不属于本轮工作。

## 8. 版本恢复说明

目前没有本次源码快照可从 GitHub 恢复。现有 GitHub main 只能恢复到上面的基线提交，不包含此工作区的 55 个修改和 20 个新增正式源码/测试文件。

未来完成安全处置并成功推送上述分支和 Tag 后，可从快照分支恢复源码：

    # 此处的快照分支属于原仓库。新归档的克隆方式见 PROJECT_RECOVERY.md。
    cd workflow-platform
    git switch --detach snapshot-before-cpu-20261017

随后可用以下命令确认远程引用与提交：

    git ls-remote origin refs/heads/snapshot/before-cpu-20261017 refs/tags/snapshot-before-cpu-20261017
    git rev-parse snapshot/before-cpu-20261017
    git rev-parse snapshot-before-cpu-20261017^{}

Git 快照只覆盖代码、测试、配置模板、Schema/迁移和文档，不包括当前业务数据库、真实模型权重、训练/验证数据集、上传文件、Docker Volume、运行时缓存或历史验证图片。这些业务数据必须采用独立备份与恢复方案，不能把 GitHub 源码仓库当作完整业务数据备份。
