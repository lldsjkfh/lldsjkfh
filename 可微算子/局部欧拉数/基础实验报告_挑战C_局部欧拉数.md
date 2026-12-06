# 完整基础实验报告：挑战 C——零参数可微局部欧拉算子

原始实验日期：2026 年 12 月 1 日  
修复实验及报告整合日期：2026 年 12 月 4 日  
两例反面案例考核对照更新：2026 年 12 月 5 日  
实验对象：多线性乘积版 product 与最小核版 min  
姓名／学号：__________

> 本报告整合数学推导、三项门禁、两例反面实验、实际修复、消融及适用边界，所有结果对应已保存的脚本、JSON/CSV 和图片。原始失败记录保留，正文采用完整修复实验的最终结果。代码与报告使用编程智能体辅助；考核要求的“本人亲手构造／操作”和“本人限 200 字分析”仍需本人完成。

## 考核对照：本报告交哪两例，哪些证据还需本人补齐

本次按要求明确指定两例，不把多张窄桥图重复计作多例：

|必交编号|主动改变的条件|必须保留的失败证据|已运行的修复及其边界|对应正文|
|---|---|---|---|---|
|反例 1：秩相关下降|同 180 张图从二值输入改为 σ=0.5 高斯软输入，并做跨度归一化|min ρ 从 1 降至 0.890019；product 从 1 降至 0.774314，均低于 0.95|已知幅值校准＋固定 [0.4,0.6] 带限映射；同批两版恢复 ρ=1。只保证所述受控退化|第 6 节|
|反例 2：错误状态下监督梯度为零|实心方块中挖 3×3 孔，并在背景加独立 3×3 碎片|18 个错误像素；β₀=2、β₁=1，但 χ=1 与目标相同，Lχ=0、max\|∂Lχ/∂P\|=0|像素＋局部监督 240 步后 0 误像素；像素单独也成功，未证明欧拉项带来额外收益|第 7 节|

要求列举的温度极端、移除 eps、1 px 窄桥、孤立噪点是构造示例；本报告选定“秩相关下降”和“监督梯度为零”两类。没有观察到本次两例发生 NaN/Inf，因此不写“数值爆炸”。第 8 节窄桥和逆滤波受噪失败作为额外边界证据保留。

“崩溃”在这里指目标测量或监督作用失效：第一例没有保持模糊前的整数拓扑测量；第二例的全局标量损失无法识别错误。两者都不意味着局部欧拉公式实现错误。正常二值门禁仍然通过，与边界反例失败并不矛盾。

2026-12-05 新增 [两例最小复现脚本](reproduce_required_counterexamples.py)，重新生成原 seed=42 的相同 180 张图，核对原图哈希，再复验两类失败与第二例四分支修复。输出另存 `required_counterexamples/`，不覆盖 12 月 1 日与 4 日的原始失败及修复结果。

|证据要求|当前状态|提交时如何使用|
|---|---|---|
|两例构造、触发条件、定量失效及修复|AI 辅助代码和实验结果已保存|查看第 6–7 节及新复验 JSON|
|失效图和修复对照图|已生成程序实测图|下方两图可在本机打开，结合运行终端由本人截图|
|本人亲手构造／操作的运行记录|尚未验证|本人理解并实际执行构造；记录亲自设置的参数、日期和运行输出|
|本人截图|尚未补入|程序导出 PNG 和智能体运行日志不能直接改称本人操作截图|
|本人限 200 字根因与修复分析|待本人填写|第 11 节只留填写位置和自查问题，不代写本人分析|

![反例1：同180张的正常、失败、修复定量对照；程序实测图，非本人操作截图](required_counterexamples/01_rank_failure_and_repair.png)

![反例2：错误结构、零监督梯度及有监督修复；程序实测图，非本人操作截图](required_counterexamples/02_zero_gradient_and_repair.png)

技术证据已对应两例要求，但“本人亲手构造、截图、独立分析”仍需本人完成，因此当前不能标为整项考核全部完成。

## 摘要

本实验从二值网格的局部欧拉公式出发，实现无可学习参数的 product 和 min 两种二维算子。二者分别测量独立 Bernoulli 顶点占据的期望欧拉数，以及共享阈值下的水平集欧拉积分。六类、共 180 张二值合成图上，两版与 `skimage.measure.euler_number` 真值的 Spearman 相关均为 1，最大绝对误差为 0；float32/float64 反向传播均无 NaN/Inf，梯度方向经热力图、有限差分及下降检查验证。

两例反面实验及修复构成本报告的第二部分。第一例中，同 180 张图经 σ=0.5 模糊及跨度归一化后，min/product 的相关降至 0.890019/0.774314；用已知幅值校准和固定 [0.4,0.6] 带限积分后，两版相关恢复为 1、误差为 0。第二例中，新增碎片与孔洞使全局 χ 仍与目标相同，全局损失及其梯度均为 0；加入像素和局部欧拉监督，运行 240 步有监督概率场优化，错误像素从 18 降至 0。消融同时表明，像素监督单独也能完成该修复，局部欧拉单独仍失败。

另外扫描 312 组双孔窄桥条件。代表性 1 px、σ=1 隔带在已知核、无噪条件下经逆滤波恢复双孔，但噪声标准差 0.001 时该方案已失败。实验支持受控条件下的算子保真度与修复，不构成未知模糊、噪声或真实网络泛化的保证。

## 1. 实验目的与考核范围

本报告对应基础实验，目标是回答三个问题：

1. 能否从离散公式构造零参数、可以反向传播的欧拉算子？
2. 算子能否在至少 100 组合成图形上通过二值保真度与梯度健康门禁？
3. 哪些输入或监督方式会失效，如何实际修复当前反例，修复结论受什么条件限制？

正式基础验收使用 180 张二值合成图；模糊软输入作为同批数据的边界诊断单独报告。MoNuSeg 网络训练属于后续实验，详见另行保存的报告，不用于替代本报告的合成门禁。

## 2. 实验环境与材料

下表来自实验执行时保存的 `results.json`，不表示报告整理日重新检测的环境。

