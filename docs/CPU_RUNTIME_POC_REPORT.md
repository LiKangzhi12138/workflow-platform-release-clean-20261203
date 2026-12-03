# CPU Runtime 原型适配与验证记录

日期：2026-10-18
范围：YOLO CPU 路径、DCNv3/InternImage 有界可行性实验、真实 YOLO FedAvg 权重兼容性检查。未部署服务、未运行 Docker、未安装依赖、未访问服务器，也未改动模型或业务数据。

## 1. Git 状态

- 当前分支：`feature/cpu-runtime-20261017`。
- HEAD：`3f1b3b16be738802be2c9f56970b4c003e2db4af`（原快照 Tag 所指提交）。本轮没有提交或推送。
- 切换分支前工作区已有 `.gitignore`、`.dockerignore` 修改及多份清理/部署审查文档未跟踪；均保留，未清理或覆盖。
- 本轮新增/修改的 CPU 代码和报告均处于未提交状态。

## 2. 改动内容

| 文件 | 改动目的 |
|---|---|
| `service-yolo-runtime/app/runtime_device.py`（新增） | 统一解析 `YOLO_RUNTIME_DEVICE=cpu`、`cuda`、`cuda:N`；CPU 分支不查询 CUDA。GPU 默认仍为 `cuda:0`。 |
| `service-yolo-runtime/app/runtime_probe.py`、`app/schemas.py` | 健康探针报告 `runtimeDevice`；CPU 不要求 CUDA/GPU，仍校验 Python、PyTorch、torchvision、Ultralytics 版本和配置目录。GPU 路径继续检查 CUDA 12.8 与可见设备。 |
| `service-yolo-runtime/app/weights_validation.py` | 严格重建后使用 `.to(selected_device)`；Ultralytics predictor 收到对应设备。state_dict 的预检与 `strict=True` 合同不变。 |
| `service-python/app/schemas/model_protocol.py`、`app/services/runtime_profile_registry.py`、`app/services/runtime_capability_probe.py` | Runtime health 增加可选设备字段；CPU 配置下 YOLO Profile 不声明 CUDA/GPU 必需，并校验容器确实报告 `cpu`。默认 GPU Profile 保持原 ID 和要求。 |
| `service-yolo-runtime/certify_runtime.py` | weights-only CPU 认证入口可选 `--device`，同步仅在 CUDA 时调用；报告推理时间和 RSS。未使用 legacy `YOLO(path).predict()`。 |
| `service-yolo-runtime/Dockerfile.cpu`（新增） | 保留原 GPU Dockerfile，新增 Python 3.11、PyTorch 2.7.1+cpu、torchvision 0.22.1+cpu 的 CPU 镜像。此镜像本轮未构建。 |
| `docker-compose.cpu.yml`（新增） | 单独覆盖 YOLO CPU 设备并关闭 InternImage Profile；不改现有 GPU Compose。Compose 解析/启动未验证，版本风险见下文。 |
| `service-yolo-runtime/tests/test_runtime.py`、`service-python/tests/test_model_definition_registry.py` | 覆盖 CPU 健康探针、设备选择、strict 参数加载、predictor 设备和 Profile 能力匹配，并保留模拟 GPU 路径回归检查。 |
| `service-internimage-runtime/tools/internimage_cpu_poc.py`（新增） | 独立、仅本进程选择 Python DCNv3 的有界实验入口；不改生产算子绑定及权重。 |

本轮没有修改 Java、前端、SQL、现有 GPU Dockerfile/Compose、FedAvg 算法或模型协议语义。`.gitignore` 和 `.dockerignore` 的修改是本轮开始前已存在的工作区内容。

## 3. YOLO CPU 状态

| 项目 | 结果 | 证据/限制 |
|---|---|---|
| CPU/CUDA 设备选择 | 单测通过 | CPU 解析不访问 `torch.cuda`；CUDA 默认映射为 `cuda:0`，CUDA 索引仍检查可见设备。 |
| 无 CUDA 健康探针 | 模拟依赖单测通过 | 验证 CPU 探针不触发 CUDA 查询且不因无 GPU 报错。当前环境缺 FastAPI、torchvision、Ultralytics，真实 Runtime 进程未能启动。 |
| V1 Global Weights 安全读取 | CPU `weights_only=True` 读取通过 | 本地真实 Global Weights：`.runtime/local-server/storage/federated-models/WF_EXAMPLE/weights-v1/08b35036-b6b1-4d67-85d5-6d4b6c206459/global_weights.pt`，12,201,698 bytes；SHA-256 `3af31316420e5d71c4a06be926283abd3d99921327f9449a03e1639c7688365b`；355 tensors / 3,021,500 elements（298 float32、57 int64），与 sidecar state contract 一致。 |
| 真实权重 strict load | **未验证** | 当前只有 Python 3.13.11 / PyTorch 2.12.0+cpu；缺少 torchvision 和 Ultralytics，不能重建真实 DetectionModel。模拟模型测试确认仍以 `strict=True` 加载，但不等同真实模型验收。 |
| 真实图片 CPU 推理、框/类别、延迟和内存 | **未验证** | 数据集图片存在，例如 `.runtime/local-server/storage/datasets/DA_EXAMPLE/content/sheep_dataset_a/DJI_0005_0131_jpg.rf.7270dee8df0a70891a79ad72be67846c.jpg`。因模型依赖缺失，本轮没有推理，也没有真实 YOLO 的耗时/RSS 数据。 |
| GPU 回归 | 模拟 GPU 路径通过 | Runtime 测试覆盖 GPU 健康信息、默认设备和既有 CUDA 设备选取；无可用 NVIDIA GPU，未做真实 GPU 回归。 |

