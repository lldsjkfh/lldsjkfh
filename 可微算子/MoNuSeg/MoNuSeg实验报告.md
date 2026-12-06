# MoNuSeg 真实数据：可微欧拉算子的验证、训练对照与数学解释

实验日期：2026-12-01。本文结果由保存的 CSV/JSON 自动生成，所有模型均已实际训练和测试。

## 1. 先看结果与适用范围

真实标注的 180 个固定裁块上，min 与 product 两版均通过零参数、二值保真度和梯度有限检查：ρ=1，最大绝对误差=0。
训练对照使用 3 个随机种子 [42, 1042, 2042]，每种方法每个种子训练 30 epochs×24 steps，完整测试图 14 张。
平均 Dice 最高的设置为 **baseline**；二值欧拉数 MAE 最低的设置为 **min**。
min 相对 baseline 的 Dice 差为 -0.000047，欧拉 MAE 差为 -14.95（此误差指标越低越好），即欧拉 MAE 下降 24.54%。
这些是本次小规模实验的观测结果，不能由数学可微性直接推导出准确率提升。

|设置|Dice（种子均值±SD）|IoU|β₀ MAE|β₁ MAE|χ MAE|
|---|---:|---:|---:|---:|---:|
|baseline|0.7982±0.0055|0.6654|63.50|6.43|60.93|
|product|0.7537±0.0178|0.6067|93.81|14.21|103.60|
|min|0.7982±0.0050|0.6653|47.48|5.88|45.98|
|min_span|0.7980±0.0054|0.6651|51.17|6.64|48.90|

统计单位：每个种子先对相同 14 张测试图取均值，再对种子取均值与样本标准差。
这不是把同一张图的不同种子当成独立患者；未进行显著性检验。所有方法都同时报告 β₀、β₁，避免 χ 中的错误抵消。
Boundary F1 使用二值轮廓与两次四邻接膨胀，匹配容差为 2 px 的 Manhattan 邻域；它是本文明确约定的辅助指标。

![测试集指标](analysis/test_metrics.png)

## 2. 数据、划分和公平对照

来源为官方 MoNuSeg 数据的 RationAI 镜像，固定 revision `4812ea499ff8f6fad2df7af0c9aa459773e22459`。
镜像训练表包含 37 张；按镜像 `gen_script.py` 中原始 30 个 case ID 白名单排除额外 7 张。
原始 30 张按 seed=42、患者划分为训练 24 / 验证 6；原始测试 14 张保持独立。名单、SHA256、每例拓扑统计见 `data/manifest.json` 和各运行的 `data_manifest.json`。
代码检查原图 ID 与患者前缀均无交集；随机裁块发生在划分之后。

实例掩膜取并集作为语义前景。相触细胞核在并集中可能合并，因此本文的 β₀ 与 χ **不是标注核实例计数**。
本实验验证语义分割及其拓扑；未声称复现官方实例分割排行榜，也不将连通块冒充实例分割来计算官方 AJI。
数据遵循来源标明的 CC BY-NC-SA 4.0，仅用于本次研究验证。

四种设置共享小 U-Net（base=16、三次下采样、GroupNorm）、相同种子初始化、同一随机裁块/翻转/90°旋转/轻微颜色增强序列、相同步数与学习率计划。
所有正式训练均按用户要求在同一张 A800（节点 a800:0）上顺序执行，统一 Python 数值依赖。早期未补齐依赖的尝试在导入 SciPy 时失败、没有进入训练，不计入结果；4090 排队任务已取消。
输入保持原像素尺度，每步 batch=8、256×256 裁块；AdamW，lr=0.001，weight_decay=0.0001，cosine 到 1e-5。
FP32 网络计算、禁用 TF32，欧拉空间求和使用 FP64。代码无预训练权重。
每个 epoch 使用预先固定的 24 个验证裁块（每张验证图四个象限中心）选择最佳 Dice checkpoint。
完成所有方法的 checkpoint 选择后，才加载测试数据。
测试采用 256 窗、stride=192 的重叠概率平均，阈值统一为 0.5，无后处理，无测试集调参。

实际选择的 checkpoint：

|设置|seed 42 最佳 epoch|seed 1042 最佳 epoch|seed 2042 最佳 epoch|
|---|---:|---:|---:|
|baseline|29|30|26|
|product|1|1|1|
|min|29|30|26|
|min_span|29|30|26|

