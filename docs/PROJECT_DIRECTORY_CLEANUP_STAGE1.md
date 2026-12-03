# 第一批中间产物整理记录

- 项目根目录：`D:\workspace\workflow-platform`
- 执行日期：2026-10-17（Asia/Shanghai）
- 本轮范围：审查报告 A 类中明确批准的 9 个历史文件
- 迁移结果：9/9 成功；原始文件合计 2,736,498 字节（约 2.61 MiB）
- 机器可读清单：`<project-root>/zhongjianchanwu\migration-manifest\stage1.json`

## 1. 实际迁移文件

每个文件在迁移前记录原始绝对路径、大小、SHA-256、修改时间和 Git 状态。目标路径起初均不存在。操作按单文件进行：复制、比较源文件与目标文件大小和 SHA-256、再次核验源文件未变化，然后移走原件，最后复核目标文件。9 个文件均通过全部核对。

| 原始路径 | 新路径 | 大小（字节） | SHA-256 | 迁移结果 |
|---|---|---:|---|---|
| `<project-root>/e --env-file .env.local-server --profile model-runtime build --progress=plain gateway` | `<project-root>/zhongjianchanwu\temporary\command-output\e --env-file .env.local-server --profile model-runtime build --progress=plain gateway` | 8,531 | `64B219DC17D01703291BD5A1D7F58007323C9611DE5B2055FAA33C3AC3E9AFC6` | 已迁移，哈希一致 |
| `<project-root>/e --env-file .env.local-server --profile model-runtime build --progress=plain service-java gateway` | `<project-root>/zhongjianchanwu\temporary\command-output\e --env-file .env.local-server --profile model-runtime build --progress=plain service-java gateway` | 8,531 | `64B219DC17D01703291BD5A1D7F58007323C9611DE5B2055FAA33C3AC3E9AFC6` | 已迁移，哈希一致 |
| `<project-root>/e --env-file .env.local-server --profile model-runtime config --quiet` | `<project-root>/zhongjianchanwu\temporary\command-output\e --env-file .env.local-server --profile model-runtime config --quiet` | 8,531 | `64B219DC17D01703291BD5A1D7F58007323C9611DE5B2055FAA33C3AC3E9AFC6` | 已迁移，哈希一致 |
| `<project-root>/e --env-file .env.local-server --profile model-runtime config --services` | `<project-root>/zhongjianchanwu\temporary\command-output\e --env-file .env.local-server --profile model-runtime config --services` | 16,653 | `CF718647DD4F91E50C34CB771E852919EE3B24217FBBFA07C62FCC8EDD0D3FD7` | 已迁移，哈希一致 |
| `<project-root>/stage5a_internimage_build.log` | `<project-root>/zhongjianchanwu\logs\internimage-build\stage5a_internimage_build.log` | 2,597,865 | `E1C9CAE21B690EF038B308BD255D89217CAAAFC536E59B1A5FD1E0089F711914` | 已迁移，哈希一致 |
| `<project-root>/stage5a_internimage_build_fix1.log` | `<project-root>/zhongjianchanwu\logs\internimage-build\stage5a_internimage_build_fix1.log` | 27,317 | `587FFB9E13D2B2DB411B9386FA4118A63DB02AB660953BC07BCE5BF5FE8E632F` | 已迁移，哈希一致 |
| `<project-root>/stage5a_internimage_build_fix2.log` | `<project-root>/zhongjianchanwu\logs\internimage-build\stage5a_internimage_build_fix2.log` | 25,797 | `856B067D9D41E05C14E4CB2B80AA7F11D81331A0C1D7F0002A85284E169135C3` | 已迁移，哈希一致 |
| `<project-root>/stage5a_internimage_build_fix3.log` | `<project-root>/zhongjianchanwu\logs\internimage-build\stage5a_internimage_build_fix3.log` | 26,588 | `35E861D9AE8BDE715304D5CE67843410AFBEAF8B3397FB0BBFDD21681B7B8EFC` | 已迁移，哈希一致 |
| `<project-root>/stage5b_internimage_runtime.log` | `<project-root>/zhongjianchanwu\logs\runtime\stage5b_internimage_runtime.log` | 16,685 | `4877493C90CC22A7DDF3D16F62D5FADD499CBE6458C5C3A7E5B5AEEDDFBF6C44` | 已迁移，哈希一致 |

