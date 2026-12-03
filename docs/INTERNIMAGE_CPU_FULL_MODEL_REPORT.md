# InternImage CPU 完整模型技术验证

日期：2026-10-18。**结论：CPU 完整模型技术验证通过（单张真实样本）。** 原始 InternImage-T + UPerNet、3 类、480×480、V1 Global Weights 在 PyTorch CPU 下构建、`strict=True` 加载和前向均成功。单样本结果不代表多样本质量验收、CPU/GPU 数值一致或服务器部署验收。

## `mmcv._ext` 的真实导入链与判断

未绕开时的完整 traceback 指向：

```text
app.model_template.build_model
 -> runtime_vendor.intern_image
 -> from mmseg.models.builder import BACKBONES
 -> mmseg.models.__init__ (导入全部模型)
 -> mmseg.models.backbones.fast_scnn
 -> mmseg.models.decode_heads.psp_head
 -> mmseg.models.decode_heads.__init__ (导入全部 head)
 -> mmseg.models.decode_heads.ann_head
 -> mmseg.models.decode_heads.decode_head
 -> mmseg.models.losses.__init__ (导入全部 loss)
 -> mmseg.models.losses.focal_loss
 -> from mmcv.ops import sigmoid_focal_loss
 -> mmcv.ops.__init__ -> mmcv.ops.active_rotated_filter
 -> mmcv.utils.ext_loader.load_ext('_ext', ...)
 -> ModuleNotFoundError: No module named 'mmcv._ext'
```

当前可信模型只构建 `EncoderDecoder`、`InternImage`、`UPerHead`、`FCNHead`、`CrossEntropyLoss`；不使用 `FocalLoss`、`sigmoid_focal_loss` 或 `active_rotated_filter`。独立实验脚本只从**已安装的真实 MMSeg 源文件**导入这些必需类及其注册器，避开包初始化时的全量注册。未伪造 `mmcv._ext` 或其算子。完成的真实前向证明：**当前模型的这条 CPU 推理路径不需要 MMCV 原生扩展**。这不能推及 MMSeg 其他模型、训练或所有输入路径。

原模型 `InternImageLayer` 会传 `use_dcn_v4_op=False`，但现有 `DCNv3_pytorch.__init__` 未声明该关键字。实验脚本以仅接受 `False` 的薄子类接收该标志，仍调用原 `DCNv3_pytorch` 参数构造和 `forward`；未增加模型参数、改变 key/shape 或算子计算。原 CUDA 类与生产代码未修改。

## 真实输入

路径均相对 `D:\workspace\workflow-platform`，文件只读使用。

| 类型 | 路径 |
|---|---|
| Model Definition | `service-python/app/model_definitions/INTERNIMAGE_T_UPERNET_WHEAT_V1.json` |
| checkpoint | `.runtime/local-server/storage/federated-models/WF_EXAMPLE/weights-v1/5ea1d870-a55f-4d7f-b161-fbf37cdfba9c/global_weights.pt` |
| Manifest | 同一目录的 `aggregation-manifest.json` |
| 图片 | `.runtime/local-server/storage/datasets/DA_EXAMPLE/content/images/group1__ADE_train_00000007.jpg_1_0.png` |
| 标注 | 同一数据集 `content/masks/group1__ADE_train_00000007.jpg_1_0.png` |

checkpoint SHA-256：`31bf6c2909237dee02cd35a9524fba5891a9bf2fdd686db40a28d928912d5061`；236,106,202 字节、728 个 float32 Tensor、58,963,958 个元素。图片解码为 500×500×3；真实标注含 0、1、2 三类和 255 ignore。

## 实测结果

环境：已有 `workflow-internimage-cpu311`，Python 3.11.17、PyTorch 2.7.1+cpu、轻量 MMCV 1.6.2、MMSegmentation 0.27.0、timm 0.6.13。本轮未安装、编译或更改环境。运行命令如下，进程退出码 **0**、状态 `TECHNICAL_PASS_REVIEW_METRICS`。

```powershell
Set-Location 'D:\workspace\workflow-platform'
$env:PYTHONDONTWRITEBYTECODE = '1'
& 'D:\NJUST\environment\envs\workflow-internimage-cpu311\python.exe' 'service-internimage-runtime/tools/internimage_cpu_full_validation.py' `
  --definition 'service-python/app/model_definitions/INTERNIMAGE_T_UPERNET_WHEAT_V1.json' `
  --weights '.runtime/local-server/storage/federated-models/WF_EXAMPLE/weights-v1/5ea1d870-a55f-4d7f-b161-fbf37cdfba9c/global_weights.pt' `
  --manifest '.runtime/local-server/storage/federated-models/WF_EXAMPLE/weights-v1/5ea1d870-a55f-4d7f-b161-fbf37cdfba9c/aggregation-manifest.json' `
  --image '.runtime/local-server/storage/datasets/DA_EXAMPLE/content/images/group1__ADE_train_00000007.jpg_1_0.png' `
  --mask '.runtime/local-server/storage/datasets/DA_EXAMPLE/content/masks/group1__ADE_train_00000007.jpg_1_0.png'