**乘积训练分支的关键限制：三个种子的最佳验证 checkpoint 都停留在 epoch 1，此时 λ=0。**
随后开启 product 拓扑项，验证 Dice 明显下降；虽然完成了全部 30 epochs，最佳权重回退到了尚未施加非零拓扑项的阶段。
因此表中的 product 分数表示这份固定训练配置的失败结果，不能当作充分调参、成功收敛后的乘积约束模型来比较方法上限。
同一 λ 不等于同一梯度尺度：在 epoch 2，三个种子的平均未加权拓扑损失，product 为 23.984、min 为 0.098。
要做更完整的方法比较，应仅基于训练/验证数据重新标定损失尺度或扫描各自 λ，再锁定配置做独立实验。
本次保留这个失败及所有曲线，不根据已查看的测试结果追调参数。

![训练曲线](analysis/training_curves.png)

## 3. 图片怎样进入模型：每一步与代码对照

![实际运行流程图](analysis/model_process.png)

```python
# image: NumPy uint8，(H,W,3)，三个颜色通道
x = torch.from_numpy(image.copy()).permute(2, 0, 1)[None].float() / 255
logits = unet(x)                   # (B,1,H,W)
prob = logits.sigmoid()            # 前景概率；不是 RGB 的某个通道
soft_chi = euler_characteristic_2d(prob, mode="min")  # (B,)
true_chi = euler_characteristic_2d(target.float(), mode="min")
```

图中固定测试裁块的独立前向读数为 χ̃(p)=31.076、χ(y)=42；这是整块的解释性读数。
实际训练将 256×256 概率图分成 16 个 64×64 窗，并在各窗分别计算损失。窗边界视为开放边界，预测与真值使用完全相同裁切。
局部窗减少远距离错误的抵消，但不能完全消除同一窗口内的抵消，也不等价于整图欧拉数。

## 4. 数学原理：为什么 min 是水平集积分

把前景像素当作网格顶点。两个四邻接前景顶点形成一条边；2×2 四个前景顶点形成一个方形面。
这里固定前景四连通、背景八连通，有限图像边界外没有顶点和边。二值图 y 的欧拉数为

$$
\chi(y)=\beta_0(y)-\beta_1(y)
=\sum_i y_i-\sum_{(i,j)\in E_h}y_iy_j
-\sum_{(i,j)\in E_v}y_iy_j
+\sum_{(i,j,k,l)\in F}y_iy_jy_ky_l.
$$

对二值变量，乘积与 min 完全相同，所以两版在二值输入都能严格复现这一定义。
对概率 p，定义超水平集 $y_i(t)=\mathbf1[p_i\ge t]$，则

$$
\int_0^1 y_i(t)dt=p_i,\qquad
\int_0^1 y_i(t)y_j(t)dt=\min(p_i,p_j).
$$

四个顶点同理得到四角 min。把局部欧拉公式代入积分，并交换有限求和与积分：

$$
\widetilde\chi_{\min}(p)
=\int_0^1\chi(\{p\ge t\})dt
=\sum p-\sum\min(p_i,p_j)+\sum\min(p_i,p_j,p_k,p_l).
$$

这就是 Choquet/Lovász 风格的水平集扩展：它汇总所有阈值，不必选择一个硬阈值参与反向传播。
它的精确目标是**水平集欧拉曲线的积分**，不是对所有软概率都等于原二值图的整数拓扑。
欧拉集合函数不是单调容量：例如一行 `101` 加入中点成为 `111`，χ 从 2 降到 1。
因此这里的 Choquet 风格是指上述水平集构造，不能由此推断单调容量的全部性质，也不能推断算子或训练损失凸。

```python
eh = torch.minimum(p[..., :, :-1], p[..., :, 1:])
ev = torch.minimum(p[..., :-1, :], p[..., 1:, :])
face = torch.stack([p[..., :-1, :-1], p[..., :-1, 1:],
                    p[..., 1:, :-1], p[..., 1:, 1:]]).amin(0)
# 各项以 float64 空间归约，减轻大图正负计数相消
chi = sum_pixels(p) - sum_pixels(eh) - sum_pixels(ev) + sum_pixels(face)
```

product 版本将边和面分别换成相邻概率的乘积。其含义是独立 Bernoulli 顶点随机集合的期望欧拉数：
$\widetilde\chi_{\mathrm{prod}}(p)=\mathbb E[\chi(Y)]$，其中 $Y_i\sim\mathrm{Bernoulli}(p_i)$ 独立。
自然分割概率的邻域通常高度相关，因此这份独立随机占据假设会对大片灰色区域产生大量期望微结构。
这解释了 product 在低置信度或宽灰边界场上可能出现很大的软 χ；它不是程序浮点溢出的同义词。