|项目|实际记录|
|---|---|
|Python|3.13.9，`D:\python\python.exe`|
|PyTorch|2.15.0+cpu|
|NumPy / SciPy|2.5.3 / 1.18.1|
|scikit-image / Matplotlib|0.26.0 / 3.11.2|
|设备|本地 CPU；基础实验未使用 GPU|
|主要数值精度|float64；门禁另复验 float32|
|随机种子|42|
|图像拓扑约定|前景四连通，背景八连通|
|算子输入／输出|`(B,1,H,W)` 浮点图／`(B,)` 标量|

主要材料为 `euler_operator.py`、`run_experiments.py`、`validate_unit_gates.py` 及其输出。验收时记录的算子 SHA256 为：

```text
d3a59b3a024a0fb3598c0d44ecfa85d1a384791b6404cbd61442ad3a7aadb9a2
```

## 3. 数学原理与实现

### 3.1 二值欧拉数：连通分量减孔洞数

二维欧拉数定义为

$$
\chi=\beta_0-\beta_1,
$$

其中 β₀ 为前景连通分量数，β₁ 为孔洞数。一个实心区域 χ=1，一个圆环 χ=0，一个连通双孔区域 χ=−1。

本实验将前景像素中心看作顶点：水平或垂直相邻的两个前景点构成一条边，2×2 四个前景点构成一个面。对角点之间不加边，图像外不补点。

![局部顶点、边和面的计数](figures/01_local_cells.png)

二值图 \(y_i\in\{0,1\}\) 的局部公式为

$$
\chi(y)=\sum_i y_i
-\sum_{(i,j)\in E_h}y_i y_j
-\sum_{(i,j)\in E_v}y_i y_j
+\sum_{(i,j,k,l)\in F}y_i y_j y_k y_l.
$$

例如实心 2×2 块共有 4 个顶点、4 条边、1 个面，χ=4−4+1=1。所有离散对照均使用 `connectivity=1`，避免四连通和八连通定义混用。

### 3.2 product：独立占据下的期望欧拉数

把二值数换成概率并保留乘积：

$$
\widetilde\chi_{\mathrm{prod}}(p)
=\sum_i p_i-\sum_{E_h}p_ip_j-\sum_{E_v}p_ip_j
+\sum_Fp_ip_jp_kp_l.
$$

若每个顶点独立满足 \(Y_i\sim\mathrm{Bernoulli}(p_i)\)，则乘积是相邻顶点联合占据的概率，因此

$$
\widetilde\chi_{\mathrm{prod}}(p)=\mathbb E[\chi(Y)].
$$

该式是多项式，可直接求导。独立占据会生成很多随机细碎结构，其期望拓扑不一定接近原始几何对象。

### 3.3 min：共享阈值下的水平集积分

让所有像素共享阈值 \(t\)，定义 \(y_i(t)=\mathbf1[p_i\ge t]\)。有

$$
\int_0^1 y_i(t)\,dt=p_i,\qquad
\int_0^1 y_i(t)y_j(t)\,dt=\min(p_i,p_j).
$$

四点联合指示函数的积分同样是四点最小值。将其代入局部公式，得到

$$
\boxed{
\widetilde\chi_{\min}(p)
=\sum_i p_i-\sum_{E_h}\min(p_i,p_j)
-\sum_{E_v}\min(p_i,p_j)+\sum_F\min(p_i,p_j,p_k,p_l)
=\int_0^1\chi(\{p\ge t\})\,dt.
}
$$

![共享阈值与独立占据的区别](figures/02_why_min.png)

min 实际测量的是所有阈值下欧拉数曲线的积分，通常不是整数。二值输入时，min 和乘积都等于逻辑 AND，因此两版退化成同一离散公式。

这是 Choquet/Lovász 风格的水平集扩展。欧拉集合函数不单调，例如 `101` 加入中间像素成为 `111`，χ 从 2 降至 1；不能据此推断单调容量的全部性质或训练损失凸。

### 3.4 与 PyTorch 张量操作对应

以下代码与基础实验算子使用的计算方式一致。这里的空间求和沿用输入 dtype；基础主实验用 float64，另检查 float32，勿与后续 MoNuSeg 的 FP64 归约实现混淆。

```python
import torch
from torch import nn

def euler_characteristic_2d(prob, mode="min"):
    if prob.ndim != 4 or prob.shape[1] != 1:
        raise ValueError("Expected (B,1,H,W)")
    left, right = prob[..., :, :-1], prob[..., :, 1:]
    top, bottom = prob[..., :-1, :], prob[..., 1:, :]
    corners = torch.stack([
        prob[..., :-1, :-1], prob[..., :-1, 1:],
        prob[..., 1:, :-1], prob[..., 1:, 1:]
    ])
    if mode == "min":
        eh = torch.minimum(left, right)
        ev = torch.minimum(top, bottom)
        face = corners.amin(dim=0)
    elif mode == "product":
        eh, ev = left * right, top * bottom
        face = corners.prod(dim=0)
    else:
        raise ValueError(mode)
    dims = (1, 2, 3)
    return (prob.sum(dims) - eh.sum(dims)
            - ev.sum(dims) + face.sum(dims))

class Euler2D(nn.Module):
    def __init__(self, mode="min"):
        super().__init__()
        self.mode = mode

    def forward(self, prob):
        return euler_characteristic_2d(prob, self.mode)
```

计算图没有硬阈值、NumPy 转换或学习权重。min 分段线性、几乎处处可微；唯一最小值处梯度传向对应点，并列最小值处使用框架规定的次梯度分配。product 是光滑多项式。可反传不等于每个位置都有梯度，也不等于能唯一定位应修复的结构。

### 3.5 梯度为什么能够传回概率图

在没有最小值平局的区域，min 版对一个像素的偏导可写成

$$
\frac{\partial\widetilde\chi_{\min}}{\partial p_i}
=1-\sum_{\substack{e\ni i}}\mathbf1[i\text{ 是边 }e\text{ 的最小点}]
+\sum_{\substack{f\ni i}}\mathbf1[i\text{ 是面 }f\text{ 的最小点}].
$$

因此，正负贡献来自同一个像素参与的顶点、边和面。以目标欧拉数为监督，

$$
L_\chi=\tfrac12(\widetilde\chi(p)-\chi(y))^2,\qquad
\frac{\partial L_\chi}{\partial p_i}
=(\widetilde\chi(p)-\chi(y))
\frac{\partial\widetilde\chi(p)}{\partial p_i}.
$$

