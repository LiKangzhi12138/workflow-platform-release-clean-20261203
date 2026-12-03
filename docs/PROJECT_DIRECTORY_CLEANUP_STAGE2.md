# 第二批中间产物整理记录：Stage5C 历史诊断日志

- 项目根目录：`D:\workspace\workflow-platform`
- 执行日期：2026-10-17（Asia/Shanghai）
- 机器可读清单：`<project-root>/zhongjianchanwu\migration-manifest\stage2.json`
- 迁移结果：26/26 个候选文件完成归档，合计 1,019,743 字节；逐文件大小和 SHA-256 一致。
- 归档保管：Stage5C 与 Stage5B 文件均进入独立受限子目录；归档子树 ACL 仅允许当前账户、本机 SYSTEM 和本机 Administrators 访问。

## 1. 迁移前核查

- 实际候选为 `stage5c_diagnostics/` 下 24 个文件，以及根目录 `stage5b_java.log`、`stage5b_python.log` 两个文件；与本轮范围一致。
- 所有候选都是普通文件；从文件至项目根目录的路径组件均未发现重解析点，解析后路径留在项目目录内。候选 Git 跟踪状态与审查报告一致：全部未跟踪；15 个 `.log` 由既有 `*.log` 规则忽略，Stage5C 的 8 个 `.txt` 和 1 个 `.json` 未忽略，两个根日志均被忽略。没有候选是 Git 已跟踪文件。
- 迁移前无 Java、Python、Node、MySQL、Docker、Nginx 相关进程；26 个文件都能以排他只读方式打开，未发现写入锁。所有文件修改时间均早于本次迁移日。
- 在正式前端、Java、Python、YOLO/InternImage Runtime、Docker、脚本及 Compose 配置中，未发现 `stage5c_diagnostics`、`stage5b_java.log` 或 `stage5b_python.log` 的路径引用。Python 源码和测试中存在通用 `service-python.log` 名称及可配置 `PYTHON_LOG_ROOT`；默认路径为 `/opt/workflow-platform/logs/python/service-python.log`，Stage5C 候选位于诊断目录下，不是该配置路径。环境文件中没有指向本批候选路径的日志/诊断配置。
- 归档前对 `.gitignore` 与 `.dockerignore` 均确认存在根路径 `/zhongjianchanwu/` 规则；Git `check-ignore` 命中归档目标。`.dockerignore` 静态规则排除了该完整根目录，本轮没有运行 Docker 构建。
- `D:` 是本地固定 NTFS 卷。检查 LanmanServer 共享配置注册表时，没有发现共享路径与项目根目录或其父/子目录重叠；当前权限无法列举活动 SMB 共享（`Get-SmbShare`/`net share` 返回访问受限），因此报告保留这一检查限制。受限子目录 ACL 比原目录权限更窄，即使上层路径被共享，也不会给其他普通账户增加文件访问权限。该目录不在 GitHub/云共享目标中，且由 Git 与 Docker 构建上下文规则排除。

## 2. 敏感内容与保管方式

内容检查只输出信号类别，不把日志值写进本报告或清单。26 个文件中，启发式规则在 17 个文件发现 Cookie、密码/凭据字段或长十六进制标识等信号（Stage5C 中 15 个，根目录 Stage5B 日志 2 个）。没有发现与本地环境文件敏感变量值的直接匹配，也没有发现 PEM 私钥、Bearer Token、JWT、邮箱或手机号样式命中。长十六进制标识可能是哈希、ID 或其他诊断值；字段名和模式命中不证明实际凭据泄露，也不证明内容一定安全。

为保留故障排查原始证据且避免普通访问，**全部 26 个文件**均置于受限归档目录。敏感日志原始内容没有改写或脱敏。目标目录 ACL 已逐项检查：只允许当前账户、SYSTEM、本机 Administrators；不继承项目根目录、`zhongjianchanwu/` 或其他普通用户的宽泛读取权限。文件权限比源目录更窄。清单只记录路径、大小、哈希、Git 状态、信号类别及迁移状态，不记录任何凭据值。