CPU 镜像配置锁定 PyTorch 2.7.1+cpu / torchvision 0.22.1+cpu，与 Runtime Profile 版本相配；镜像构建尚未验证。Runtime 的 CPU 路径不调用 `.cuda()`、不固定 CUDA predictor device，也不执行 CUDA 同步；认证脚本中的同步仅在选择 CUDA 时运行。

## 4. InternImage / DCNv3 有界实验

执行命令：

```powershell
python service-internimage-runtime/tools/internimage_cpu_poc.py `
  --weights .runtime/stage5b-internimage-client-a/weights.pt `
  --manifest .runtime/stage5b-internimage-client-a/manifest.json
```

结果：

- 当前环境为 PyTorch 2.12.0+cpu，`torch.cuda.is_available()` 为 false。
- 对应 InternImage-T 四个 stage `(channels, groups) = (64,4), (128,8), (256,16), (512,32)`，CUDA 类和 Python 类各自的 12 项 DCNv3 state_dict key、shape、dtype 一致；将 Python 实现权重加载到 CUDA 类实例的**算子级** `strict=True` 检查通过。CUDA 类仅用于构造参数结构，本次没有执行它的 forward。
- `DCNv3_pytorch` 在 CPU 上以 `[1,8,8,64]` 输入得到相同 shape 的有限值输出；两次单次耗时为 3.294–3.613 ms，RSS 增量为 4,698,112–4,751,360 bytes。这是小尺寸算子实验，不可外推为 480×480 全模型性能。
- 真实 Stage5B checkpoint `.runtime/stage5b-internimage-client-a/weights.pt` 成功通过当前 PyTorch 的 weights-only 读取；236,136,869 bytes、728 tensors、58,963,958 elements、全 float32，key/shape/dtype signatures 和 manifest 完全一致。
- **全模型构建阻塞：** `service-internimage-runtime/app/model_template.py` 调用 `runtime_vendor.intern_image` 和 MMCV/MMSeg 构建栈；当前环境缺 `mmcv`、`mmseg`、`timm`，构建于 `ModuleNotFoundError: No module named 'mmcv'` 停止。因此没有全模型 strict state_dict load、480×480 前向、分割语义/指标、CPU/GPU 数值比较或全模型延迟数据。

结论：Python DCNv3 在参数结构上具备替换线索，真实 checkpoint 也符合声明合同，但这还不能证明完整模型构建和数值结果兼容。**建议只继续一次受控的完整模型离线 CPU 实验**（具备项目兼容的 Python 3.11 / PyTorch 2.7.1 / MMCV 1.6.2 / MMSeg 0.27.0 / timm 0.6.11 环境后，先对真实 checkpoint 执行完整 strict load，再测 480×480 单图时间、RSS、输出语义）。在该试验通过前，不建议把 InternImage CPU Runtime 启用到业务部署。

## 5. FedAvg 与权重互操作

- 使用两个本地 V1 YOLO 客户端权重文件（`weights-assets/36/43/weights.pt`、`weights-assets/36/44/weights.pt`）在 CPU 上进行 weights-only 读取，并调用现有 `WeightsFedAvgV1Service._type_safe_fedavg`；未修改算法，也未写入 Global Weights 文件。
- 环境为 PyTorch 2.12.0+cpu，而不是服务定义的 PyTorch 2.6.0；输入合同均为 355 tensors / 3,021,500 elements，298 float16 + 57 int64。聚合后合同为 298 float32 + 57 int64。
- 聚合输出 key/shape/dtype signatures 与历史真实 Global Weights 一致，且逐 Tensor 数值与 `.runtime/local-server/storage/federated-models/WF_EXAMPLE/weights-v1/986b3ffd-7c28-4ba0-b671-fc64f6e5c47d/global_weights.pt` 完全相同。
- 真实 Global Weights 在 PyTorch 2.12 CPU 下可安全读取，且与 V1 manifest 的 key/shape/dtype 合同相符。由于缺 Ultralytics，仍未做 YOLO Runtime 的真实 `strict=True` 重建；也未验证 PyTorch 2.6.0 聚合输出在 Runtime PyTorch 2.7.1 下加载。