### 迁移前核查依据

- 9 个原始路径均为项目根目录中的普通文件；祖先路径和文件本身未发现重解析点，解析路径均在项目根目录内。
- Git 状态与前次审查一致：4 个异常命名文件未跟踪且未忽略；5 个日志未跟踪并由现有 `*.log` 规则忽略。没有候选文件已被 Git 跟踪。
- 对可执行源码、测试、Docker 配置、脚本中的候选文件名和精确路径进行搜索，没有发现引用。已有 `docker compose --env-file` 命令只是使用该参数，不引用这些异常输出文件。
- 文件内容属于命令输出或历史 InternImage 构建/运行日志。内容敏感模式检查未发现与本地环境配置中敏感变量值的匹配，也未发现凭据赋值、Bearer、PEM 私钥、凭据 URL、JWT、邮件或手机号样式命中。报告不包含任何秘密值。
- 进程快照中没有发现相关服务或 Docker 进程；候选文件均可通过排他只读方式打开，未发现文件占用。该检查是迁移前的瞬时状态检查。
- 候选目标文件均不存在，因此没有覆盖任何文件。

## 2. 未迁移文件

本轮 9 个授权候选均已迁移，没有因核查不一致而跳过的文件。未扩大范围。以下用户明确排除的文件和目录全部原位保留：`stage5c_diagnostics/`、`stage1c-cookie.txt`、`stage3-fedavg-error.txt`、`.runtime/`、`service-java/storage/`、`service-python/app/storage/`、数据库及备份、权重、模型、数据集、环境配置、构建目录、Node/Maven 缓存和全部 Python `__pycache__`。

## 3. 代码与业务资产完整性

- `git diff --exit-code HEAD -- frontend-web/src frontend-web/tests service-java/src service-java/sql service-python/app service-python/tests service-yolo-runtime service-internimage-runtime docker scripts` 通过，正式源码与当前快照提交树一致。
- 上述目录中仍跟踪有：Vue 源码 55 个路径、前端测试 12 个、Java 源码 195 个、Java SQL 2 个、Python 应用 41 个、Python 测试 8 个、YOLO Runtime 11 个、InternImage Runtime 35 个、Docker 1 个、脚本 6 个路径。
- 本轮没有修改或移动业务源码、测试、正式配置、SQL、运行目录、数据库、模型权重、Global Weights、上传文件、数据集、验证结果或 Docker Volume；没有删除任何正式资产。
- 现有 Python `__pycache__` 本轮明确禁止移动，即使前次审查将其中可重建字节码列为 A 类，也保持原位。

## 4. Git 状态与忽略规则

迁移前后对正式源码的快照比较无差异。迁移后 `git diff --name-status` 对已跟踪文件仅列出：

```text
M .dockerignore
M .gitignore
```

两份文件均只增加一条精确根路径规则 `/zhongjianchanwu/`。`git diff --check` 通过。Git 的 `check-ignore -v` 已确认迁移清单匹配 `.gitignore` 第 98 行；`.dockerignore` 第 18 行包含同一规则。Docker 忽略效果只做文本配置核对，本轮未运行 Docker 或构建镜像。

归档目录内文件不进入 Git 状态；本轮没有执行暂存、提交、分支操作或推送。现有其他未跟踪文件保持原位，包括前次报告、Stage5C 报告和 `stage5c_diagnostics/`。

## 5. 机器可读迁移清单

`zhongjianchanwu/migration-manifest/stage1.json` 记录每个文件的原始绝对路径、目标绝对路径、字节数、SHA-256、原修改时间、迁移前 Git 跟踪/忽略状态、迁移结果和恢复方法。清单本身与所有归档文件均受 `/zhongjianchanwu/` 忽略规则排除。

## 6. 恢复方法

需要恢复时，可在 PowerShell 中按清单逐项复制。下面的脚本如果原路径已存在会立即停止，避免覆盖；复制后逐个校验 SHA-256：

