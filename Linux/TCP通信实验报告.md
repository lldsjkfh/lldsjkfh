# Linux 应用层 TCP 网络通信实验报告

> 对应课程：《尚硅谷嵌入式技术之 Linux 应用层开发》第 5 章 **Socket 编程 → 传输层-基于 TCP 协议的程序**
> 实验日期：2026-11-27
> 实验环境：VMware 虚拟机 Ubuntu 24.04（内核 7.0.0-43-generic，gcc 13.3.0，2 vCPU），本机地址 `192.168.222.128`

---

## 一、实验目的

1. 把课程里"TCP 开发常用函数"一节涉及的 API（`socket`/`bind`/`listen`/`accept`/`connect`/`send`/`recv`/`shutdown`/`close`）以及字节序、地址转换函数**全部实际编译运行一遍**，确认每条结论在自己机器上成立。
2. 在课程例程基础上**自己设计 4 组可测量的实验**，用 `ss`、`strace` 等工具把"看不见的 TCP 状态机"变成可读的数据：
   - 连接的建立与释放（三次握手 / 四次挥手 / 半关闭）；
   - 主动关闭方与 `TIME_WAIT`、`SO_REUSEADDR`；
   - "TCP 是字节流、没有消息边界"（粘包）的量化证据；
   - 单连接 / 多线程 / 多进程三种服务端模型的并发能力差异。
3. 记录并解释运行课程代码时**真实遇到的坑**，给出定位过程和修正方案。

## 二、结论摘要（先给结论）

| # | 结论 | 证据来源 |
|---|---|---|
| 1 | 端口号必须转成网络字节序，`htons(0x001F)` 在小端机上得到 `0x1F00`，是**按字节翻转**而不是数值缩放 | 实验一 |
| 2 | `inet_pton` 转换后 `sin_addr.s_addr` 打印成 `0x6506A8C0`，是因为该 4 字节按**网络字节序（大端）**存放、而 `printf("%X")` 按主机字节序（小端）解释 | 实验一 |
| 3 | `connect()` 返回 0 时三次握手已由内核完成；`accept()` 只是从**已完成连接队列**里取一条，与握手无关 | 实验二 |
| 4 | 只关写方向（`shutdown(SHUT_WR)`）后，连接进入半关闭：主动方 `FIN-WAIT-2`、被动方 `CLOSE-WAIT`，此时**对端仍可继续发数据** | 实验二 |
| 5 | 谁**先发 FIN**，谁就承担 `TIME_WAIT`；本机实测 `TIME_WAIT` 持续 **61~65 秒**（内核固定 `TCP_TIMEWAIT_LEN = 2×MSL = 60s`） | 实验三 |
| 6 | 客户端绑定固定端口后立即重启会 `bind: Address already in use`；`SO_REUSEADDR` **只有在新旧套接字都设置时**才能在 Linux 上复用 `TIME_WAIT` 端口（本次实测） | 实验三 |
| 7 | TCP 不保证"一次 send 对应一次 recv"：100 次 `send` 可能被合并成 **1 次 `recv` 拿到 700 字节**；消息边界必须由应用层自己定义 | 实验四 |
| 8 | 课程例程 `send(fd, buf, 1024, 0)` 是**定长发送**，17 字节的消息会在链路上占 1024 字节，其余 1007 字节是 NUL | 实验二、四 |
| 9 | 课程多线程服务端把 `&client_fd` 传给线程，存在**栈变量复用**缺陷：5 个并发连接只处理了 2 条消息，还出现 `send: Bad file descriptor` 与重复的 fd 日志；改成按值传 fd 后 5/5 正常 | 实验五 |
| 10 | `listen` 的 backlog 让"客户端 connect 成功"与"服务端能服务"彻底解耦：单连接服务端下 5 个客户端**全部连接成功**，但监听队列里积压 4 条、4 个客户端永久阻塞 | 实验五 |

---

## 三、实验环境

| 项目 | 内容 |
|---|---|
| 宿主机 | Windows 11 |
| 虚拟机 | VMware Workstation 17 + Ubuntu 24.04 LTS |
| 内核 / 编译器 | `Linux 7.0.0-43-generic` / `gcc 13.3.0` |
| CPU / 内存 | AMD Ryzen 5 5600H，分配 2 vCPU |
| 网络 | NAT，`192.168.222.128/24`；客户端与服务端均在本机，链路走 `lo` 回环 |
| 关键参数 | `somaxconn=4096`，`tcp_fin_timeout=60`，`rmem_max=4194304` |
| 观测工具 | `ss`（替代 netstat）、`strace`、`timeout`、`stdbuf`、`xxd` |