## 6. 测试记录

| 检查 | 结果 |
|---|---|
| `pytest -q service-yolo-runtime/tests/test_runtime.py` | 19 passed，3 subtests passed；含模拟 CPU 与 GPU 路径。 |
| `pytest -q service-python/tests/test_model_definition_registry.py service-python/tests/test_weights_fedavg_v1.py` | 29 passed，3 subtests passed。 |
| InternImage 独立 CPU PoC | 四个 stage 参数合同及 strict 算子级加载通过；8×8 Python DCNv3 CPU 前向通过；全模型构建因缺 MMCV 未通过/阻塞。 |
| 真实 V1 YOLO 权重 | PyTorch 2.12 CPU weights-only 读取及 manifest 合同检查通过；真实模型 strict load 和推理未执行。 |
| FedAvg | 现有 FedAvg 方法真实 YOLO 权重 CPU 聚合，与历史真实 Global Weights 的合同和 Tensor 值完全匹配；不是 PyTorch 2.6.0 环境验证。 |
| `git diff --check` | 通过；仅有 Windows CRLF 转换提示。 |
| Docker 镜像构建、Compose 解析/启动、真实业务链路 | 未执行。 |

测试输出有当前环境的 PyTorch `pynvml` 弃用警告；pytest 缓存目录写入被环境权限拒绝，但测试执行成功。未安装依赖或创建虚拟环境。

## 7. 真实阻塞与部署注意事项

1. 当前本机不具备 YOLO Runtime 依赖组合（Python 3.11、PyTorch 2.7.1、torchvision 0.22.1、Ultralytics 8.4.41）；因此真实模型 strict load、真实推理、CPU 延迟/RSS 和容器启动仍需验证。
2. 当前本机 InternImage 缺 MMCV/MMSeg/timm，无法构建完整模型。Python DCNv3 的 8×8 测试不能替代 480×480 业务验证。
3. 目标服务器报告为独立 `docker-compose` 2.27.0，而基础 `docker-compose.yml` 已包含 `gpus: all`。Compose 文档标明 `gpus` 服务字段需要 v2.30.0；新 CPU override 用 `!reset`/`!override` merge tag，但本轮禁止启动 Docker且没有该服务器环境，故不能宣称在 2.27.0 解析成功。部署前须单独验证 CPU Compose；若解析失败，先选用兼容 Compose 文件或独立 Compose CLI 版本，再部署。参见 [Compose merge tags](https://docs.docker.com/reference/compose-file/merge/) 和 [gpus service attribute](https://docs.docker.com/reference/compose-file/services/#gpus)。
4. `docker-compose.cpu.yml` 暂时禁用 InternImage Runtime Profile；CPU 前向实验通过之前，不可将 InternImage 请求路由到当前 CUDA-only Runtime。
5. 本轮没有全链路 CLIENT→SERVER→上传→FedAvg→Runtime 业务验收。当前结果是针对性单测、参数合同、真实权重安全读取与现有 FedAvg 算法的离线 CPU 检查。

## 8. 下一步手动验证

在已有且依赖匹配的 Python 3.11 CPU Runtime 环境中，使用真实 V1 Global Weights、Model Definition 和图片运行以下**离线认证命令**；将输出中的 runtime、SHA、strict load、检测结果、耗时和 RSS 一并保存：

```powershell
python service-yolo-runtime/certify_runtime.py `
  --definition service-python/app/model_definitions/YOLOV8N_SHEEP_V1.json `
  --weights .runtime/local-server/storage/federated-models/WF_EXAMPLE/weights-v1/08b35036-b6b1-4d67-85d5-6d4b6c206459/global_weights.pt `
  --image .runtime/local-server/storage/datasets/DA_EXAMPLE/content/sheep_dataset_a/DJI_0005_0131_jpg.rf.7270dee8df0a70891a79ad72be67846c.jpg `
  --device cpu `
  --expected-weights-sha256 3af31316420e5d71c4a06be926283abd3d99921327f9449a03e1639c7688365b
```

预期需逐项看到 Python 3.11、torch 2.7.1+cpu、torchvision 0.22.1+cpu、Ultralytics 8.4.41、设备 `cpu`、SHA 匹配、strict load 无 missing/unexpected keys，以及单图 CPU 推理通过。若有任何校验失败，应停止 CPU Runtime 上线并保留认证输出。

后续需在不接触真实业务服务器的测试环境单独验证 CPU 镜像构建和 Compose 2.27 解析；再运行 InternImage 全模型 checkpoint strict load 与 480×480 真实图像实验。完成前不应将本记录等同于部署或生产验收通过。