梯度下降按 \(p_i\leftarrow p_i-\eta\,\partial L/\partial p_i\) 更新。负梯度会提高该处概率，可能接通连接通道；正梯度会降低概率，可能削弱多余分量。具体方向由局部计数和全局残差共同决定，χ 本身没有包含完整的空间语义。

如果概率来自网络 \(p=\operatorname{sigmoid}(z_\theta)\)，链式法则继续给出

$$
\frac{\partial L_\chi}{\partial\theta}
=\sum_i\frac{\partial L_\chi}{\partial p_i}
p_i(1-p_i)\frac{\partial z_{\theta,i}}{\partial\theta}.
$$

欧拉层零参数与网络可训练可以同时成立：欧拉层提供对输入的导数，优化器更新网络参数。基础门禁及本报告的反例修复直接操作合成概率场，没有进行这一步网络训练；网络和 MoNuSeg 结果不计入这里的门禁。

## 4. 实验流程

|步骤|操作|检查内容|
|---|---|---|
|1|参数化生成六类二值图，共 180 张|尺寸、位置、旋转、长宽比、桥宽、孔洞或分离分量等变化|
|2|逐图计算离散 χ 真值|`skimage.measure.euler_number(mask, connectivity=1)`|
|3|输入 min/product 算子|参数量、Spearman ρ、MAE、最大误差|
|4|对二值、软图和特殊图反传|梯度存在、输出及梯度有限|
|5|固定 2×2 样例求损失梯度|手算、热力图、有限差分、一步下降|
|6|模糊及跨度归一化同批图|检验软输入保真度退化|
|7|构造碎片＋孔洞抵消|观察全局损失失效和零梯度|
|8|固定校准＋带限积分，重新验收同 180 张图|不换样本，检查修复后保真度及梯度|
|9|相同初值运行四种监督，各 240 步|区分全局／局部／像素／联合损失的作用|
|10|扫描双孔窄桥，补充已知核逆滤波|检查无噪恢复与受噪失效|

```mermaid
flowchart TD
    A["六类合成几何 Y：180×96×96"] --> B["skimage 四连通离散 χ 真值"]
    A --> C["增加批次和通道维：B×1×H×W"]
    C --> D["零参数 min / product"]
    B --> E["逐图比较：ρ、MAE、最大误差"]
    D --> E
    D --> F["构造损失 → backward → 梯度热力图与有限差分"]
    A --> G["已知仿射幅值与高斯模糊"]
    G --> H["旧跨度归一化：保留失败结果"]
    G --> I["固定校准与带限映射：同批重新验收"]
    I --> D
    J["碎片＋孔洞错误场"] --> K["global / local / pixel / joint"]
    K --> L["240 步梯度更新"]
    L --> M["0.5 阈值评估：误像素、β₀、β₁"]
```

基础数据本身为单通道二值图，不需要从 RGB 推断标签。数组转为算子输入的对应关系为：

```python
# masks: NumPy 数组，形状 (180,96,96)，元素为 0/1。
prob = torch.from_numpy(masks).to(torch.float64)[:, None, :, :]
prob = prob.detach().clone().requires_grad_(True)  # (180,1,96,96)
pred_chi = Euler2D("min")(prob)                    # (180,)
# 只有离散评估支路使用 skimage；反向支路始终留在 PyTorch。
```

六类各 30 张，图像尺寸 96×96：圆、椭圆、月牙、哑铃、多孔目标、分离目标。栅格化可能形成额外碎片，真值始终由离散库计算，不手工指定 χ。

当前生成器对不同图形采用不同参数：例如圆的半径、椭圆的长短轴、哑铃桥宽以及多孔目标的孔数和孔半径变化；月牙使用固定切除比例，不能说已单独扫描全部凹陷深度。

180 张真值分布如下：

|χ|−4|−3|−2|−1|0|1|2|3|4|5|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|样本数|5|4|7|3|11|106|22|8|7|7|

真值并不平衡，χ=1 占多数；相关系数需要和绝对误差同时解释。

## 5. 三项硬性门禁及结果

### 5.1 零可学习参数

```python
op = Euler2D("min")  # product 同样检查
assert sum(p.numel() for p in op.parameters()) == 0
```

两版参数量均为 0。`mode`、图像尺寸、模糊强度等实验设置属于固定选择或超参数，不是可学习参数。

### 5.2 至少 100 组合成图形的保真度

取相同 180 张原始二值图，分别输入两版算子，与离散 χ 比较。计算 Spearman 时使用未四舍五入的输出，不删样本。

|指标|min|product|门禁|
|---|---:|---:|---|
|样本数|180|180|≥100|
|float64 Spearman ρ|1.000000|1.000000|\|ρ\|>0.95|
|float32 Spearman ρ|1.000000|1.000000|\|ρ\|>0.95|
|MAE|0|0|额外记录|
|最大绝对误差|0|0|额外记录|
|结论|通过|通过|限本次二值集合|

额外 100 张随机二值图的 min 最大绝对误差同样为 0。60 张随机概率图的 min 输出与独立水平集积分比较，最大误差约 \(7.99\times10^{-15}\)，支持积分恒等式的数值实现正确。

### 5.3 反向传播与梯度方向

```python
prob = batch.detach().clone().requires_grad_(True)
loss = op(prob).sum()
loss.backward()
assert prob.grad is not None
assert torch.isfinite(prob.grad).all()
```

float32 和 float64 分别检查了全部 180 张二值图、同批模糊软输入、全零/全一/常量 0.5/棋盘格，以及跨越跨度归一化分支的梯度。所有记录均通过有限性检查。

方向检查采用

$$
P=\begin{bmatrix}0.9&0.2\\0.3&0.8\end{bmatrix},
\qquad L=\tfrac12(\widetilde\chi(P)-1)^2.
$$

min 得到

$$
\widetilde\chi_{\min}(P)=1.4,\qquad
\frac{\partial L}{\partial P}
=\begin{bmatrix}0.4&0\\-0.4&0.4\end{bmatrix}.
$$

梯度下降增加左下角 0.3 的连接通道，同时也可能降低两个高峰。这个局部例子解释了梯度方向，不能推广成“所有凹陷或桥都自动朝正确方向修复”。

![两版损失梯度及下降方向热力图](unit_gate_validation/gate3_direction_comparison.png)

