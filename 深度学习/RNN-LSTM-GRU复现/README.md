# Adding＋PTB 对照实验工程

先阅读 [实验方案](实验方案.md)。最终结果由 `build_report.py` 从真实训练记录生成；数据、代码、权重、指标及运行证据保存在本目录。原先的 JSB / Nottingham 实验不受影响。

## 环境

云端环境随节点而异，实际每次运行以 environment.json 为准。已完成的 Spark 运行记录为 NVIDIA GB10 / PyTorch 2.12.0+cu130 / Python 3.12.13 / NumPy 2.4.6 / CUDA 13.0。代码也支持 CPU 重评估。已完成的本地 GTX 1650 运行使用单独的 Python 3.12 / PyTorch 2.4.1+cu118 环境，未改动系统 Python；用户要求停止后不再启动本地训练。

GTX 1650 的实际训练依赖单独固定在 `requirements-local-cuda118.txt`；使用 Python 3.12 的独立环境执行 `pip install -r requirements-local-cuda118.txt`。本次图表与报告生成在原有 CPU 环境执行（Matplotlib 3.11.2）；训练不依赖 Matplotlib。

```bash
pip install -r requirements.txt
python prepare_data.py
python verify.py
```

`prepare_data.py` 固定下载预处理 PTB 的同一仓库版本。也可通过 `--archive /path/to/source.zip` 指定已下载的同版本仓库归档。已有附带数据时无须再次联网。

## 搜索与训练

```bash
# 示例：完整候选搜索，输出目录必须可写
LABQ_RUN_DIR=/run_out python suite.py --task adding --stage search --seed 101
LABQ_RUN_DIR=/run_out python suite.py --task ptb --stage search --seed 101

# 读取各自搜索输出 chosen_lrs.json，然后传入其 JSON；此处仅展示格式
LABQ_RUN_DIR=/run_out python suite.py --task adding --stage final --seed 11 \
  --chosen '{"rnn":0.001,"lstm":0.003,"gru":0.001}'
```

上例学习率仅为命令格式说明，实际选中值须读取运行产物，不能据此替换真实选参结果。正式种子为 11、22、33、44、55。遗忘门消融用 `--stage ablation`，Adding 种子为 33、44、55，PTB 为 11、22、33。云端续跑的 Adding/seed22 只需 `--lengths 600`，其长度50/200已完成，不重复训练。用户已要求停止本地训练，并随后允许 Spark 参与，之后所有训练只在 A800/Spark 运行；消融固定到对应主实验节点。CPU 检查可加 `--device cpu`。

`train.py` 可直接运行单个设置：

```bash
python train.py --task adding --kind lstm --length 200 --seed 11 \
  --lr 0.003 --steps 5000 --eval-every 250 --device cuda --out /run_out/example
```

## 结果和报告

每个运行输出配置、环境、验证曲线、最佳权重、结果 JSON。Adding 另存测试预测。搜索阶段不会评估测试集。将云端各任务或本地运行目录放到 `results/` 下，保持每个运行的文件在同一目录，然后：

```bash
python audit.py
python build_report.py
```

报告脚本要求 18 个候选、60 个主运行、6 个消融及全部 66 个正式/消融检查点复核记录齐全，避免把不完整实验呈现为完整结果。所有图由实际结果绘制。

云端凭据、提交 payload、下载中的原始归档和环境安装文件仅保存在工作区 `work/`，不属于交付工程。

2026-12-03 新增的独立 `gb10` 节点已通过三架构短运行检查，并加入未开始的 PTB 正式任务调度范围。它与 `spark` 是不同节点；当前获准节点为 `a800:0`、`a800:1`、`spark`、`gb10`。消融继续固定到对应主实验节点，本地训练保持停止。