$LASTEXITCODE
```

| 检查 | 实测 |
|---|---|
| 完整模型构建 | 通过，约 800 ms；使用原始可信模型配置和 Python DCNv3 |
| 全模型加载 | `strict=True` 通过；728 个 key 顺序一致；missing / unexpected / shape / dtype mismatch 均为空 |
| 真实图片 CPU 前向 | 通过；输入 `[1,3,480,480]`，约 **1,079 ms**（含输出检查） |
| 解码 logits | `[1,3,120,120]`；全部有限，NaN、正负 Inf 均为 0 |
| 分割输出 | `[500,500]`、int64；预测像素数：0 类 82,917、1 类 53,811、2 类 113,272 |
| 单样本真实标注指标 | mIoU **0.810312**、mAcc **0.913045**、aAcc **0.903567**；有效像素 244,233；三类 IoU 依次为 **0.934667 / 0.678911 / 0.817358** |
| 进程 RSS | 前向前 856,756,224 字节；前向后 1,175,400,448 字节；采样峰值 1,175,355,392 字节（约 1.09 GiB） |

脚本最初使用模块 forward hook 观察 logits；MMSeg 0.27 直接调用 `decode_head.forward_test()`，该 hook 不触发，造成一次**脚本误报**。已改为观察真实调用点，随后复跑得到上表结果。没有对模型输出进行填充、跳过或修补。单样本分割指标良好，但仍需多样本验证及同权重 CPU/GPU 数值对比，才能决定是否把 CPU 方案作为正式 Runtime；本轮没有部署或服务器验收结论。

本轮只修改 `service-internimage-runtime/tools/internimage_cpu_full_validation.py` 和本报告。未修改 GPU Runtime、业务源码、Model Definition、checkpoint、Manifest、数据库或 Docker。

## 2026-10-18 多图片 CPU 工程验证

新增独立批量入口 `service-internimage-runtime/tools/internimage_cpu_batch_validation.py`，复用本报告的真实 Global Weights、Definition、Python DCNv3、预处理、后处理和 `ConfusionMetrics`。模型只构建 **1 次**、`strict=True` 加载 **1 次**，随后顺序推理；单张入口复跑仍为退出码 0、mIoU `0.810312369587883`。

**数据划分依据：** `D:\workspace\federated-weights-lab\internimage\handoff\data\files.txt` 中可用的 10 对文件全部以 `training__ADE_train_` 开头；项目运行目录 `DA_EXAMPLE/content` 的另 1 对文件源于 `ADE_train_00000007`。训练配置 `upernet_internimage_t_wheat_tv95_480.py` 指向 `tv_95/images/val`、`annotations/val` 和 `splits/val.txt`，但 `wheat_internimage_dataset/configs/dataset_config.yaml` 指定的本机处理后数据根目录当前不存在。未发现可用的独立验证/测试配对。因此本轮只找到 **11 对训练来源的真实图片与 Mask**，虽少于目标约 20 张，仍可做工程稳定性检查，**不能作为独立泛化评估或对外测试集精度**。

实测命令使用已有 `workflow-internimage-cpu311` 环境，输出位于被 Git 忽略的 `zhongjianchanwu/experiment-reports/internimage-cpu-batch-20261018/`。完整逐张路径、mIoU、延迟、异常和 GC 后 RSS 见 `results.json`。进程退出码 **0**。

| 指标 | 实测 |
|---|---:|
| 成功 / 失败 | **11 / 0**；11 张解码、Mask 标签、有限 logits 和三类输出检查均通过 |
| 累计混淆矩阵 mIoU | **0.8224245215** |
| 各类 IoU：背景 / 健康小麦 / 倒伏小麦 | **0.9641488418 / 0.8263778024 / 0.6767469204** |
| mAcc / aAcc | **0.8895609106 / 0.9078559813**；有效像素 2,722,868 |
| 预热后延迟（排除首张，10 张） | 平均 **926.6242 ms**，P50 **926.637 ms**，P95 **957.8156 ms** |
| 运行期间最大进程 RSS | **1,179,410,432 字节**（约 1.10 GiB） |
| GC 后首张至末张 RSS 净变化 | **+1,998,848 字节**（约 1.9 MiB）；11 张内未见明显持续增长 |

三张对照图每张从左到右为**原图、真实 Mask、预测 Mask**，ignore 255 显示为灰色：

- `zhongjianchanwu/experiment-reports/internimage-cpu-batch-20261018/comparison_001_training__ADE_train_00000109.png`
- `zhongjianchanwu/experiment-reports/internimage-cpu-batch-20261018/comparison_006_training__ADE_train_00000149.png`
- `zhongjianchanwu/experiment-reports/internimage-cpu-batch-20261018/comparison_011_group1__ADE_train_00000007.jpg_1_0.png`

人工查看第 6 张可见倒伏小麦区域被明显预测为健康小麦；该张 mIoU 约 **0.413**。另有仅背景样本的单张 mIoU 达 1.0，不能用逐张平均替代上述累计混淆矩阵指标。**结论：值得继续正式 CPU Runtime 适配，尚不建议直接部署。** 本轮证明这 11 张上的计算路径、吞吐和内存表现可行；部署前仍需独立验证集、同权重 CPU/GPU 对比和目标服务器负载下的性能检查。未安装依赖、运行 Docker、连接服务器或改动正式 Runtime。