|方向检查|min|product|
|---|---:|---:|
|自动微分与中心有限差分的最大误差|1.203×10⁻¹⁰|1.005×10⁻¹⁰|
|更新前损失|0.080000000|0.077303120|
|步长 0.01 更新后损失|0.075272000|0.075541149|

两版损失均下降。更大软图的梯度图如下；局部稀疏梯度属于该构造的实际行为，不自动等于数值异常。

![较大软图的梯度及更新](figures/09_gradient_direction.png)

三项门禁详细结果见 [独立验收报告](unit_gate_validation/验收报告.md) 和 [原始 JSON](unit_gate_validation/gate_results.json)。

## 6. 反面案例一：模糊软输入导致秩相关下降

### 6.1 构造与对照

本例对应必交项中的“秩相关骤降”。对照组为通过二值门禁的原始 180 张图；实验组只改变输入退化与预处理，真值不变。触发判断为同批软输入的 |ρ|<0.95，而不是要求程序报错或产生 NaN。

保留上述 180 张原始二值真值，对每张图进行

$$
P=0.02+0.9\,G_{\sigma=0.5}*Y,\qquad
Q=\frac{P-\min P}{\max P-\min P}.
$$

高斯边界设为 `constant`、外部值为 0；近常值输入按 `span_normalize` 的规则处理。使用软图 Q 计算算子输出，对照仍为原始二值图 Y 的整数 χ。此处检验的是“模糊后是否保持原始拓扑测量”，而不是重新定义真值来保证通过。

### 6.2 实测失效

|输入条件|min ρ|product ρ|min MAE|product MAE|
|---|---:|---:|---:|---:|
|原始二值图|1.000000|1.000000|0|0|
|同批图形模糊后并跨度归一化|0.890019|0.774314|0.054281|1.842132|

两版均跌破 0.95。下面的图由 `per_sample_180.csv` 重绘，不使用追加平衡样本替换该失败集合。

![同批图形从二值输入到模糊软输入的相关下降](report_figures/01_mixed_soft_failure.png)

### 6.3 失效根因

min 精确计算当前软图的水平集欧拉积分，不保证等于模糊前 Y 的整数 χ。即使某个阈值的二值图正确，其余阈值的结构变化也会改变积分。大量并列整数真值及浮点微差也使 Spearman 对小扰动敏感，因此不能把相关下降全部归因于几何损坏。product 则受到独立占据假设的影响，灰色区域可能贡献大量随机微结构。

跨度归一化已经包含在这次失败测试中，重复归一化不能算作修复。另有追加的平衡软输入集得到 min ρ≈0.995551，但它使用不同样本，不能替代这里失败的 180 张数据。

### 6.4 实施修复：固定校准＋带限积分

本例的已知生成模型为 \(P=a+bG_{0.5}*Y\)，其中 \(a=0.02,b=0.9\)。背景与幅值来自生成元数据，不由测试标签估计。先恢复校准场，再固定阈值带：

$$
R=\frac{P-a}{b},\qquad
Q=T_{\alpha,\beta}(R)
=\operatorname{clip}\left(\frac{R-\alpha}{\beta-\alpha},0,1\right),
\quad \alpha=0.4,\ \beta=0.6.
$$

为什么这个区间有效？σ=0.5、truncate=4 的二维非负高斯核中心权重为

$$
k_0=0.6186935068229404.
$$

对任意二值图 Y，零边界卷积满足

$$
Y_i=1\Rightarrow R_i\ge k_0>0.6,\qquad
Y_i=0\Rightarrow R_i\le1-k_0<0.4.
$$

第一式来自当前前景像素自身的贡献；第二式来自其余所有核权重之和的上界。于是前景在带限映射后为 1，背景为 0，即 **Q 逐像素等于 Y**。这是固定区间的充分条件，不是逐图试出一个最有利的阈值。对这批 σ=0.5 数据不需要逆滤波。

对 min 版，令 \(s\in(0,1)\)，有

$$
\{Q\ge s\}=\{R\ge\alpha+(\beta-\alpha)s\},
$$

代换积分变量得到

$$
\boxed{
\widetilde\chi_{\min}(Q)
=\frac1{\beta-\alpha}\int_\alpha^\beta
\chi(\{R\ge t\})\,dt.
}
$$

这里改变了测量的阈值范围，不能称为原始全区间 min 在模糊下自动保持不变。product 版也使用相同 Q，但它的软输入语义仍为独立占据期望；上面的水平集恒等式属于 min 版。在本条件下 Q 已精确二值化，两版因此都恢复原离散 χ。

源码中的核心步骤如下：

```python
def filtered_field(prob, background=0.02, amplitude=0.9):
    calibrated = (prob - background) / amplitude
    return ((calibrated - 0.4) / 0.2).clamp(0, 1)

from repaired_euler_operator import BandLimitedEuler2D

op = BandLimitedEuler2D(
    background=0.02, amplitude=0.9,
    lower=0.4, upper=0.6, mode="min",  # product 同样验收
)
assert sum(p.numel() for p in op.parameters()) == 0
repaired_chi = op(raw_probability)   # forward 无 target 参数
```

这是显式分段线性映射，没有对 χ 输出四舍五入，也没有使用直通估计器 STE。原始 `euler_operator.py` 保持不变，修复封装另存于 `repaired_euler_operator.py`。

### 6.5 同 180 张重新验收

按原 seed=42、相同顺序重新生成数据，与旧 CSV 的真值及旧预测逐项核对后，再计算新方案。旧方案输入为跨度归一化软图，新方案对原始软图采用已知 a/b 校准和带限映射；没有删除样本，也没有换成另一批平衡数据。

|核|修复前ρ|修复后ρ|修复前MAE|修复后MAE|修复后最大误差|
|---|---:|---:|---:|---:|---:|
|min|0.890019|1.000000|0.054281|0|0|
|product|0.774314|1.000000|1.842132|0|0|

![同180张图的修复验收](counterexample_solutions/01_same_180_repaired.png)

两版修复封装的可学习参数量均为 0，输入梯度均有限。另对同 180 张原始软图加入标准差 0.001 的固定随机噪声，不做逆滤波，带限方案仍逐像素恢复且 ρ=1。这是一次指定强度的压力测试，不能推广为任意噪声保证。

逐样本证据保存在 [same_180_before_after.csv](counterexample_solutions/same_180_before_after.csv)，原图、软图和恢复场保存在 [same_180_fields.npz](counterexample_solutions/same_180_fields.npz)。

