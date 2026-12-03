# CentOS 7 CPU 新业务库初始化静态审查

日期：2026-10-19。目标：现有独立 MySQL 8.4.8 容器内的 `workflow_platform` **全新、空业务库**。服务器当前状态来自用户描述；本轮没有连接服务器、运行 Docker、执行 SQL、安装依赖或修改业务代码。新增的 [`centos7_cpu_fresh_init.sql`](centos7_cpu_fresh_init.sql) 是**待人工审核的候选文件**，不是已验收的生产迁移。

## 1. 结论

从现有源码可以可靠整理出 **8 张表的候选最终结构**，以及当前代码使用的两条 Model Definition 基础数据。候选文件把基础 schema 已吸收的历史迁移与真正缺失的字段合并为单次建表，不含 `DROP`、`DELETE`、`UPDATE`、`TRUNCATE`、账号或密码；明确 `USE workflow_platform`，且没有跨库限定名。它只适合**确认没有任何业务表和记录**的新库。`CREATE TABLE` 未使用 `IF NOT EXISTS`，遇到已有表会报错，避免悄悄接受不一致结构；MySQL 文档也说明 `IF NOT EXISTS` 不校验既有表结构。[MySQL 8.4 CREATE TABLE](https://dev.mysql.com/doc/refman/8.4/en/create-table.html)

本轮生成文件的 SHA-256：`c223316efbcc96ef5ead8628723394fc7fd6233610b7ef67b5e74819bf8aa48e`。文件若修改，应重新计算并重新审核。

**目前具备候选结构和模型定义数据；尚不具备“可直接在生产执行并完成整套业务初始化”的条件。** 必须先由用户确认目标库确为空、账号初始化方式与公开注册的访问范围，并在隔离的 MySQL 8.4.8 空库完整演练候选脚本、核对 `SHOW CREATE TABLE` / 基础数据 / Java 启动与模型定义可用性。尤其不能把结构初始化与唯一 SERVER 账号初始化混为一项。当前 Spring Boot 没有自动建表或账号 seed；生产 Compose 也没有挂载自动初始化 SQL。

## 2. SQL 来源与顺序关系

| 文件 | 实际内容 | 新库处理 |
|---|---|---|
| `docs/sql/000_init_workflow_platform_schema.sql` | 7 张基础表，已经包含多数后续字段；开头 `DROP TABLE IF EXISTS` 7 次；`workflow_model_upload.model_asset_id` 上有两个同列索引 | 仅用于推导表结构；**原文件不可直接执行** |
| `service-java/sql/20260408_fix_workflow_model_upload_schema.sql` | 补上传资产 ID、token 到期时间及索引 | 基础 schema 已包含；不重复运行 |
| `service-java/sql/20260409_add_workflow_model_upload_server_model_asset_id.sql` | 补服务端资产 ID 及索引 | 基础 schema 已包含；不重复运行 |
| `docs/sql/20260412_add_result_file_path_to_standalone_validation.sql` | 加 `result_file_path` | 基础 schema 已包含；不重复运行 |
| `docs/sql/20260419_asset_deployment_refactor.sql` | 资产路径来源字段、文件路径可空及旧数据回填 | 基础 schema 已包含最终列；新库无历史数据，不运行旧 `ALTER/UPDATE` |
| `docs/sql/20260419_local_registry_and_temp_validation.sql` | 资产 `record_mode` / `last_check_*`、独立验证临时输入字段及资产 ID 可空 | 基础 schema **尚缺**；已按原定义并入候选建表。原文件使用 MySQL 8.4 不支持的 `ADD COLUMN IF NOT EXISTS`，不得直接执行 |
| `docs/sql/20260505_result_retention_governance.sql` | 工作流结果保留字段、索引及历史回填 | 基础 schema 已有 3 列，**缺索引**；候选只补该索引，不运行重复加列脚本 |
| `docs/sql/20260508_privacy_mechanism_prototype.sql` | DP、shuffle、secure aggregation 字段和历史策略回填 | 基础 schema 已有最终列；不重复运行。旧数据 `FEDAVG`→`FEDML` 回填与新库无关 |
| `docs/weights-protocol/STAGE1B_SQL.sql` | `model_definition` 表、`workflow.model_definition_id` 及索引、YOLO 定义 seed | 候选采纳表、列、索引与**原始 seed 内容**；不运行其动态迁移过程 |
| `docs/weights-protocol/STAGE5A_SQL.sql` | InternImage 定义 seed，无建表 | 候选采纳**原始 seed 内容**；位于 YOLO seed 后 |
| 根目录 `dump-workflow_platform-202604171516.sql` | 历史业务数据库转储，含 `DROP` 和旧结构/数据 | 敏感历史备份，**完全排除**；未用它生成基础数据 |

现有原始脚本不能简单按日期顺序全部执行：基础脚本会删表；早期迁移已被基础脚本吸收，重复 `ADD COLUMN` / 建索引会失败；`20260419_local_registry_and_temp_validation.sql` 的 `ADD COLUMN IF NOT EXISTS` 不在 MySQL 8.4 `ALTER TABLE` 语法中。[MySQL 8.4 ALTER TABLE](https://dev.mysql.com/doc/refman/8.4/en/alter-table.html) 因此**新库实际建议顺序是：空库前置检查 → 候选单文件一次执行（审核和演练通过后）→ 结构与定义核验 → 独立账号初始化**。不要先执行原基础脚本再执行候选文件，也不要执行全部旧迁移。

## 3. 最终表与代码对照

静态比对了 8 个 `service-java/src/main/java/com/workflow/entity/` 实体、`WorkflowModelUploadMapper.xml`、相关 Mapper/Service 查询及 `application.yml`。MyBatis-Plus 实体字段按下划线映射；候选每张表都覆盖其实体字段，未发现实体字段缺列、同表重复列名或同列完全重复索引定义。下表字段数包含主键，索引数为候选中的普通/唯一二级索引，不含主键。

| 表 | 字段数 / 二级索引数 | 必须满足的链路与关键列 |
|---|---:|---|
| `sys_user` | 10 / 4 | 登录、CLIENT/SERVER 用户关联；`password_hash`、`role_code`、状态及用户名/邮箱唯一键 |
| `model_definition` | 21 / 4 | 模型定义注册、完整性校验；JSON、两个 SHA、Runtime Profile、类别/状态 |
| `model_asset` | 26 / 5 | 客户端/服务端模型资产、Global Weights 登记；路径来源、`record_mode`、`last_check_*` |
| `dataset_asset` | 27 / 5 | 数据集与验证输入；路径来源、`record_mode`、`last_check_*` |
| `workflow` | 51 / 7 | 双模型工作流、FedAvg、任务/指标/结果；新增 `model_definition_id`，并保留结果保留、DP/shuffle/secure aggregation 字段与索引 |
| `workflow_model_upload` | 25 / 5 | 多客户端加密上传、token、权重与聚合状态；服务端解密资产 ID；同列重复索引只保留 `idx_wmu_model_asset_id` |
| `workflow_step` | 11 / 2 | 工作流步骤和进度历史 |
| `standalone_validation` | 24 / 6 | 独立验证、临时输入和结果；`model_asset_id` / `dataset_asset_id` 可空、`input_mode` / `retain_input` / 清理状态 |

基础 schema 和候选均没有外键约束；这是对现有结构的忠实整理，不自行增加新的删除级联或关系约束。`workflow_model_upload.federated_weight` 在既有 SQL 是 `decimal(10,4)`，Java 实体/VO 则为 `Integer`；当前上传代码写入整数 `1`，静态检查不能证明将来小数权重会安全往返映射。候选保留既有 SQL 类型，不自行改变 FedAvg 合同；这是后续类型审查项。候选的索引覆盖 `workflow.model_definition_id`、`workflow.result_retention_status`、上传资产关联、状态/创建时间及用户/资产检索。部分复合索引与单列索引前缀重叠属于原结构，未在本轮做性能重构。

当前没有独立的 `global_weights` 或 `python_job` 数据表：聚合权重文件位于共享存储，并通过 `model_asset`、`workflow.federated_model_asset_id` 与上传记录关联；Python 任务存储路径来自 `PYTHON_JOB_STORE_FILE`。工作流与独立验证的状态、指标和结果路径分别在 `workflow` 与 `standalone_validation` 中。因此不凭业务名称额外猜造表。

Java 的 `application.yml` 使用 `jdbc:mysql://mysql:3306/workflow_platform`、MySQL Connector/J，按 `Asia/Shanghai` 处理连接时区；表为 `InnoDB` / `utf8mb4`，`sys_user` 保持原来的 `utf8mb4_general_ci`，其他表以原定义使用 `utf8mb4_0900_ai_ci`。执行前要现场核对实际 `@@version`、库字符集/排序规则、`@@sql_mode` 和会话时区。`DeploymentStartupRunner` 建立文件目录和运行清理，没有建表/seed；Python 通过 Java 提供的定义和共享资产路径工作，不自行访问这些 MySQL 表。

## 4. 必要基础数据：两条 Model Definition

候选沿用原始 SQL seed，分别为：

- `YOLOV8N_SHEEP_V1`：1 类检测，`YOLO_RUNTIME_V1`，`ENABLED`；来自 `STAGE1B_SQL.sql`。
- `INTERNIMAGE_T_UPERNET_WHEAT_V1`：480×480、3 类分割、ignore index 255，`INTERNIMAGE_RUNTIME_V1`，`ENABLED`；来自 `STAGE5A_SQL.sql`。

静态验证：两条 SQL 内嵌 JSON 在按 MySQL 常规反斜杠转义解析后，与 `service-python/app/model_definitions/` 下对应 JSON 的对象完全一致；按项目 `CANONICAL_JSON_SHA256_V1` 算法计算的定义摘要和架构摘要均与两条定义中的值一致。候选没有编造新的 Model Definition，也没有模型权重、数据集或历史资产记录。Java 的 `ModelDefinitionServiceImpl` 要求定义行、JSON 各字段、SHA、类别和 Runtime Profile 一致，并由 Python 检查 Runtime 可用性；**只插入 seed 不等于真实模型验证通过**。

现有 InternImage 定义 JSON 中的 `runtimeRequirements.cudaRequired` 仍为 `true`，而当前 CPU Runtime Profile 在 CPU 模式声明 CUDA/GPU 非必需。静态代码中的可用性检查采用 Runtime Profile 的设备能力，未发现直接用定义 JSON 内该字段拒绝 CPU 的逻辑；本地 CPU 成功记录也支持当前链路可运行。两者的元数据语义不一致应由模型协议负责人确认；本轮不能擅自改 JSON，否则定义 SHA/模型合同都会改变。

## 5. MySQL 8.4.8 语法与执行风险

- MySQL 8.4 `ALTER TABLE` 官方语法列出 `ADD [COLUMN] col_name ...`，**没有** `ADD COLUMN IF NOT EXISTS`；候选直接在 `CREATE TABLE` 中定义这些列，不使用该迁移语法。[官方语法](https://dev.mysql.com/doc/refman/8.4/en/alter-table.html)
- `CREATE TABLE`、原生 `JSON`、`CAST(... AS JSON)` 和 `JSON_ARRAY` 在 MySQL 8.4 文档中有定义；候选复用原 seed 语句，尚未在目标 8.4.8 实际执行。[CREATE TABLE](https://dev.mysql.com/doc/refman/8.4/en/create-table.html)、[JSON 值构建](https://dev.mysql.com/doc/refman/8.4/en/json-creation-functions.html)
- 两条原 seed 的 JSON SQL 字符串依赖标准 MySQL 反斜杠转义。若目标 `@@sql_mode` 包含 `NO_BACKSLASH_ESCAPES`，需先分析 seed 解析结果，不可直接执行；即使语法接受，也可能使 JSON `displayName` 与列值不一致或摘要校验失败。
- 候选包含 8 次 `CREATE TABLE` 和 2 次只针对 `model_definition` 的 `INSERT ... SELECT ... WHERE NOT EXISTS`。没有数据回填、账号创建或删除语句。它不是可反复运行的迁移：已存在同名表时会失败；DDL 失败后可能已有部分表，不能盲目重试或清空，应先保留现场并核对。
- 根目录旧数据库转储含历史数据和删表语句；不能用它作为新库初始化。独立生产 Compose 不会自动运行 SQL，MySQL Healthy 仅说明服务器存活。

## 6. 正式执行前的人工核对与验收

**执行前只读检查**：确认连的是预期 MySQL 容器和 `workflow_platform`，`SELECT @@version, @@version_comment, DATABASE(), @@sql_mode, @@time_zone, @@character_set_database, @@collation_database;`；从 `information_schema.TABLES` 列出该库已有表并确认**业务表数为 0**；检查拟执行 SQL 的账号只对预期库有必要的 DDL 权限，业务用户 `workflow` 不需要长期持有 DDL 权限；记录候选 SQL SHA-256、审查版本、备份/回滚方案。不能仅凭 Docker Healthy 判断库为空。若已有任何业务表或数据，停止，改走迁移评估。

**隔离演练**：在与目标同版本的、独立空 MySQL 8.4.8 库上执行候选 SQL 一次；检查 8 张表、列类型/可空/默认值/索引、`SHOW CREATE TABLE`、两条 `model_definition` 的 `code`/状态/类别/运行 Profile/JSON SHA。复核定义可被 Java 读出，Python 完整性与 CPU Runtime 可用性检查通过。此项未由本轮执行，因此不能称 MySQL 8.4.8 实测通过。

**生产执行顺序（须在用户审核后手动进行）**：① 重新确认生产库与连接身份、空库和权限；② 复制并校验审核版候选 SQL；③ **只运行 `centos7_cpu_fresh_init.sql` 一次**；④ 对照 8 表、关键列/索引和两条模型定义进行只读验收；⑤ 按另行批准的安全流程建立唯一 SERVER 账号并验证登录；⑥ 再验证 Java/Python、两个 CPU Runtime、上传/FedAvg/验证业务。不要另外运行旧基础脚本或历史迁移。若演练发现候选与目标 MySQL 不兼容，先修订候选并重新审核，不在生产现场临时改 SQL。

## 7. 独立决策与阻塞

1. **目标空库确认**：用户需提供现场只读表清单、版本/SQL mode/字符集以及连接身份结果。候选脚本没有自动清空或覆盖机制。
2. **SERVER 账号流程**：仓库没有安全的一次性 SERVER seed，且 `AuthServiceImpl.register` 使用请求中的 `roleCode`；`SecurityConfig` 允许未认证访问 `/api/auth/register`。本候选只建 `sys_user` 空表，**不会创建账号**。唯一 SERVER 用户名、邮件、密码生成与 BCrypt 哈希输入/回收，以及注册入口的网络暴露策略，须由用户另行决定和审核；本轮不改注册/授权逻辑。
3. **模型定义元数据**：是否接受 InternImage 定义内原有 `cudaRequired=true` 与 CPU Runtime Profile 的不一致，须由协议负责人确认；不应在数据库初始化时直接篡改 JSON/SHA。
4. **类型一致性**：`federated_weight` 的 SQL decimal 与 Java Integer 对未来非整数权重有风险；本轮不改算法或字段合同。
5. **目标版本演练**：所有列/索引与源码的静态覆盖检查已过，但尚未在 MySQL 8.4.8 执行；生产执行前必须先做隔离空库演练并保存验收结果。

账号、模型权重和数据集属于独立事项。新库的两个模型定义不会附带真实权重、Manifest、数据集、历史工作流或验证结果。