## 3. 实际迁移清单与哈希结果

Stage5C 保留每个文件相对于 `stage5c_diagnostics/` 的内部路径结构，归档根为 `zhongjianchanwu/diagnostics/protected/stage5c/`；两个 Stage5B 根日志归档到 `zhongjianchanwu/logs/stage5b/protected/`。下表中的 SHA-256 是迁移前记录值，迁移后目标文件的大小与 SHA-256 均逐一核对一致。

| 原始相对路径 | 新相对路径 | 大小（字节） | SHA-256 | 结果 |
|---|---|---:|---|---|
| `stage5c_diagnostics/internimage-errors.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/internimage-errors.txt` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` | 哈希一致 |
| `stage5c_diagnostics/internimage-runtime.log` | `zhongjianchanwu/diagnostics/protected/stage5c/internimage-runtime.log` | 23496 | `C271F181FFFAA498A7DAFE97B7D3A54C634B530D097C85EB90006141277DCB1E` | 哈希一致 |
| `stage5c_diagnostics/java-errors.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/java-errors.txt` | 49602 | `9CD77EEDD0E8D6219B9EE2BC3288AF65B269CF15E2243D533A2F42EEA544187B` | 哈希一致 |
| `stage5c_diagnostics/python-errors.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/python-errors.txt` | 12804 | `528D3BDE6CA0A7EB038F72533B46E13FE2E6A6696F6A29CCDAA602DC08FB7FF9` | 哈希一致 |
| `stage5c_diagnostics/runtime-health.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/runtime-health.txt` | 917 | `11BD8798C3D6BE4A452CA0E32C2F08AF04AB5A9796DBE3B1D1F3AE3E336A97D6` | 哈希一致 |
| `stage5c_diagnostics/service-java.log` | `zhongjianchanwu/diagnostics/protected/stage5c/service-java.log` | 172942 | `D3711795FDFC0A25EDEA6B69DD10DAB75C788922CF6D9506B50593D104630D41` | 哈希一致 |
| `stage5c_diagnostics/service-python.log` | `zhongjianchanwu/diagnostics/protected/stage5c/service-python.log` | 27852 | `61947E8D8A292ACE0D2AA5F1DA0E10C423F432B31317664B182FFD8DA073FE27` | 哈希一致 |
| `stage5c_diagnostics/services.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/services.txt` | 1286 | `62B1034927F1828471887079EFA624CC086ECAFD55B82465D8721FF42858A7D0` | 哈希一致 |
| `stage5c_diagnostics/gpu_retest/internimage-runtime.log` | `zhongjianchanwu/diagnostics/protected/stage5c/gpu_retest/internimage-runtime.log` | 11691 | `455B35520703774D837ED3B2C118D06EA88FB5FAD633EF7C182332888625607D` | 哈希一致 |
| `stage5c_diagnostics/gpu_retest/service-python.log` | `zhongjianchanwu/diagnostics/protected/stage5c/gpu_retest/service-python.log` | 16250 | `0BAE907A67034875CA21FA48CCEFA5F8C2A63E1F43A9382A4473C07029383BB2` | 哈希一致 |
| `stage5c_diagnostics/inference_failed/gpu-status.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_failed/gpu-status.txt` | 1689 | `9084A3D6CA1FB051E174285AEB9C617E592E64E14320D50A4EC2E37C779ABC30` | 哈希一致 |
| `stage5c_diagnostics/inference_failed/internimage-runtime.log` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_failed/internimage-runtime.log` | 15458 | `D523F721952E7D869DEB371E466E7D0576C15B4D8B765C8997F196862AE33480` | 哈希一致 |
| `stage5c_diagnostics/inference_failed/runtime-state.json` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_failed/runtime-state.json` | 819 | `922B32796EC26E574DEB87FBF13050FAC934E3B40C42492CF8FE860F347F02C4` | 哈希一致 |
| `stage5c_diagnostics/inference_failed/service-java.log` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_failed/service-java.log` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` | 哈希一致 |
| `stage5c_diagnostics/inference_failed/service-python.log` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_failed/service-python.log` | 13572 | `8D476FB6FB4DEA42E9DE71FED679ACE5E92C8CCFFD8F225ED08AE8ACC2E78D11` | 哈希一致 |
| `stage5c_diagnostics/inference_failed/services.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_failed/services.txt` | 1265 | `404D9D4E650311DF5FDCADF17ED88824DBAA7F72E7482BC867BBD3CAC4FCBC50` | 哈希一致 |
| `stage5c_diagnostics/inference_full/internimage-full.log` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_full/internimage-full.log` | 50995 | `BEE495071596EC6D7503EB2E85D15948A1B64351B542DD08452E96F744A05D4A` | 哈希一致 |
| `stage5c_diagnostics/inference_full/java-full.log` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_full/java-full.log` | 87405 | `4DADF888E3BFE1FCB1625364B144D1DB3B377D5909AC599D8E9509C505F88D18` | 哈希一致 |
| `stage5c_diagnostics/inference_full/python-full.log` | `zhongjianchanwu/diagnostics/protected/stage5c/inference_full/python-full.log` | 54366 | `CB1CEACE5056EDE74ABAB7E2E689B14E7C050579A9E6FA5ABDC896FE68DAE579` | 哈希一致 |
| `stage5c_diagnostics/latest_failure/internimage-runtime.log` | `zhongjianchanwu/diagnostics/protected/stage5c/latest_failure/internimage-runtime.log` | 25965 | `36B2B8D18C85926384225CF44BC4CD8EF4D28900177A12479F5CEFE3E4E84B60` | 哈希一致 |
| `stage5c_diagnostics/latest_failure/service-java.log` | `zhongjianchanwu/diagnostics/protected/stage5c/latest_failure/service-java.log` | 295440 | `C9B5D713049BC1F1AF14CD149C19B8921462AF76C88841C883E762FFCFD57418` | 哈希一致 |
| `stage5c_diagnostics/latest_failure/service-python.log` | `zhongjianchanwu/diagnostics/protected/stage5c/latest_failure/service-python.log` | 25625 | `CFA85CFE3ADA06DCDBF714B8C88DC453B2AC42E1DA8D6CB2DAE90B02D7DD3477` | 哈希一致 |
| `stage5c_diagnostics/latest_failure/services.txt` | `zhongjianchanwu/diagnostics/protected/stage5c/latest_failure/services.txt` | 1307 | `E7364331B6A82B9D57DB345A0090431232825E942CE4B071CF3DF092137E0C02` | 哈希一致 |
| `stage5c_diagnostics/latest_failure/yolo-runtime.log` | `zhongjianchanwu/diagnostics/protected/stage5c/latest_failure/yolo-runtime.log` | 25929 | `D2CAD1B9C4B58E83410AA0E2494B36E52C8A3C91B8452D53E2155CA47DB80214` | 哈希一致 |
| `stage5b_java.log` | `zhongjianchanwu/logs/stage5b/protected/stage5b_java.log` | 93453 | `901FFE83D9E6401F19A0FB4D53FB123436EAE53B8A6D1498CD7ADDC90ECA788A` | 哈希一致 |
| `stage5b_python.log` | `zhongjianchanwu/logs/stage5b/protected/stage5b_python.log` | 9615 | `D27F0A87B63DA8D8435399C27D84D346AA2656398BFC43C5C7EC31CB5523495F` | 哈希一致 |