### 6.6 修复后的梯度方向及限制

带限映射在 \((\alpha,\beta)\) 内的导数为 \(1/(\beta-\alpha)=5\)，在区间外为 0；端点按框架约定处理。正确恢复的 Q 处于稳定平台，测得梯度为 0，此时误差也为 0。若错误像素已经落在高置信平台，拓扑分支同样可能无法纠正，因此不能将它单独作为网络训练的通用损失。

为检查过渡区内的真实导数，另取已校准概率场

$$
R=\begin{bmatrix}0.90&0.44\\0.49&0.85\end{bmatrix},
\qquad L=\tfrac12(\widetilde\chi(T_{0.4,0.6}(R))-1)^2.
$$

此处使用 `BandLimitedEuler2D(background=0, amplitude=1)`，直接验证带限映射及欧拉层。min 的损失梯度为

$$
\frac{\partial L}{\partial R}
=\begin{bmatrix}0&0\\-2.75&0\end{bmatrix},
$$

下降方向提高左下连接通道。用步长 0.02 检查：

|指标|min|product|
|---|---:|---:|
|中心有限差分最大误差|1.152×10⁻¹⁰|9.372×10⁻¹¹|
|更新前损失|0.151250|0.096800|
|更新后损失|0.0378125|0.0322443|

![修复算子的错误过渡场梯度与下降方向](counterexample_solutions/03_repaired_operator_gradient.png)

本节完成了明确幅值和 σ=0.5 条件下的测量保真度修复。核更宽时，中心权重分离证明可能不成立；未知网络概率的背景、幅值也不能直接设为这里的合成参数。更强模糊的 1 px 窄桥修复及受噪失败在第 8 节完整给出。

**本人分析栏：**请本人理解后独立填写根因和修复办法；与第二例合计控制在 200 字以内。  
统一在第 11 节填写；不直接粘贴上面的辅助说明。

## 7. 反面案例二：碎片与孔洞抵消，使监督梯度为零

### 7.1 构造

本例对应必交项中的“梯度消失”，准确地说是**结构仍错误时，全局欧拉平方损失梯度为零**。不是浮点下溢，也不是宣称算子的雅可比全部为零；链式法则中的全局残差为零，已足以使此损失无法提供纠错信号。

真值为 64×64 图像中的 32×32 实心正方形。在预测中挖去内部 3×3 小孔，并在背景添加一个独立 3×3 碎片：

```python
import numpy as np
import torch
from euler_operator import euler_characteristic_2d

target = np.zeros((64, 64), dtype=np.float64)
target[16:48, 16:48] = 1
pred = target.copy()
pred[25:28, 25:28] = 0  # 新增一个孔
pred[3:6, 3:6] = 1      # 新增一个孤立分量

y = torch.from_numpy(target)[None, None]
p = torch.from_numpy(pred)[None, None].requires_grad_(True)
loss = 0.5 * (
    euler_characteristic_2d(p) - euler_characteristic_2d(y)
).square().sum()
loss.backward()
```

### 7.2 实测失效与可视化

|对象|β₀|β₁|χ|
|---|---:|---:|---:|
|真值|1|0|1|
|错误预测|2|1|1|

![错误结构、零梯度热力图与局部诊断](figures/11_cancellation.png)

|指标|实测数值|
|---|---:|
|全局欧拉损失|0|
|损失梯度最大绝对值|0|
|Dice|0.9912109375|
|真值／预测面积|1024／1024|
|网格 L1 周长|128／152|
|16×16 窗口 χ 差的绝对值之和|2|

本例是全局欧拉监督失去修复信号，不是欧拉公式算错，也不是数值溢出。

### 7.3 失效根因

新增碎片使 β₀ 增加 1，新增孔使 β₁ 增加 1，二者在 χ=β₀−β₁ 中抵消。平方损失满足

$$
\frac{\partial L_\chi}{\partial P}
=(\widetilde\chi(P)-\chi(Y))
\frac{\partial\widetilde\chi(P)}{\partial P}=0.
$$

当前构造中，16×16 局部窗能分开检测两处错误，窗口 χ 差的绝对值之和为 2；周长也检测到额外边界。面积不变，因此单独补面积监督仍会漏检。局部窗只能减少远距离抵消，窗口内部仍可能抵消；本例没有证明“局部欧拉＋面积＋周长”足以唯一确定拓扑。

### 7.4 实施修复：局部窗口＋像素监督

用固定坐标的 16×16 窗口分别比较 χ，避免先在全图中相减，使远处错误相互抵消。同时加入像素监督，明确指出应删除碎片、填充孔洞的位置。完整优化使用平方损失：

$$
L_{\mathrm{pixel}}=\tfrac12\sum_i(P_i-Y_i)^2,\qquad
L_{\mathrm{local}}=\tfrac12\sum_w
(\widetilde\chi_{\min}(P_w)-\chi(Y_w))^2,
$$

$$
\boxed{L_{\mathrm{joint}}=L_{\mathrm{pixel}}+0.1L_{\mathrm{local}}.}
$$

初始局部 χ 差的绝对值之和是 2；本节平方定义的 \(L_{\mathrm{local}}\) 初值是 1，两者不是同一个指标。早期单步诊断使用绝对值局部损失，只有恢复非零梯度的证据；本节统一采用最终 240 步平方损失实验作为完成验收依据。

两输入的窗口坐标、大小和边界约定保持一致：

```python
def windows(prob, size=16):
    b, c, h, w = prob.shape
    if h % size or w % size:
        raise ValueError("图像大小应能被窗口整除")
    return (
        prob.reshape(b, c, h//size, size, w//size, size)
        .permute(0, 2, 4, 1, 3, 5)
        .reshape(-1, c, size, size)
    )

def local_squared(prob, target):
    cp = euler_characteristic_2d(windows(prob, 16), "min")
    cy = euler_characteristic_2d(windows(target, 16), "min")
    return 0.5 * (cp-cy).square().sum()

# initial_probability 就是第7.1节的原始错误预测；target 为 y。
p = initial_probability.clone().requires_grad_(True)
for _ in range(240):
    p.grad = None
    pixel = 0.5 * (p-target).square().sum()
    loss = pixel + 0.1 * local_squared(p, target)
    loss.backward()
    assert torch.isfinite(p.grad).all()
    with torch.no_grad():
        p.sub_(0.1*p.grad).clamp_(0, 1)
```