例如 128×128、每个像素概率均为 0.5 的常值场：min 输出 0.5，因为所有阈值图都只能是整块或空集；
product 输出 $16384(0.5)-32512(0.5)^2+16129(0.5)^4=1072.0625$。
后者对应独立像素随机采样产生的众多碎片与孔洞。两种扩展回答的概率问题不同，所以二值一致并不意味着软值一致。

min 分段线性、几乎处处可微。在唯一最小值处，min 的梯度传给该顶点；相等最小值处使用 PyTorch 的合法子梯度分配。
`minimum` 对并列两点均分，`amin` 对并列四角均分。由 V、负边、正面的导数组合得到局部梯度，再通过链式法则回传到网络。
min 在临界点并非处处光滑；有限梯度检查证明数值可用，不证明梯度会自动识别语义上应该修复的桥。

## 5. 损失怎样与 PyTorch 训练结合

对每个局部窗口 w，真值 $c_w=\chi(y_w)$，预测 $\hat c_w=\widetilde\chi(p_w)$。
本实验采用

$$
L_{top}=\operatorname{mean}_w\operatorname{SmoothL1}
\left(\frac{\hat c_w}{1+|c_w|},\frac{c_w}{1+|c_w|}\right),
\quad
L=L_{BCE}+L_{softDice}+\lambda_e L_{top}.
$$

λ 从第一个 epoch 的 0 按五个 epoch 线性增至 0.1；baseline 始终没有拓扑项。
分母按目标量级归一化，防止核多的窗口绝对计数支配损失。这是训练损失的尺度选择，不会改变算子数学定义。

```python
logits = model(images)
prob = logits.sigmoid()
loss = segmentation_loss(logits, target)  # BCE + soft Dice
if method != "baseline":
    loss = loss + weight * topology_loss(prob, target, method, window=64)
optimizer.zero_grad(set_to_none=True)
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
optimizer.step()
```

只有 U-Net 有训练参数。`Euler2D` 内没有参数，不能把“整个分割网络零参数”作为验收结论。
baseline 仍能通过像素监督学到形状；拓扑项是一项有偏好且可能引入权衡的辅助约束。

## 6. 概率范围不足 1：跨度归一化的作用与限制

min_span 对每个 64×64 窗使用 $q=(p-\min p)/(\max p-\min p)$；跨度不超过 1e-6 的常值窗口按零输出处理。
本实验的归一化用于训练辅助分支；测试仍按原始 sigmoid 概率和固定 0.5 阈值评价。
近常值归零是工程约定：全 1 常值窗也会被归零，因此不能把原始 min/product 的全体二值精确保真结论直接移植到这个归一化分支。
它把有效阈值范围重新铺满 [0,1]，对应

$$
\widetilde\chi_{\min}(q)
=\frac1{b-a}\int_a^b\chi(\{p\ge t\})dt,\quad a=\min p,\;b=\max p,\;b>a.
$$

如果仅仅是概率被整体正仿射压缩，跨度归一化可以消掉范围缩短造成的积分偏差。
但若窄桥在大多数阈值下已经断裂，或模糊把两个峰/孔融合，重标度不能恢复已丢失的几何信息。
它还会放大近常值窗口中的微小噪声，因此不能宣称“归一化必然防止桥断”。
训练中梯度也穿过 min/max，而非把统计量偷偷 detach；这会使少数极值点承受额外梯度，属于该方案的实际行为。

另一条方向是预先指定权函数的过滤积分 $\int w(t)\chi(p\ge t)dt$（如排除低置信水平），但必须披露 w 与有效阈值范围；它改变目标语义。
本次训练实现 min_span，未把未训练的过滤积分写成已验证改进。

此前的双孔实验已扫描 312 组桥宽/模糊/幅值配置，包括 1–2 px 隔带。
例如 1 px 隔带、σ=1、幅值=0.6 时，目标 χ=-1，原始 min≈-0.2394，跨度归一化 min≈-0.3989；
仅重标度没有恢复原始拓扑。完整扫描 CSV 与窄桥图保存在个人工作区的 `euler_c_math/`，属于合成压力测试，不能称为 MoNuSeg 网络预测。

![合成窄桥失效扫描](analysis/synthetic_narrow_bridge.png)

![真实数据模糊实验](analysis/real_blur_stability.png)