## 4. 迁移结果与保留项

- 已迁移：Stage5C 24 个文件（合计 916,675 字节），Stage5B 根日志 2 个文件（合计 103,068 字节）；总计 26 个文件、1,019,743 字节。
- 未迁移：本轮 26 个候选没有跳过项。原 `stage5c_diagnostics/` 及其空目录结构仍留在原位置；没有删除目录。
- 两个根日志原路径已不存在；归档副本保留全部原始字节。不存在目标覆盖。
- 未启动服务或运行应用验收。本轮没有运行 Docker、SQL、FedAvg、GPU/CPU 推理、模型验证、测试、构建或依赖安装。

## 5. Git、快照和忽略规则

- 当前分支仍为 `snapshot/before-cpu-20261017`，HEAD 为 `3f1b3b16be738802be2c9f56970b4c003e2db4af`；快照 Tag `snapshot-before-cpu-20261017` 未修改。
- 正式源码路径与 HEAD 比较无差异：`git diff --exit-code HEAD -- frontend-web/src frontend-web/tests service-java/src service-java/sql service-python/app service-python/tests service-yolo-runtime service-internimage-runtime docker scripts` 通过。
- `git diff --check` 通过。本轮没有修改 `.gitignore`、`.dockerignore`、业务代码或正式配置。两份忽略文件在工作区显示的差异是第一阶段已加入的单条 `/zhongjianchanwu/` 规则；本轮只做了命中验证。
- 归档目录与 `stage2.json` 均被 `.gitignore` 排除；`.dockerignore` 根路径规则也排除整棵归档树。没有暂存、提交、改分支、改 Tag 或推送。
- 本轮之后的 Git 状态仍包含第一阶段的 `.gitignore`、`.dockerignore` 修改、既有未跟踪审查/修复报告及本报告；`stage2.json` 和归档内容均被忽略，不显示为普通未跟踪文件。Stage5C 文件已从原目录迁出。