采用真实自动微分、步长 0.1，做 240 次投影梯度更新：

$$
P^{(k+1)}=\operatorname{clip}
\left(P^{(k)}-0.1\nabla_P L_{\mathrm{joint}},0,1\right).
$$

没有将预测直接赋值为真值；Y 只进入监督损失。优化变量为合成概率场 P，欧拉算子本身仍然零可学习参数。权重 0.1 与求和定义相配，不能直接当作其他分辨率、批量或网络训练的通用最优值。

```mermaid
flowchart LR
    P["初始错误概率场 P"] --> C["每窗 min 欧拉数"]
    Y["固定真值 Y"] --> T["每窗离散目标 χ"]
    C --> L["局部平方差 × 0.1"]
    T --> L
    P --> S["逐像素平方差"]
    Y --> S
    L --> J["联合损失"]
    S --> J
    J --> G["自动微分：对 P 的梯度"]
    G --> U["P 减去 0.1×梯度并限制到 0–1"]
    U --> P
```

### 7.5 修复结果与完整收敛

|指标|原始错误预测|联合优化 240 步后|
|---|---:|---:|
|阈值 0.5 下误像素|18|0|
|β₀|2|1|
|β₁|1|0|
|χ|1|1|
|最大概率误差|1|1.046119×10⁻¹¹|
|联合损失|9.1|9.668811×10⁻²²|
|各步梯度有限|—|是|

首次记录到二值 0 误像素的步数是 10；曲线每 5 步记录一次，不能据此断言实际首次过阈值恰好发生于第 10 步。继续运行至 240 步后，概率本身也接近目标。修复前后的二值 χ 均为 1，因此单看全局 χ 无法判断修复是否完成，必须查看误像素、β₀、β₁ 和图像。

![第二例完整修复前后](counterexample_solutions/04_cancellation_repaired.png)

### 7.6 四分支消融：什么真正解决了当前问题

四个分支使用相同初值、相同 240 步与步长 0.1。局部单独分支与联合分支中的局部项均乘以 0.1；global 为全局 χ 平方损失。

|监督|最终误像素|最大概率误差|β₀|β₁|是否修复二值图|
|---|---:|---:|---:|---:|---|
|仅全局 χ|18|1.000000|2|1|否|
|仅局部 χ|18|0.998916|2|1|否|
|仅像素|0|1.042803×10⁻¹¹|1|0|是|
|像素＋局部 χ|0|1.046119×10⁻¹¹|1|0|是|

![同初值的持续优化及消融](counterexample_solutions/05_optimization_convergence.png)

局部单独分支的 \(L_{\mathrm{local}}\) 已降至 \(6.826\times10^{-26}\)，二值错误仍为 18，表明软积分匹配不保证阈值 0.5 下结构正确。窗口化减少了远距离抵消，但没有让局部 χ 唯一确定几何形状；错误位于同一窗口时也可能继续抵消。

像素损失的梯度为 \(P-Y\)，直接给出错误位置的增减方向，是本例完成修复的充分监督。像素单独分支也能修好，因此不能把联合方案的成功全归于欧拉项，也不能宣称本例证明加入欧拉项优于像素监督。这里证明的是全局 χ 监督不够，以及明确的空间监督能解决当前反例。

本实验属于有监督概率场优化，没有训练新网络，也不是无需标签的推理后处理。详细记录见 [solution_results.json](counterexample_solutions/solution_results.json) 和 [optimization_history.csv](counterexample_solutions/optimization_history.csv)。早期单步结果仍保存在 [repair_results.json](counterexample_repairs/repair_results.json)，不替代完整优化结论。

**本人分析栏：**请本人独立填写；与第一例合计控制在 200 字以内。  
统一在第 11 节填写；不直接粘贴上面的辅助说明。

## 8. 高斯模糊与 1–2 px 双孔隔带压力测试

### 8.1 高斯平滑：积分稳定不等于固定整数

为检验挑战 C 要求的高斯模糊平滑稳定性，改变圆盘模糊 σ，并比较 product、min、独立水平集积分及阈值 0.5 下的离散 χ。完整扫描见 [03_disk_blur.csv](tables/03_disk_blur.csv)。

![高斯模糊下的两版算子及独立积分](figures/05_gaussian_blur.png)

|σ|概率峰值|product|min|独立积分|阈值 0.5 的 χ|
|---|---:|---:|---:|---:|---:|
|0|1|1|1|1|1|
|0.5|1|1.478811|约 1|1|1|
|3|0.748113|20.584307|0.748113|0.748113|1|

本圆盘扫描中，非空水平集的 χ 保持为 1，而高于峰值的水平集为空，因此 min 积分等于峰值。σ=3 时峰值已不足 1，min 输出约 0.748113 是其定义的正确结果；阈值 0.5 下 χ=1 与积分非整数可以同时成立。min 与独立积分在扫描中的最大差约为 \(2.93\times10^{-14}\)。

product 在灰色边缘计入独立占据的随机细碎结构，输出可显著升高。一个直观对照是 16×16 常量 0.5 场：min=0.5，product=22.0625。两版的差别来自测量语义，不能把 product 偏离原整数一概称为实现错误。

### 8.2 跨度归一化能解决什么

若几何不变，仅发生 \(P=a+bY,b>0\) 的仿射幅值变化，并且图内同时存在前景和背景，跨度归一化可以恢复 Y。纯幅值测试中，4 px 隔带、σ=0、幅值 0.4 时，min 从 −0.4 恢复为目标 −1。

更一般地，记 \(m=\min P,M=\max P,M>m\)，则

$$
\widetilde\chi_{\min}\left(\frac{P-m}{M-m}\right)
=\frac1{M-m}\int_m^M\chi(\{P\ge t\})\,dt.
$$

它重新分配有效阈值跨度，不能保证恢复每个阈值中的几何结构。原实现 `span_normalize` 用 `eps=1e-12` 避免近常值跨度除零，并将近常值输入归零；因此全一常值图也会归零，归一化封装不继承原始算子的全部二值保真性质。

### 8.3 窄桥退化：归一化及简单窗口仍然失败

另扫描桥宽、模糊 σ 和幅值，共 312 组，包括两孔间只剩 1–2 px 前景隔带的退化情形。图中“桥”是两孔之间的前景隔带；隔带断开后，两个背景孔会合并。