```powershell
$manifest = Get-Content -LiteralPath '<project-root>/zhongjianchanwu\migration-manifest\stage1.json' -Raw | ConvertFrom-Json
foreach ($file in $manifest.files) {
    if (Test-Path -LiteralPath $file.originalPath) { throw "原路径已存在，停止恢复：$($file.originalPath)" }
    Copy-Item -LiteralPath $file.newPath -Destination $file.originalPath
    $actual = (Get-FileHash -LiteralPath $file.originalPath -Algorithm SHA256).Hash
    if ($actual -ne $file.sha256) { throw "恢复后哈希不一致：$($file.originalPath)" }
}
```

验证后，归档副本仍保留。若某一项复制或校验失败，保留两个位置的现状并按清单中的 SHA-256 检查，不要覆盖或删除文件。

## 7. 仍待处理的 B 类

前次全面审查报告列出的 B 类候选合计 23,454 个文件、645,293,951 字节。该统计含依赖缓存、构建输出、诊断资料、敏感历史文件和阶段报告，必须逐项确认，不能整体迁移。本轮未触碰这些候选。主要组别如下：

| 原始路径/类别 | 数量与大小 | 暂不整理原因 |
|---|---:|---|
| `.sandbox-home/` | 464 个 / 5,353,870 字节 | 本地工具状态未逐项确认，可能含凭据或测试状态 |
| `.m2/`、`.m2repo/`、`.m2home/` 及 `service-java` 下 Maven 缓存 | 7,399 个 / 454,427,974 字节 | 可能支撑离线构建和当前本机编译 |
| `frontend-web/node_modules/`、`dist/`、`.tmp/`、`.vscode/` | 15,129 个 / 180,599,651 字节 | 依赖、构建输出、编译器状态和本地编辑器配置 |
| `service-java/.idea/`、`target/`、`HELP.md`、`mockitoboot*.jar` | 413 个 / 3,353,481 字节 | IDE、本地构建与测试启动产物；运行方式需确认 |
| `service-python/.idea/`、空 `.pytest_cache/` | 7 个文件 / 8,437 字节；pytest 缓存目录为空 | IDE 设置需确认 |
| `stage5c_diagnostics/` | 24 个 / 916,675 字节 | 敏感标记和长十六进制值需先脱敏审阅；本轮明确禁止移动 |
| `stage5b_java.log`、`stage5b_python.log` | 2 个 / 103,068 字节 | 存在 Cookie/凭据字段标记，实际敏感性尚未证明 |
| `stage3-fedavg-error.txt`、`stage1c-cookie.txt` | 2 个 / 152,800 字节 | 已跟踪；含长十六进制字符串或潜在会话凭据 |
| 历史 SQL 备份/导出 | 2 个 / 235,727 字节 | 含历史业务记录/个人信息样式数据或用途未确认，需单独保管 |
| 近期 UI、上传、验证和 Stage5C 文档 | 12 个 / 142,268 字节 | 有复盘价值，且需确认正式资料交叉引用 |

以上类别遵循前次审查报告的互不重叠统计。正式源码目录中另有 129 个 Python `.pyc` 文件、1,215,498 字节；它们本轮明确排除，留在原处。此前标为 C 类的 `.runtime/`、服务 storage、数据库、模型、数据集、环境配置和正式协议/部署资料同样保持原位。

## 8. 验证范围及未完成事项

- 已执行：迁移前后文件数量、字节数和 SHA-256 核对；目标文件存在性和原路径消失检查；忽略规则匹配检查；`git status --short`、`git diff --name-status`、`git diff --check`；正式源码与快照的 Git 差异检查。
- 未执行：前端、Java、Python 测试或构建；Docker 构建/启动；SQL；FedAvg；YOLO 或 InternImage 模型验证；真实业务全链路验收。
- 因此本轮只确认归档文件完整及静态源码/规则状态，没有据此宣称业务验收或生产验证通过。

**结论：本次只归档了 9 个已确认的历史命令输出及 InternImage 历史日志。没有修改、移动或删除任何正式业务代码、数据库、模型权重或运行资产。**
