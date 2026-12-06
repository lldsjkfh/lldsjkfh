# 学习笔记

算法刷题、论文精读，以及 Linux / 深度学习方向的学习笔记。

## 目录

- [刷题](./刷题/) — 刷题手册与专题复习页
  - [滑动窗口18题复习手册](./刷题/滑动窗口18题复习手册.html) — LeetCode 滑动窗口题单 18 题（定长 8 + 不定长 10），含原理讲解、动画演示、C++ 代码、复杂度与易错点，支持搜索 / 笔记 / 进度标记
  - [二分9题复习手册](./刷题/二分9题复习手册.md) — LeetCode 二分题单 9 题（基础 5 + 进阶 4），统一 `for + while` 骨架，C++ 代码全部编译通过、27 个用例校验
- [论文精读](./论文精读/) — 论文精读笔记，按论文一篇一个文件整理
  - [LLMs Get Lost In Multi-Turn Conversation（ICLR 2026）](./论文精读/LLMs-Get-Lost-in-Multi-Turn-Conversation_ICLR2026.md) — 多轮对话为何让模型掉 39 分：分片模拟实验、能力/可靠性解耦、四类失效模式与机制链
  - [CycleNet（NeurIPS 2024）](./论文精读/CycleNet-NeurIPS2024/README.md) — 用显式周期建模做长时序预测，**含完整精度复现**：8 数据集 × 4 预测长度 8/8 对齐论文（最大偏差 0.20%），13 组消融与图表
  - [Sherman（SIGMOD 2022）](./论文精读/Sherman-SIGMOD2022/README.md) — 内存解耦架构下的写优化 B+ 树索引：命令合并、网卡片上锁、无序叶子 + 两级版本，倾斜写吞吐 24.7×
  - [BatchNorm（ICML 2015）](./论文精读/BatchNorm-ICML2015/README.md) — 三行公式钉住每层输入的均值与尺度；2.3× 是干净的、14.8× 是打包的，「消除 ICS」的解释已被 Santurkar 2018 推翻
  - [clDice（CVPR 2021）](./论文精读/clDice-CVPR2021/README.md) — 拓扑保持的分割损失：可微软骨架 + 中心线 Dice，零可学参数可反传；含 DRIVE 数据集完整复现（clDice +2.36 pp，Dice 不变）
  - [Chung 2014（NIPS Workshop）](./论文精读/RNN-LSTM-GRU-Chung2014/README.md) — GRU/LSTM 到底比 tanh-RNN 强在哪：参数量拉平后比较三种单元，**含 JSB/Nottingham 方法级复现**（JSB 8.5594 vs 原文 8.54），并核对出原仓库与论文表 1 的四处不一致
- [Linux](./Linux/) — 系统编程笔记（IPC、线程、进程控制）
  - [IPC 与线程](./Linux/IPC与线程.md) — 共享内存四步（shm_open → ftruncate → mmap → munmap）、消息队列的边界与优先级、pthread 的创建与三种终止方式
  - [线程同步与线程池](./Linux/线程同步与线程池.md) — 信号量 vs 条件变量、有名/无名信号量的区别、线程池的四件套与关闭策略（immediate / wait 四种组合）
  - [threadpool.c](./Linux/threadpool.c) — 单文件手写线程池（约 380 行），语义对齐 GLib `g_thread_pool_free`，`make` 可编译，自带四种关闭组合的 demo
  - [三种锁对比实验](./Linux/三种锁对比实验.md) — mutex / 自旋锁 / 原子自旋在 12 核上的实测：核内自旋快 1.96×，超核（48 线程）掉到 0.01×
  - [TCP 通信实验报告](./Linux/TCP通信实验报告.md) — 连接生命周期与 TIME_WAIT 实测、字节流无边界的两组证据、多线程 accept 的 fd 传参缺陷与修复
  - [UDP 通信实验报告](./Linux/UDP通信实验报告.md) — 数据报套接字的 socket/bind/recvfrom/sendto 流程与 TCP 的逐环节对照；实测保留消息边界（10/16/15 B），对端不存在时 sendto 成功而 TCP connect 直接 10061
- [深度学习](./深度学习/) — 从张量开始的实操笔记
  - [深度学习课程笔记](./深度学习/深度学习课程笔记.html) — 8 章完整课程笔记：张量入门、自动微分、线性回归、参数初始化与损失函数、优化器与正则化、ANN 与 CNN、RNN 文本生成（图片已内嵌，单文件可直接打开）
  - [PyTorch 张量基础](./深度学习/PyTorch张量基础.md) — 创建 / 运算 / 索引三件事，广播规则、维度消长与四个高频坑
  - [损失函数与优化器实验](./深度学习/损失函数与优化器实验.md) — 五种优化器同 lr 实测（SGD 300 轮 60%，RMSprop 12 轮达标）、手机价格分类加正则后 gap 从 5.0 压到 3.8 但精度只动 0.4 点
  - [CNN vs ResNet-18 骨干对比](./深度学习/CNN骨干对比_CNN_vs_ResNet.md) — CIFAR-10 同配方只换骨干：准确率 84.33% → 92.02%（+7.69 pp），参数反而少 2.53M；并说明「整体替换」不能把提升全归给残差连接
  - [可微欧拉算子与 MoNuSeg](./深度学习/可微欧拉算子与MoNuSeg.md) — 零参数可微欧拉算子：局部「顶点−边+面」公式、min/product 两种软扩展、180 张二值图 ρ=1 门禁；两个反例（软输入 ρ 掉到 0.89、碎片+孔洞使全局梯度为 0）与 MoNuSeg 上 χ MAE −24.54%
  - [RNN / LSTM / GRU 序列建模](./深度学习/RNN_LSTM_GRU_序列建模.md) — 三单元方程与同参数量协议；Adding（T=50/200/600，5 种子）门控 5/5 达标而 tanh-RNN 全停在常数基线，PTB 困惑度 GRU 111.5 < LSTM 115.2 < RNN 127.4

> 提示：`.html` 文件在 GitHub 上不会直接渲染，可下载后用浏览器打开，或开启 GitHub Pages 在线访问。