![双孔隔带退化及归一化效果](figures/07_bridge_failure.png)

代表性失败为隔带宽 1 px、σ=1、幅值 0.6：

|测量|结果|
|---|---:|
|原始目标 χ|−1|
|原始软 min|−0.239366|
|跨度归一化 min|−0.398943|
|固定水平窗口 [0.2,0.8] 的归一化积分|−0.331572|
|原始及归一化后在阈值 0.5 的 χ|0，两孔合并|

该结果说明，仅把概率峰值拉回 1，或任意选取一个阈值窗口，并不足以恢复窄桥。第 6 节 σ=0.5 的核中心权重证明不能直接推广到这里的 σ=1。

### 8.4 实施修复：已知核、无噪条件下先逆滤波

本合成样例没有降采样，保留了 float64 模糊值，并且核、边界和幅值都已知。将可分离高斯滤波写成固定矩阵：

$$
P=a+bK_hYK_w^{\mathsf T},\qquad
R=K_h^{-1}\frac{P-a}{b}K_w^{-\mathsf T}.
$$

使用与原 SciPy 完全相同的 `constant-zero` 边界、σ=1 和 `truncate=4` 构造 \(K_h,K_w\)，通过 `torch.linalg.solve` 得到固定逆矩阵，存为 buffer；随后对 R 使用同一个 [0.4,0.6] 带限映射。逆矩阵不是可学习参数，前向仍不接收 Y。

```python
from repaired_euler_operator import CalibratedEuler2D

# 本例输入尺寸固定为96×96。
op = CalibratedEuler2D(
    height=96, width=96, sigma=1.0,
    background=0.0, amplitude=0.6,
    lower=0.4, upper=0.6, mode="min",
)
assert sum(p.numel() for p in op.parameters()) == 0
latent = op.latent_field(raw_probability)
corrected_probability = op.filtered_field(raw_probability)
corrected_chi = op(raw_probability)
```

若逆滤波场与 Y 的逐像素误差小于 0.4，带限映射即可把它恢复成 Y。本样例的实际误差远小于该界：

|测量|结果|
|---|---:|
|原 raw min|−0.239366|
|原 span min|−0.398943|
|修复后 min|−1|
|修复后二值 β₀／β₁|1／2|
|修复后二值误像素|0|
|逆滤波场最大逐像素误差|1.132427×10⁻¹³|
|单轴条件数|69.145264|
|二维条件数估计 \(\kappa(K_h)\kappa(K_w)\)|约 4.781×10³|

![1px隔带经已知核逆滤波后的逐像素恢复](counterexample_solutions/02_narrow_bridge_repaired.png)

这里恢复的是一个已知、可逆、无噪线性模糊。不能把阈值图中桥的消失等同于所有软图信息都已不可逆丢失；同样，也不能据此保证未知降采样或未知退化可恢复。

### 8.5 噪声压力：逆滤波修复的明确边界

病态逆变换会放大高频噪声。对同一窄桥加入固定种子的噪声，结果如下：

|输入噪声标准差|修复后二值误像素|β₀|β₁|
|---|---:|---:|---:|
|0|0|1|2|
|0.001|2535|1992|19|
|0.005|4144|3412|1|
|0.01|4354|3580|0|

标准差 0.001 时就已失败。因此，本节只能结论为“已知核、无噪窄桥修复通过”；不能声称低噪稳健。第 6 节主 180 张采用 σ=0.5 带限方案，不做逆滤波，其单次噪声测试结果不能移用于本节 σ=1 逆滤波。

未知核、受噪或真正丢失信息的退化仍需额外先验或正则化；本报告没有将这些扩展标为已解决。带噪数据保存在 [known_blur_noise_stress.csv](counterexample_solutions/known_blur_noise_stress.csv)。

## 9. 结论与提交状态

本实验完成了挑战 C 两版零参数算子及数学解释。在当前 180 张二值合成集合上，两版均通过三项硬性门禁。min 的水平集积分恒等式得到独立数值验证，但并不保证模糊后仍维持原始整数拓扑。两例主要反面实验分别展示软输入秩相关下降和全局损失抵消导致的零梯度，窄桥扫描展示归一化的作用边界。

已实际解决当前两个受控反例：第一例在明确校准和核权重分离条件下恢复同 180 张保真度；第二例在像素与局部监督下完整消除原 18 个错误像素，像素单独分支也成功。窄桥无噪逆滤波恢复了双孔，但噪声标准差 0.001 时再次失败。可微性、二值门禁、特定条件下的修复和泛化能力应分别判断。

|实验对象|原始失效|已验证修复|成立条件／限制|
|---|---|---|---|
|同 180 张模糊图|ρ 低于 0.95|两版 ρ=1，MAE=0|已知 a/b；σ=0.5；固定带限映射|
|碎片＋孔洞|全局损失及梯度为 0|联合及像素分支均 0 误像素|有真值的概率场优化；未证明欧拉优于像素|
|1 px、σ=1 双孔隔带|χ 从 −1 漂移；阈值图双孔合并|χ=−1，逐像素恢复|已知核、边界、幅值且无噪；加噪失败|

|提交内容|当前状态|
|---|---|
|正常算子与可运行门禁脚本|已保存|
|至少 100 组保真度记录|180 张逐样本 CSV 已保存|
|梯度方向热力图|已保存|
|两例失效的定量结果及图像|已保存，并于 12 月 5 日复验；程序图可供本人运行截图时展示|
|修复方法及运行至完成的证据|已整合入第 6–8 节，包括同批重验、梯度、240 步消融及噪声失败|
|本人亲手构造／操作记录及截图|待补；现有智能体运行记录与导出图不替代本人证据|
|本人 200 字以内的失败分析|待本人填写|

“修复实验技术通过”和“全部考核材料提交完毕”是两个状态。当前前者在限定条件下有证据，后者尚未完成。修复后的正确平台零梯度也不能拿来替代第二例的错误状态零梯度证据。

## 10. 文件索引与复现命令