## 6. 恢复方法

在 PowerShell 中运行以下脚本，可从清单复制所有已验证归档文件回原路径。原路径若已存在会立即停止，防止覆盖；复制后逐项核对 SHA-256。恢复不会删除归档副本。

```powershell
$manifest = Get-Content -LiteralPath '<project-root>/zhongjianchanwu\migration-manifest\stage2.json' -Raw | ConvertFrom-Json
foreach ($file in $manifest.files) {
    if ($file.result -ne 'moved-and-verified') { continue }
    if (Test-Path -LiteralPath $file.originalPath) { throw "原路径已存在，停止恢复：$($file.originalPath)" }
    $parent = [IO.Path]::GetDirectoryName($file.originalPath)
    if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
    Copy-Item -LiteralPath $file.newPath -Destination $file.originalPath
    $actual = (Get-FileHash -LiteralPath $file.originalPath -Algorithm SHA256).Hash
    if ($actual -ne $file.sha256) { throw "恢复后哈希不一致：$($file.originalPath)" }
}
```

## 7. 下一阶段候选

按上一轮 B 类互斥统计扣除本轮 26 个文件后，仍有约 23,428 个候选文件、644,274,208 字节；实际整理前应重新扫描并逐项复核。可优先评估：

- `.m2/`、`.m2repo/`、`.m2home/` 及 `service-java` 下 Maven 缓存：确认是否需要离线构建。
- `frontend-web/node_modules/`、`dist/`、`.tmp/`、`.vscode/`：先确认本地开发/部署和编辑器状态需求。
- `service-java/.idea/`、`target/`、`HELP.md`、Mockito 测试引导 JAR，以及 `service-python/.idea/`、`.pytest_cache/`：确认本地运行及测试用途。
- `docs/` 中阶段性 UI/上传/验证报告：确认长期复盘价值、正式部署资料交叉引用和 Git 跟踪状态。

`stage1c-cookie.txt`、`stage3-fedavg-error.txt` 和历史 SQL 备份带有潜在凭据或业务隐私风险，不属于普通整理候选；应单独做敏感数据处理审查。`.runtime/`、服务 storage、MySQL 数据、模型/数据集、Global Weights、上传资产、环境配置、正式源码和全部 Python `__pycache__` 继续原位保留。

## 8. 结论

本轮只将 24 个 Stage5C 历史诊断文件和 2 个 Stage5B 历史日志原样复制、校验后迁入受限本地归档。没有修改、移动或删除任何正式业务代码、数据库、模型权重或运行资产；没有修改现有 Git 快照分支和 Tag。静态源码/哈希/权限检查通过，真实业务验收未执行。