**关于抓包**：课程用 Wireshark 观察 SYN/SYN-ACK/ACK。本次实验机上的 `sudo` 需要密码、且 Ubuntu 24.04 的 AppArmor 限制了非特权 user namespace（`unshare -Urn` 报 `写失败: /proc/self/uid_map: 不允许的操作`），因此**无法运行 tcpdump / Wireshark**。
替代方案：用 `ss -tan` / `ss -tano` 看内核维护的**连接状态机与定时器**，用 `ss -tin` 看 `cwnd / rtt / bytes_sent / bytes_acked`，用 `strace -e trace=network` 看**每次系统调用的字节数**。三者合起来同样能完整佐证握手、挥手与收发行为，报告中所有结论都有对应输出。

---

## 四、实验目录与程序清单

```
~/socket_lab
├── course/                       # 课程例程（仅做两处环境适配，见第九节）
│   ├── num_endianess_convert.c        # htons / ntohs
│   ├── inet_endian_convert.c          # inet_addr/aton/pton/ntoa/lnaof/netof/makeaddr
│   ├── single_conn_server.c           # 单连接服务端
│   ├── single_conn_client.c           # 单连接客户端（原样，绑定 192.168.10.150）
│   ├── single_conn_client_local.c     # 适配本机 IP 的客户端
│   ├── single_conn_client_reuse.c     # 加 setsockopt(SO_REUSEADDR) 的客户端
│   ├── multi_conn_threads_server.c    # 多线程服务端
│   ├── multi_conn_threads_client.c    # 多线程客户端
│   └── multi_conn_processes_server.c  # 多进程服务端
├── lab/                          # 自设计实验程序
│   ├── stream_server.c                # 逐次打印 recv 字节数/内容的观测服务端
│   ├── stream_client_fixed.c          # 按真实长度 send
│   ├── stream_client_pad.c            # 复刻课程 send(...,1024,...) 定长发送
│   ├── conn_probe_client.c            # 并发探针：连接→发一句→保持→关闭
│   └── multi_conn_threads_server_fixed.c  # 修正 fd 传参后的多线程服务端
├── run/                          # 5 个实验脚本 + 清理脚本
├── logs/                         # 全部原始日志与 strace 记录
└── Makefile
```

编译：`make`（`-Wall -Wextra -O0 -g`，链接 `-lpthread`），产出 14 个可执行文件到 `bin/`。

---

## 五、实验一：字节序与地址转换

### 5.1 运行结果

```text
$ ./bin/num_endianess_convert
将主机字节序的无符号整数: 0x1F 转换为网络字节序的结果为: 0x1F00
将网络字节序的无符号整数: 0x1F00 转换为主机字节序的结果为: 0x1F

$ ./bin/inet_endian_convert
192.168.6.101 的16进制表示为 0xC0 0xA8 0x6 0x65
inet_addr convert: 0x6506A8C0
inet_aton convert: 0x6506A8C0
inet_pton 后 server_addr.sin_addr 的16进制表示为 0x6506A8C0
通过inet_ntoa打印inet_pton转化后的地址: 192.168.6.101
local net section: 0x65
netword number section: 0xC0A806
inet_makeaddr: 0x6606A8C0
通过inet_ntoa打印inet_makeaddr拼接后的地址192.168.6.102

$ python3 -c "import sys;print(sys.byteorder)"
little
```

### 5.2 分析

- **`0x1F → 0x1F00`**：`htons` 把 16 位整数的高低字节对调。小端机内存里 `0x1F` 存为 `1F 00`，按大端读出来就是 `0x1F00`。这解释了为什么端口号**必须**转换：`htons(6666)` 实际发出的是 `0x0A1A`，接收方按大端解析才得到 6666。
- **`0xC0A80665` 与 `0x6506A8C0`**：IP 的 4 个字节按顺序是 `C0 A8 06 65`（网络字节序，大端）。`s_addr` 是一个 32 位整数，在 x86 上按小端存放 → 从低地址往高地址读出 `65 06 A8 C0`，于是 `printf("%X")` 显示 `0x6506A8C0`。**函数没错，是打印方式把字节序又转了一次**，这一点在抓包或打印调试时极易误判。
- **`inet_lnaof` = `0x65`、`inet_netof` = `0xC0A806`**：分别取的是主机号部分与网络号部分；`inet_makeaddr(net, 102)` 把主机号换成 102，得到 `192.168.6.102`，说明这两个函数就是简单的位拼接。
- **推荐 `inet_pton`**：`inet_addr("255.255.255.255")` 与错误返回值 `INADDR_NONE` 都是 `0xFFFFFFFF`，无法区分成功与失败，这是课程里"不推荐"的原因；`inet_pton` 用返回值 `1/0/-1` 区分三种情况。