本地目录：`D:\codex_temp\2026-11-27\gen\outputs\euler_c_math\`。

|文件|用途|
|---|---|
|[euler_operator.py](euler_operator.py)|两版欧拉算子、跨度归一化|
|[validate_unit_gates.py](validate_unit_gates.py)|三项门禁、梯度方向与有限差分|
|[run_experiments.py](run_experiments.py)|数学图解、模糊、窄桥、抵消等实验|
|[gate_results.json](unit_gate_validation/gate_results.json)|完整门禁结果|
|[per_sample_180.csv](unit_gate_validation/per_sample_180.csv)|六类图形的逐样本二值／软输入结果|
|[results.json](results.json)|环境及数学、梯度、边界实验汇总|
|[03_disk_blur.csv](tables/03_disk_blur.csv)|圆盘高斯模糊扫描及独立积分对照|
|[05_bridge_scan_312.csv](tables/05_bridge_scan_312.csv)|窄桥扫描逐组结果|
|[build_basic_report_figures.py](build_basic_report_figures.py)|从现有 CSV 重绘软输入失效图|
|[verify_counterexample_repairs.py](verify_counterexample_repairs.py)|复核幅值修复边界、局部及联合监督的梯度|
|[repaired_euler_operator.py](repaired_euler_operator.py)|零参数带限积分及已知核逆滤波|
|[solve_counterexamples.py](solve_counterexamples.py)|两例完整修复、180张验收及消融|
|[reproduce_required_counterexamples.py](reproduce_required_counterexamples.py)|12 月 5 日新增：只复验两例必交失败及受控修复，保留旧结果|
|[audit_results.json](required_counterexamples/audit_results.json)|本次失败复验、同批哈希、修复对照及本人材料待补状态|
|[agent_rerun_log.txt](required_counterexamples/agent_rerun_log.txt)|智能体辅助复验日志，不是本人操作凭证|
|[solution_results.json](counterexample_solutions/solution_results.json)|最终修复的权威数值与适用条件|
|[same_180_before_after.csv](counterexample_solutions/same_180_before_after.csv)|同 180 张修复前后逐项对照|
|[optimization_history.csv](counterexample_solutions/optimization_history.csv)|四分支各 240 步的记录|
|[known_blur_noise_stress.csv](counterexample_solutions/known_blur_noise_stress.csv)|已知核逆滤波的受噪失败|
|[solution_manifest.json](counterexample_solutions/solution_manifest.json)|修复源码、报告及产物的字节数与 SHA256|
|[反例修复完成报告](counterexample_solutions/反例修复完成报告.md)|修复结果、数值、前提及噪声失败|
|[README_数学推导与实验.md](README_数学推导与实验.md)|更完整的数学学习材料|

在与记录相容、已安装 PyTorch/NumPy/SciPy/scikit-image/Matplotlib 的环境中，执行：

```powershell
Set-Location 'D:\codex_temp\2026-11-27\gen\outputs\euler_c_math'

# 重跑完整基础实验；会更新 results.json、tables/ 与 figures/
& 'D:\python\python.exe' -X utf8 run_experiments.py

# 独立复验三项门禁；会更新 unit_gate_validation/
& 'D:\python\python.exe' -X utf8 validate_unit_gates.py

# 只用现有逐样本数据重绘报告图，不重跑算子实验
& 'D:\python\python.exe' -X utf8 build_basic_report_figures.py

# 可选：复核早期单步诊断；不替代下面的完整求解
& 'D:\python\python.exe' -X utf8 verify_counterexample_repairs.py

# 执行两例完整修复与对照验收，不训练神经网络
& 'D:\python\python.exe' -X utf8 solve_counterexamples.py

# 只复验本报告选定的两例；另存输出，不覆盖旧失败和修复结果
& 'D:\python\python.exe' -X utf8 reproduce_required_counterexamples.py
```

原始门禁、相关和窄桥扫描来自 2026 年 12 月 1 日；12 月 4 日完成重绘、单步诊断、完整修复及报告整合。12 月 5 日新增两例定向复验，重新计算同批图的相关及四分支概率场优化，没有训练神经网络，也没有重新扫描全部窄桥条件。早期诊断保存在 `counterexample_repairs/`，完整求解保存在 `counterexample_solutions/`，本次定向复验保存在 `required_counterexamples/`。重跑各命令会更新其对应输出，需要保留本人首次操作证据时应先复制相关目录。

正文图片、代码和结果使用相对链接，与本报告所在目录一起保存即可保持引用。个人云端工作区对应目录为 `my_files/monuseg_euler_20261201/euler_c_math/`。本报告已经包含独立修复报告的核心原理、实现、数值、消融和边界条件，无需跳转另一份报告才能阅读完整实验。

## 11. 本人操作截图与限字分析填写页

以下为提交前补齐位置，不含智能体代写的“本人分析”。前面较长的数学与技术解释是辅助材料，不计作本人短分析的完成证据。

### 11.1 本人操作记录

请本人实际完成输入构造并运行；至少能讲清第一例为何选择该模糊设置、第二例孔和碎片的坐标如何产生抵消。若亲自改变参数，应记录新配置和实际输出，不照抄本报告的旧数值。

|项目|反例 1|反例 2|
|---|---|---|
|本人运行日期与环境|__________|__________|
|本人设置的退化／几何参数|__________|__________|
|本人观察到的失败数值|__________|__________|
|本人运行的修复及实际结果|__________|__________|
|本人运行终端＋结果图截图文件名|__________|__________|

建议截图中同时能看到命令或代码中的关键参数、实际输出和结果图；失败截图必须保留失败条件及数值，不能只交修复成功图。截图由本人真实运行后保存，并在表中填写文件名。本次没有生成或冒充本人桌面截图。

### 11.2 本人根因与修复说明

为避免字数口径争议，沿用本报告较严格的安排：两例合计控制在 200 字以内，建议每例不超过 100 字。这是本报告的提交建议，不声称原文明确要求“每例 100 字”。填写后用自己的语言检查以下内容是否都有回应。

反例 1 自查：主动改变了什么？ρ 为什么低于门禁，是否等于公式错误？固定带限修复依赖哪些已知条件？

**本人填写：**  
`【空白：由本人独立撰写；不粘贴智能体辅助说明】`

反例 2 自查：为什么图像有错误而损失和梯度为零？修复由哪项监督提供位置方向？局部欧拉单独是否修好？

**本人填写：**  
`【空白：由本人独立撰写；不粘贴智能体辅助说明】`

两例本人说明合计字数：__________。本人确认已实际操作、核对截图和输出，并能脱离辅助解释代码：__________。