真实标注裁块只用于算子诊断，并不冒充网络预测。上图同时报告相关性与数值 MAE；
裁块为 128×128，每张验证图取 30 个固定随机坐标；高斯滤波使用 nearest 边界，σ∈{0,0.5,1,1.5,2,3,4}；
右列另施加 p↦0.1+0.7p，以隔离概率范围压缩的影响。
高 ρ 可以与明显数值偏差并存。强模糊后 min 也会跌破 0.95，失败情况保存在原始 CSV 中。
以前的混合合成软输入测试（min ρ≈0.890、product ρ≈0.774）仍然是未通过，不会被本次二值结果替换。

![梯度方向](analysis/real_gradient.png)

这里红色为正梯度，梯度下降会减小概率；蓝色为负梯度，会增大概率。
这是固定真实标注经人工模糊后的诊断，标题明确标注人工构造；单步图仅解释更新方向，不能作为拓扑已修复的证据。

## 7. 真实测试图对比

![固定测试裁块比较](analysis/prediction_comparison.png)

为避免只挑有利结果，固定展示测试集 case ID 排序前三张的中心 256×256 区域，均取 seed=42。
图下注明的是对应**整张 1000×1000 图**的 Dice 和欧拉误差，不把局部截图指标与整图指标混淆。

![整图误差](analysis/full_image_errors.png)

## 8. 验收记录、文件与复现

真实图二值验收：180 裁块，参数=0，min/product 的 ρ=1.000000、最大误差=0、梯度全有限。
此外，四个训练分支在本地 CPU 和云端 GPU 都做了前向/反向检查，训练逐步检查有限 loss，并以非有限梯度报错方式裁剪。
离散 β₀/β₁/χ 的 SciPy 实现已在空图、满图和随机图上与 skimage 四连通定义核对。

云端容器持久目录：`/my_workspace/monuseg_euler_20261201/`（网页中的 `my_files/` 是虚拟前缀，不应再拼进容器路径）。
在网页“个人工作区”中打开 `my_files/monuseg_euler_20261201/`：

- `data/`：24/6/14 全部 NPZ 与划分 manifest。
- `code/`：本次源代码与配置；本报告放在实验目录根部，均不包含内部讲义或账号凭据。
- `local_tools/`：本机下载、提交、同步与验收脚本的归档；DPAPI 凭据文件不在其中，运行这些编排脚本需保留本机的 work/outputs 布局。
- `results/seed_*/`：四种方法的 best/last 权重、每张测试图的完整 float32 概率、CSV、配置和数据快照。
- `analysis/`：本报告引用的 PNG/SVG、算子验收与汇总表。
- `archived_runs/`：平台任务日志、复现清单及运行产物的额外副本。
- `source_archive/`：原始公开 Parquet 与镜像说明；超出 64MB 上传限制的文件分片保存，可按清单无损拼接并核对 SHA256。
- `euler_c_math/`：此前完整数学推导、312 组窄桥扫描、合成单元测试和流程图。
- `workspace_verification.json`：通过个人工作区 API 回读实际文件、核对数据/图表/报告哈希与权重/预测数量的最终验收记录。

本地目录 `outputs/monuseg_euler/` 保留代码、报告、图表及下载的指标；`cloud_results/` 保留三个种子的指标、seed42 的最佳权重和用于固定展示的预测。
完整所有预测/last 权重在个人云端工作区，避免本地下载重复的大文件。

```powershell
python train_monuseg.py --smoke
python validate_real_operator.py --data <data目录> --out analysis
python train_monuseg.py --data <data目录> --out <结果目录>/seed_42 --seed 42
# 对 1042、2042 重复；下载云端结果后重新生成图文报告：
python build_report.py --data <data目录> --results cloud_results
```

主要代码：`topology.py`（数学算子）、`train_monuseg.py`（网络/训练/离散评价）、`validate_real_operator.py`（真实标注检查）、`build_report.py`（真实运行图与报告）。
本地复现元数据见 `cloud_results/seed_*/job_metadata.json`；云端对应 `results/seed_*/job_metadata.json` 与 `archived_runs/`。
账号凭据仅留在本机加密存储，不进入实验文件。

数据来源与实现文档：

- [MoNuSeg 官方数据说明](https://monuseg.grand-challenge.org/Data/)
- [RationAI/MoNuSeg 固定镜像版本](https://huggingface.co/datasets/RationAI/MoNuSeg/tree/4812ea499ff8f6fad2df7af0c9aa459773e22459)
- [PyTorch minimum](https://docs.pytorch.org/docs/stable/generated/torch.minimum.html)
- [PyTorch amin 的梯度说明](https://docs.pytorch.org/docs/stable/generated/torch.amin.html)

本报告的训练结果以保存的实测文件为准；数据授权与镜像来源说明随 manifest 一起保留。