---

## 六、实验二：单连接 TCP 的完整生命周期

### 6.1 实验设计

用 stdin 管道模拟课程里"按 Ctrl+D"的操作：`( printf '...'; sleep 1 ) | ./bin/single_conn_client_local`。客户端读到 EOF → `fgets` 返回 NULL → `shutdown(SHUT_WR)`，等价于交互时按 Ctrl+D。服务端同样用管道喂一行、2 秒后 EOF。

脚本在 4 个时刻抓取状态快照，并用 `strace` 记录客户端的全部网络系统调用。

### 6.2 关键时刻的状态快照

**① 服务端刚启动（只监听、无连接）**

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port
LISTEN 0      128          0.0.0.0:6666      0.0.0.0:*
```

`Send-Q = 128` 就是 `listen(sockfd, 128)` 的 backlog；`0.0.0.0` 说明绑定的是 `INADDR_ANY`。

**② 连接建立（`connect()` 返回后）**

```text
State  Recv-Q Send-Q   Local Address:Port     Peer Address:Port
LISTEN 0      128            0.0.0.0:6666          0.0.0.0:*
ESTAB  0      0      192.168.222.128:8888        127.0.0.1:6666
ESTAB  0      0            127.0.0.1:6666  192.168.222.128:8888
```

`ss -tin` 给出的内核细节：

```text
ESTAB 0 0 192.168.222.128:8888 127.0.0.1:6666
  cubic wscale:9,9 rto:201 rtt:0.044/0.021 mss:33536 cwnd:10
  bytes_sent:1024 bytes_acked:1025 bytes_received:1024
  segs_out:4 segs_in:3 data_segs_out:1 data_segs_in:1
```

- `wscale:9,9`、`cwnd:10` 说明**三次握手的 SYN 报文里已经协商了窗口缩放因子**——TCP 选项是在握手阶段交换的，握手完成这些参数才存在。
- `rtt:0.044/0.021`（毫秒级）是回环链路的往返时延，握手耗时被包含在 `connect()` 的返回时间里。
- `data_segs_out:1` 说明**只发了 1 个数据报文段，长度却是 1024 字节**——这就是课程 `send(fd, buf, 1024, 0)` 的定长行为。

**③ 客户端按下"Ctrl+D"（`shutdown(SHUT_WR)`）之后**

```text
State      Recv-Q Send-Q   Local Address:Port     Peer Address:Port
LISTEN     0      128            0.0.0.0:6666          0.0.0.0:*
FIN-WAIT-2 0      0      192.168.222.128:8888        127.0.0.1:6666
CLOSE-WAIT 0      0            127.0.0.1:6666  192.168.222.128:8888
```

**④ 客户端进程退出后**

```text
State     Recv-Q Send-Q   Local Address:Port     Peer Address:Port
TIME-WAIT 0      0      192.168.222.128:8888      127.0.0.1:6666
```

### 6.3 strace：用户态看到的收发细节

```text
socket(AF_INET, SOCK_STREAM, IPPROTO_IP) = 3
connect(3, {sin_port=htons(6666), sin_addr=inet_addr("127.0.0.1")}, 16) = 0
recvfrom(3, "HELLO-FROM-SERVER\n\0\0\0\0\0\0\0\0\0\0\0\0\0\0"..., 1024, 0, NULL, NULL) = 1024
sendto(3, "HELLO-FROM-CLIENT\n\0\0\0\0\0\0\0\0\0\0\0\0\0\0"..., 1024, 0, NULL, 0) = 1024
shutdown(3, SHUT_WR) = 0
recvfrom(3, "", 1024, 0, NULL, NULL) = 0
```

四个要点：

1. `connect() = 0` —— 返回即代表**三次握手完成**，SYN / SYN-ACK / ACK 全在内核里，用户态看不到。
2. `sendto(..., 1024, ...)` —— 代码写的是 `send(fd, write_buf, 1024, 0)`，**发出去的是 1024 字节**，`"HELLO-FROM-CLIENT\n"` 只有 17 字节，后面 1007 字节是缓冲区里的 NUL（课程代码用未清零的 `malloc`，实际是随机残留值，更糟）。
3. `recvfrom(...) = 1024` —— 接收端一次就拿到 1024 字节，`fputs` 遇到第一个 NUL 就停，所以终端只看到一行文本，**现象"正常"但链路上传了 60 倍无效数据**。
4. `shutdown(SHUT_WR)` 后对端 `recv` 返回 `0` —— 这就是"读到 0 表示对端关闭"的来源。

服务端 stdout（顺序即为四条挥手相关日志）：

```text
与客户端 from 192.168.222.128 at PORT 8888 文件描述符 4 建立连接
HELLO-FROM-CLIENT
客户端请求关闭连接......          ← 收到对端 FIN，recv 返回 0
接收到命令行的终止信号，不再写入，关闭连接......   ← 本端 stdin EOF，shutdown(SHUT_WR)
释放资源
```

### 6.4 分析：为什么会有 FIN-WAIT-2 与 CLOSE-WAIT 并存

客户端 `shutdown(SHUT_WR)` 只关闭**写方向**，内核发出 FIN（第一次挥手），进入 `FIN-WAIT-1` → 收到对端 ACK 后进入 `FIN-WAIT-2`；服务端收到 FIN 立刻回 ACK 并进入 `CLOSE-WAIT`（第二次挥手），但**它的写方向还开着**，`write_to_client` 线程仍阻塞在 `fgets` 上，所以连接处于"半关闭"。

这正好对应课程中"客户端 Ctrl+D 后服务端仍可发数据、客户端仍可接收"的现象——**TCP 连接是全双工的，两个方向独立关闭**，这也是 `shutdown()` 存在而 `close()` 不够用的原因。

`FIN-WAIT-1` 在前面的快照里抓不到，因为内核回 ACK 是立即的（微秒级），`ss` 的采样间隔远大于此——与课程里"FIN-WAIT1 持续时间极短，基本看不到"的说法一致。

---

## 七、实验三：主动关闭方、TIME_WAIT 与 SO_REUSEADDR

### 7.1 实验设计

课程客户端把本地端口**写死成 8888**（`bind` 到 `192.168.222.128:8888`），这给了一个绝佳的观测点：连接关闭后立刻重启同一个客户端，会发生什么？

对照组用同一份代码，仅在 `socket()` 之后加一行：

```c
int on = 1;
setsockopt(sockfd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
```

服务端用**常驻**的 `multi_conn_threads_server`（可反复 `accept`），避免服务端自身重启干扰观测。

### 7.2 结果 A：不设 SO_REUSEADDR

```text
A1 退出码=0
--- 8888 端口现状 ---
TIME-WAIT 0 0 192.168.222.128:8888 127.0.0.1:6666 timer:(timewait,59sec,0)
--- 立即启动第 2 次 ---
A2 退出码=255
A2 输出：bind: Address already in use
```

### 7.3 结果 B：设置 SO_REUSEADDR

```text
B1 退出码=0  首行输出=reveived~
B2 退出码=0  首行输出=reveived~
B3 退出码=0  首行输出=reveived~
--- 三次之后 8888 端口现状 ---
TIME-WAIT 0 0 192.168.222.128:8888 127.0.0.1:6666 timer:(timewait,59sec,0)
```

### 7.4 等待 TIME_WAIT 自然消失

```text
耗时 61 秒后 8888 端口重新可绑定
TIME_WAIT 持续约 65 秒
```

### 7.5 分析

1. **`TIME_WAIT` 落在主动关闭方**。实验二里客户端先关，`TIME-WAIT` 出现在 `192.168.222.128:8888`；本实验同样如此。若服务端先关（如实验五中客户端被 kill），`TIME-WAIT` 会出现在 `127.0.0.1:6666` 上——后面第五节实验五的"服务端重启 bind 失败"就是这么来的。
2. **为什么必须等 2MSL**：`TIME_WAIT` 期间该四元组不能被复用，一是保证最后一个 ACK 丢失时对端重传的 FIN 还能被应答，二是让本次连接的残余报文在网络中消亡，避免污染使用相同四元组的新连接。本机实测 **61~65 秒**，与内核常量 `TCP_TIMEWAIT_LEN = 2×MSL = 60s` 吻合。
3. **`SO_REUSEADDR` 的生效条件（本次实测的关键发现）**：第一次单独给"第二个 socket"加 `SO_REUSEADDR` 时**依然报 `Address already in use`**（见下节问题记录），因为占据该端口的那个 `TIME_WAIT` 套接字本身没有设置该选项。改成"新旧都设"后连续三次启动全部成功。工程上的含义是：**服务端/固定端口客户端应当无条件在 `socket()` 之后立刻设 `SO_REUSEADDR`**，这样它留下的 `TIME_WAIT` 才是可复用的。
4. 生产环境中客户端通常**不绑定固定端口**（由内核分配临时端口，`32768~60999`），因此不会遇到这个问题；课程为了"在 netstat 里一眼区分客户端与服务端"才写死 8888，属于**教学便利，不是最佳实践**。

---

## 八、实验四：TCP 是字节流，没有消息边界

### 8.1 实验设计

自己写一个观测服务端 `stream_server`，**把每次 `recv` 返回的字节数逐条打印**，并支持"故意延迟 N 秒再开始 recv"（让内核接收缓冲区堆积数据）。三组对照：

| 场景 | 客户端行为 | 预期观察点 |
|---|---|---|
| A | 每条消息只 `send(7)`，连发 100 条 | 接收方够快时，会不会正好"一条消息一次 recv"？ |
| A2 | 同 A，但服务端**延迟 1 秒**再 recv | 100 条消息会不会被合并 |
| B | 照搬课程 `send(fd, buf, 1024, 0)`，连发 5 条 | 定长填充 + 合并 |

### 8.2 场景 A：连发 100 条、每条 7 字节（`"MSG000\n"`）

```text
[recv#01] bytes=7     total=7      preview="MSG000."
[recv#02] bytes=7     total=14     preview="MSG001."
...
[recv#100] bytes=7    total=700    preview="MSG099."
[summary] recv_calls=100 total_bytes=700 min_call=7 max_call=7

# 客户端侧系统调用统计
[client] send() x100, 700 bytes, then shutdown(SHUT_WR)
100        sendto
```

100 次 `send` 对应 100 次 `recv`，看起来"一条消息就是一个包"。**这是假象**——只是因为回环链路极快、接收方每次都在下一段数据到达前就把缓冲区读空了。

### 8.3 场景 A2：同样的 100 条，但服务端延迟 1 秒再 recv

```text
[server] 故意延迟 1 秒再开始 recv ...
[recv#01] bytes=700   total=700    preview="MSG000.MSG001.MSG002.MSG003.MSG004.MSG005.MSG006.MSG007.MSG008.MSG009.MSG010.MS"
[summary] recv_calls=1 total_bytes=700 min_call=700 max_call=700
```

**100 次 `send` 被合并成 1 次 `recv`，一次拿到 700 字节**。这就是所谓的"粘包"——严格说 TCP 里没有"包"的概念，只有字节流；`recv` 的切分完全由内核缓冲区状态与调用时机决定，与发送方的 `send` 次数没有任何对应关系。

### 8.4 场景 B：课程写法 `send(fd, buf, 1024, 0)`，连发 5 条

```text
[client] send() x5 of 1024 bytes -> 5120 bytes on wire

[recv#01] bytes=4096  total=4096   preview="MSG000........................................................................."
[recv#02] bytes=1024  total=5120
[summary] recv_calls=2 total_bytes=5120 min_call=1024 max_call=4096
```

- 5 条各 17 字节的有效数据（共 85 字节），在链路上传输了 **5120 字节**——其中 **98.3% 是填充**。
- 5 次 `send` 被合并成 2 次 `recv`（4096 + 1024），`recv` 的切分点落在第 4 条消息的填充区中间——**与消息边界毫无关系**。

### 8.5 结论与正确做法

`recv` 只保证"读到至少 1 字节"，**既不保证读满缓冲区，也不保证不跨消息**。应用层协议必须自己定界，三种常见方案：

```c
/* 方案一：定长消息（简单，但浪费带宽，课程写法属于这一类但没定义长度） */

/* 方案二：分隔符（文本协议常用，如 HTTP 头、Redis RESP） */
/* 发送：send(fd, line, strlen(line), 0);  其中 line 以 '\n' 结尾 */
/* 接收：按 '\n' 切分，剩余不完整部分留在缓冲区等下次 recv 拼接 */

/* 方案三：长度前缀（二进制协议推荐，课程体系里的 TLV/LV） */
struct msg_hdr { uint32_t len; };          /* 网络字节序 */
send(fd, &hdr, 4, 0);
send(fd, payload, len, 0);
/* 接收：先 recv 满 4 字节头 → 再 recv 满 len 字节体 */
```

对应地，实验二/四里课程代码的两个隐患也应修正：

```c
/* 修正 1：按真实长度发送 */
int len = strlen(write_buf);
send(fd, write_buf, len, 0);

/* 修正 2：recv 后必须自己补 '\0'，否则 fputs 会越界读到缓冲区之外 */
read_buf[count] = '\0';
printf("%s", read_buf);
```

---

## 九、实验五：单连接 / 多线程 / 多进程 的并发能力对比

### 9.1 实验设计

5 个客户端**并发**连接同一服务端（`conn_probe_client`：连接 → 发一句 `hello from client-N` → 保持 3 秒 → 关闭），分别打四种服务端：

| 服务端 | 模型 |
|---|---|
| `single_conn_server` | 只 `accept` 一次，主线程 + 2 个子线程 |
| `multi_conn_threads_server` | `while(1) accept` + 每连接一个 detached 线程（**课程原版**） |
| `multi_conn_threads_server_fixed` | 同上，仅修正 fd 传参（**本实验改写**） |
| `multi_conn_processes_server` | `while(1) accept` + 每连接一个 `fork` 子进程 |

客户端加 `timeout 9`，退出码 `124` 表示**挂死**（既收不到数据也等不到关闭）。

### 9.2 结果总表

| 服务端 | 监听队列 `Recv-Q` | 实际服务 | 客户端结果 | 进程/线程 |
|---|---|---|---|---|
| `single_conn_server` | **4**（积压） | 1 / 5 | 5 个全部 `rc=124` 挂死 | 1 进程 3 线程 |
| `multi_conn_threads_server`（原版） | 0 | **2 / 5** | 5 个 `rc=0`，但 3 条消息从未被读取 | 1 进程 6 线程 |
| `multi_conn_threads_server_fixed` | 0 | **5 / 5** | 5 个 `rc=0`，fd 4~8 各一次 | 1 进程 6 线程 |
| `multi_conn_processes_server` | 0 | **5 / 5** | 5 个 `rc=0`，5 个子进程 | 1 父 + 5 子 |

### 9.3 现象一：单连接服务端——"连接成功"不等于"被服务"

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port
LISTEN 4      128          0.0.0.0:6666      0.0.0.0:*

与客户端 from 127.0.0.1 at PORT 35900 文件描述符 4 建立连接
hello from client-1
客户端请求关闭连接......

c1..c5: connected, sent 20 bytes, holding 3s   rc=124
```

4 个客户端 `connect()` 全部成功（三次握手由内核完成，与 `accept` 无关），但服务端只 `accept` 了 1 条，另外 **4 条堆在已完成连接队列里**（`Recv-Q=4`），客户端发出去的数据一直躺在内核接收缓冲区里没人读，最终 5 个客户端全部超时。

**教学价值**：`listen(sockfd, backlog)` 的 backlog 是"已完成握手等待 `accept` 的队列长度上限"，不是"最多允许几个连接"。队列满了之后内核会丢弃新的 SYN（或按 `tcp_abort_on_overflow` 回 RST），而客户端看到的只是"连接很慢/连不上"。

### 9.4 现象二：课程多线程服务端丢了 3 条消息（真实缺陷定位）

```text
与客户端 from 127.0.0.1 at PORT 40320 文件描述符 4 建立连接
与客户端 from 127.0.0.1 at PORT 40322 文件描述符 5 建立连接
与客户端 from 127.0.0.1 at PORT 40336 文件描述符 6 建立连接
reveive message from client_fd: 5: hello from client-5      ← fd 5 读到了
与客户端 from 127.0.0.1 at PORT 40338 文件描述符 7 建立连接
与客户端 from 127.0.0.1 at PORT 40350 文件描述符 8 建立连接
reveive message from client_fd: 8: hello from client-3      ← fd 8 读到了
客户端client_fd: 5请求关闭连接......
释放client_fd: 5资源
客户端client_fd: 8请求关闭连接......
释放client_fd: 8资源
客户端client_fd: 8请求关闭连接......                        ← fd 8 打印了两次
```

5 条连接（fd 4~8）全被 `accept`，但**只有 fd 5、8 两条真正读到了数据**，client-1/2/4 的消息凭空消失，且 fd 8 的关闭日志出现了两次。（另一次运行还出现了 `send: Bad file descriptor` 和两个客户端 `rc=124` 挂死。）

**根因**在课程代码这两行：

```c
while (1) {
    int client_fd = accept(sockfd, ...);          // 循环体内的块作用域变量
    pthread_create(&t, NULL, worker, (void *)&client_fd);   // 传的是"地址"
    pthread_detach(t);
}

void *worker(void *argv) {
    int client_fd = *(int *)argv;                 // 在子线程里解引用
    ...
}
```

`client_fd` 是 `while` 循环体里的局部变量，每一轮复用**同一个栈地址**。主线程 `accept` 完立刻进入下一轮并覆写这个位置，子线程何时调度、读到的是第几轮的值完全取决于时序——于是多个线程可能拿到同一个（较新的）fd，另一些连接则**永远没人处理**。

**修正**（`lab/multi_conn_threads_server_fixed.c`，只改两行）：

```c
-    int client_fd = *(int *)argv;
+    int client_fd = (int)(intptr_t)argv;      /* 按值取回 */

-    pthread_create(&t, NULL, worker, (void *)&client_fd);
+    pthread_create(&t, NULL, worker, (void *)(intptr_t)client_fd);
```

修正后同一测试：

```text
reveive message from client_fd: 4: hello from client-1
reveive message from client_fd: 5: hello from client-3
reveive message from client_fd: 6: hello from client-2
reveive message from client_fd: 7: hello from client-4
reveive message from client_fd: 8: hello from client-5
客户端client_fd: 4/5/6/7/8请求关闭连接......   （各一次）
c1..c5: rc=0
```

5/5 全部正确，fd 与客户端一一对应，无重复关闭。

> 这类"把栈上变量地址传给线程"的写法在教程里很常见，单连接演示时几乎不会暴露（循环只跑一次），只有在并发场景下才会出现间歇性丢消息、`Bad file descriptor`、数据串线等诡异现象。**给线程传参时，务必按值传递（`intptr_t`）或堆分配所有权**。

### 9.5 现象三：多进程模型天然免疫

```text
this is father, pid is 10683, continue accepting...
与客户端 from 127.0.0.1 at PORT 60922 文件描述符 4 建立连接
新的服务端pid为: 10694
服务端pid: 10694: reveive message from client_fd: 4: hello from client-1
...
子进程: 10694 以 0 状态正常退出，已被回收
```

- 子进程有**独立的地址空间**，`client_fd` 不存在共享问题，5/5 正确；
- 每个子进程里 `client_fd` 都是 `4`（各自 fd 表的第一个空闲项），这正常——fd 是**进程内**编号；
- 父进程 `close(client_fd)`、子进程 `close(sockfd)` 是必须的，否则引用计数无法归零、监听套接字泄漏；
- 代价是每个连接一个进程：`fork` 开销、内存占用、以及需要 `SIGCHLD` + `waitpid` 回收（日志里"子进程…已被回收"就是回收逻辑在生效）。

### 9.6 三种模型横向比较

| 维度 | 单连接 | 多线程 | 多进程 |
|---|---|---|---|
| 并发连接数 | 1 | 受线程数/栈内存限制 | 受进程数/内存限制 |
| 连接隔离性 | — | 差（共享 fd 表、堆、全局变量） | 好（地址空间独立） |
| 创建开销 | 无 | 小（默认 8MB 栈，可按需调小） | 大（`fork` 页表拷贝） |
| 崩溃影响 | 全挂 | 一个线程崩 → 整个进程挂 | 一个子进程崩 → 只影响该连接 |
| 通信 | — | 直接读写共享内存，需加锁 | 需管道/共享内存/信号 |
| 适用场景 | 演示、单客户端工具 | 中低并发 IO、逻辑简单 | 需要强隔离或连接数不多但计算重 |

更高并发的做法是 **IO 多路复用（`select`/`poll`/`epoll`）**——单线程管理成千上万连接，课程后续的 `epoll_test.c` 与守护进程版 `tcp_server.c` 就是这条路线。

---

## 十、运行课程代码时遇到的问题与处理

| # | 现象 | 原因 | 处理 |
|---|---|---|---|
| 1 | 客户端启动即 `bind: Cannot assign requested address`（退出码 255） | `single_conn_client.c` 里 `#define INADDR_LOCAL 0xC0A80A96` 是作者机器的 `192.168.10.150`，本机没有这个地址 | 改为本机 `192.168.222.128` → `0xC0A8DE80`（`single_conn_client_local.c`）；原文件保留不动，便于对照 |
| 2 | 服务端重启报 `bind: Address already in use`，但 `ss -ltn` 看不到监听者 | 上一次运行留下的 `TIME_WAIT`（`127.0.0.1:6666`）占着端口，而课程服务端**没有** `SO_REUSEADDR` | 脚本里等 `TIME_WAIT` 过期（约 60s）再启动；工程代码应在 `socket()` 后立刻 `setsockopt(SO_REUSEADDR)` |
| 3 | 客户端加了 `SO_REUSEADDR` 仍然 `bind` 失败 | Linux 上该选项要求**占用端口的旧套接字也设置过** `SO_REUSEADDR` | 新旧代码都加；实测"都设"后连续 3 次启动全部成功 |
| 4 | 多线程服务端 5 个并发连接只处理 2 条，出现 `send: Bad file descriptor` | 把 `while` 循环内局部变量 `client_fd` 的**地址**传给线程，栈位置被下一轮复用 | 改为 `(void *)(intptr_t)client_fd` 按值传递，见 `multi_conn_threads_server_fixed.c` |
| 5 | 后台运行服务端时日志文件为空，但前台运行正常 | stdout 重定向到文件后由**行缓冲变成全缓冲**，进程被 `kill` 时缓冲区未刷写 | 用 `stdbuf -oL ./server` 强制行缓冲（脚本里已加） |
| 6 | 终端只显示一行文本，但抓包/`strace` 显示发了 1024 字节 | `send(fd, buf, 1024, 0)` 定长发送 + `fputs` 遇 `\0` 停止 | 按 `strlen` 发送；`recv` 后补 `read_buf[count]='\0'` |
| 7 | 实验脚本互相干扰：前一个实验的服务端没退干净，后一个客户端连到了旧进程 | 后台进程按名字清理时用了相对路径 `./bin/xxx`，`pgrep -f` 匹配不到 | 改为**按端口查监听者 PID**（`ss -ltnp 'sport = :6666'`）再 `kill`，并在启动后校验监听者 PID 是否等于本次启动的进程 |

---

## 十一、结论

1. **字节序**是网络编程的第一道坎：端口必须 `htons`，IP 必须 `inet_pton`/`htonl`；打印 `s_addr` 时看到的"反序"是主机字节序在作怪，不是函数出错。
2. **TCP 的连接管理是内核完成的**，用户态只负责"请求"（`connect`/`listen`/`accept`/`shutdown`）和"观察"（`ss` 的状态与定时器）。理解了 `LISTEN → ESTABLISHED → FIN-WAIT-2 / CLOSE-WAIT → TIME-WAIT` 这条链路，才能解释"Ctrl+D 之后两端状态为什么不一样"。
3. **主动关闭方承担 `TIME_WAIT`，时长固定 2MSL（本机实测 61~65 秒）**。固定端口 + 频繁重启的程序必须设置 `SO_REUSEADDR`，且要理解它在 Linux 上"双边生效"的实际规则。
4. **TCP 是字节流**：`send` 的次数与 `recv` 的次数、边界毫无关系（实测 100 次 send → 1 次 recv）。应用层必须用定长、分隔符或长度前缀自行定界，并在 `recv` 后自己处理 `\0`。
5. **并发模型的选择取决于隔离性与开销**：多线程要注意共享状态与传参安全（本实验就用一个真实的 fd 传参缺陷验证了这一点），多进程隔离好但开销大，高并发应上 `epoll`。
6. **课程代码是"可运行的教学代码"，不是"可直接上线的代码"**：定长发送、`fputs` 不补 `\0`、无 `SO_REUSEADDR`、`fork` 后 fd 未成对关闭、线程传栈地址等问题，只有放到并发与重启场景下才会暴露。把它们找出来并修好，比"跑通一遍"收获大得多。

---

## 附录 A：复现步骤

```bash
# 0. 环境
sudo apt install -y gcc make strace iproute2   # 已具备则可跳过

# 1. 上传并编译
cd ~/socket_lab && make                        # 产出 bin/ 下 14 个可执行文件

# 2. 逐组实验（每组会自动做进程与端口清理）
bash run/exp1_endian.sh        # 字节序与地址转换
bash run/exp2_lifecycle.sh     # 单连接生命周期 + 状态快照 + strace
bash run/exp3_timewait.sh      # TIME_WAIT 与 SO_REUSEADDR（约 2.5 分钟）
bash run/exp4_stream.sh        # 字节流边界（粘包）三组对照
bash run/exp5_concurrency.sh   # 四种服务端并发对比（约 5 分钟）

# 3. 手工清理
bash run/cleanup.sh
```

## 附录 B：原始日志

| 文件 | 内容 |
|---|---|
| `logs/exp1_num.log`、`logs/exp1_inet.log` | 实验一终端输出 |
| `logs/exp2_server.log`、`logs/exp2_client.log`、`logs/exp2_client.strace` | 实验二服务端/客户端输出与网络系统调用轨迹 |
| `logs/exp3_a1.log`、`exp3_a2.log`、`exp3_b1~b3.log` | 实验三 6 次客户端运行的输出 |
| `logs/exp3_server.log` | 实验三常驻服务端的 accept/close 日志 |
| `logs/exp4_a_server.log`、`exp4_a2_server.log`、`exp4_b_server.log` | 实验四三组场景的逐次 recv 记录 |
| `logs/exp5_<服务端名>.log`、`logs/exp5_<服务端名>_c1~c5.log` | 实验五四种服务端与其 5 个客户端的完整输出 |
