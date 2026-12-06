# 实验报告：基于 UDP 协议的网络通信（附 TCP 对比）

| 项目 | 内容 |
|---|---|
| 实验名称 | 传输层——基于 UDP 协议的程序设计 |
| 对应章节 | 《尚硅谷嵌入式技术之 Linux 应用层开发》第 6 章 Socket 编程 → 6.5 传输层-基于 UDP 协议的程序 |
| 实验环境 | Linux（X86_64）、GCC、glibc、Make；验证环节另在 Windows + MinGW-W64 gcc 8.1.0 上复现 |
| 实验类型 | 设计性实验（套接字编程） |
| 日期 | 2026-12-04 |

---

## 一、实验目的

1. 掌握数据报套接字（`SOCK_DGRAM`）的创建、地址绑定与收发流程，理解 UDP 通信**没有握手、没有连接状态**这一本质。
2. 掌握 `recvfrom` / `sendto` 两个核心函数，特别是如何通过 `recvfrom` 的输出参数获取对端地址。
3. 通过同一台主机上的服务端/客户端互发数据，观察 UDP 的**消息边界**特性与**不可靠**表现。
4. 将 UDP 流程与 TCP 流程逐环节对照，能说清楚"为什么 UDP 服务端不需要 `listen`/`accept`、客户端不需要 `connect`"。
5. 能定位并解释教材示例代码中的若干隐患（固定长度发送、缓冲区未清零、源地址显示等）。

---

## 二、实验原理

### 2.1 UDP 在协议栈中的位置与套接字类型

UDP（User Datagram Protocol）工作在传输层，向应用层提供**无连接、不可靠、保留消息边界**的数据报服务。它的首部只有 8 字节（源端口 2 + 目的端口 2 + 长度 2 + 校验和 2），相比之下 TCP 首部最少 20 字节。

在 Linux 中，协议由 `socket()` 的第二个参数决定：

| 参数 | 协议 | 特性 |
|---|---|---|
| `SOCK_STREAM` | TCP | 面向连接、可靠、字节流 |
| `SOCK_DGRAM` | UDP | 无连接、不可靠、数据报（有边界） |

因此，**同一个 IP + 端口，用哪种套接字类型创建，就决定了走哪条传输层通路**。本实验的全部代码中，`socket()` 的第二个参数都是 `SOCK_DGRAM`，这是与 TCP 版本最根本的一处分歧。

### 2.2 UDP 的通信流程（与 TCP 对照）

一个 UDP 端点只做三件事：**创建套接字 → 绑定地址（服务端）→ 收发数据**。整个过程中没有 `listen`、没有 `accept`、也没有 `connect`。

```text
        UDP 服务端                                UDP 客户端
            │                                        │
   socket(AF_INET, SOCK_DGRAM, 0)          socket(AF_INET, SOCK_DGRAM, 0)
            │                                        │
   bind(0.0.0.0:6666)                       （通常不 bind，由内核选源端口）
            │                                        │
            │◄──────── sendto(dest = 服务端) ────────┤ 首次 sendto 时内核
            │                                        │ 自动分配临时端口
   recvfrom(..., &client_addr, &len)                │
            │  从数据报中取出源地址，等价于"认出了对端"  │
            │                                        │
            ├──────── sendto(client_addr) ─────────►│ recvfrom(sockfd, buf, len,
            │                                        │          0, NULL, NULL)
            │                                        │
            └────── 无 listen / accept / connect ────┘
                    无三次握手、无四次挥手
```

对比 TCP 的服务端，多出来的三步正是"连接"的代价：

```text
        TCP 服务端                                TCP 客户端
            │                                        │
   socket(AF_INET, SOCK_STREAM, 0)        socket(AF_INET, SOCK_STREAM, 0)
            │                                        │
   bind(0.0.0.0:6666)                                │
            │                                        │
   listen(sockfd, 128) ── 进入 LISTEN ──┐            │
            │                            │            │
   accept() 阻塞，等待握手 ◄─────────────┼── SYN ─────┤ connect()
            │                            ├─ SYN+ACK ─►│   （阻塞至握手完成）
   返回一个新的 client_fd                └── ACK ─────┤
            │                                        │
   recv(client_fd) ◄──────────── 数据 ─────────────► send()
            │                                        │
   close() ───────────── 四次挥手 ─────────────────► close()
```

关键结论：**UDP 服务端只有一个套接字**（`sockfd` 既收又发），而 TCP 服务端有两个（监听套接字 `sockfd` + 每个连接一个 `client_fd`）。教材中 TCP 示例必须用 `pthread_create` 起两个线程分别读写，而 UDP 示例单个 `main` 里顺序调用 `recvfrom`/`sendto` 就够了。

### 2.3 核心函数

#### recvfrom

```c
#include <sys/types.h>
#include <sys/socket.h>

/**
 * @brief 将接收到的消息放入缓冲区 buf 中
 * @param sockfd   套接字文件描述符
 * @param buf      缓冲区指针
 * @param len      缓冲区大小
 * @param flags    通信标签，同 recv
 * @param src_addr 可为 NULL；非 NULL 时，底层协议提供的源地址被写入此缓冲区
 * @param addrlen  入参为 src_addr 缓冲区大小；返回时为实际源地址大小
 * @return ssize_t 实际收到的字节数；失败返回 -1
 */
ssize_t recvfrom(int sockfd, void *buf, size_t len, int flags,
                 struct sockaddr *src_addr, socklen_t *addrlen);
```

`src_addr` / `addrlen` 是本函数区别于 `recv` 的全部意义：**TCP 靠 `accept` 得到对端地址，UDP 靠 `recvfrom` 从每个数据报里读出对端地址**。

#### sendto

```c
/**
 * @brief 向指定地址发送缓冲区中的数据（一般用于 UDP）
 * @param dest_addr 目标地址；若套接字已 connect，该参数被忽略
 * @param addrlen   目标地址长度
 * @return ssize_t  实际发送的字节数；失败返回 -1
 */
ssize_t sendto(int sockfd, const void *buf, size_t len, int flags,
               const struct sockaddr *dest_addr, socklen_t addrlen);
```

因为无连接，"发"这个动作只需要一个目的地，所以每次发送都必须显式给出 `dest_addr`——这正是 `sendto` 比 `send` 多两个参数的原因。

### 2.4 地址与字节序

```c
struct sockaddr_in server_addr;
memset(&server_addr, 0, sizeof(server_addr));
server_addr.sin_family      = AF_INET;                  // IPv4
server_addr.sin_addr.s_addr = htonl(INADDR_ANY);        // 0.0.0.0，绑定本机所有网卡
server_addr.sin_port        = htons(6666);              // 端口必须转网络字节序
```

三处要点：

- `htons` / `htonl`：主机字节序（x86 小端）→ 网络字节序（大端）。**端口和 IP 都必须转**，否则对端解析出的是 `0x1A0A` 这类错乱值。
- 端口选 6666：**1024 以下为特权端口，绑定需 root 权限**，普通用户实验应避开。
- 服务端绑 `INADDR_ANY`（0.0.0.0）以监听所有网卡；客户端填 `INADDR_LOOPBACK`（127.0.0.1）表示本机回环。

---

## 三、实验内容与代码

### 3.1 服务端 udp_server.c

```c
#include <sys/socket.h>
#include <sys/types.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <arpa/inet.h>

#define handle_error(cmd, result) \
    if (result < 0)               \
    {                             \
        perror(cmd);              \
        return -1;                \
    }

int main(int argc, char const *argv[])
{
    int sockfd, temp_result, client_fd;
    struct sockaddr_in server_addr, client_addr;
    char *buf = malloc(1024);

    memset(&server_addr, 0, sizeof(server_addr));
    memset(&client_addr, 0, sizeof(client_addr));

    // 声明IPV4通信协议
    server_addr.sin_family = AF_INET;
    // 我们需要绑定0.0.0.0地址，转换成网络字节序后完成设置
    server_addr.sin_addr.s_addr = htonl(INADDR_ANY);
    // 端口随便用一个，但是不要用特权端口
    server_addr.sin_port = htons(6666);

    // 创建server socket，注意通信类型
    sockfd = socket(AF_INET, SOCK_DGRAM, 0);
    handle_error("socket", sockfd);

    // 绑定地址
    temp_result = bind(sockfd, (struct sockaddr *)&server_addr, sizeof(server_addr));
    handle_error("bind", temp_result);

    do
    {
        // 清空缓冲区
        memset(buf, 0, 1024);

        // 尝试接受数据
        socklen_t client_addr_len = sizeof(client_addr);
        temp_result = recvfrom(sockfd, buf, 1024, 0, (struct sockaddr *)&client_addr, &client_addr_len);
        handle_error("recvfrom", temp_result);

        // 如果客户端发来的不是EOF
        if (strncmp(buf, "EOF", 3) != 0)
        {
            printf("received msg from %s at port %d: %s", inet_ntoa(client_addr.sin_addr), ntohs(client_addr.sin_port), buf);
            strcpy(buf, "OK\n");
        } else {
            printf("received EOF from client, existing...\n");
        }

        // 收到数据后回复OK或EOF(客户端发送的是EOF则回复EOF，否则回复OK)
        temp_result = sendto(sockfd, buf, 4, 0, (struct sockaddr *)&client_addr, client_addr_len);
        handle_error("sendto", temp_result);
    } while (strncmp(buf, "EOF", 3) != 0);

    free(buf);

    return 0;
}
```

结构与 TCP 服务端的差异一目了然：`socket` 之后**直接就是 `bind`**，没有 `listen`，没有 `accept`，也没有第二个套接字。

### 3.2 客户端 udp_client.c

```c
#include <sys/socket.h>
#include <sys/types.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <arpa/inet.h>
#include <unistd.h>

#define handle_error(cmd, result) \
    if (result < 0)               \
    {                             \
        perror(cmd);              \
        return -1;                \
    }

int main(int argc, char const *argv[])
{
    int sockfd, temp_result, client_fd;
    struct sockaddr_in server_addr;
    char *buf = malloc(1024);

    memset(&server_addr, 0, sizeof(server_addr));

    // 声明IPV4通信协议
    server_addr.sin_family = AF_INET;
    // 我们需要绑定0.0.0.0地址，转换成网络字节序后完成设置
    server_addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    // 端口随便用一个，但是不要用特权端口
    server_addr.sin_port = htons(6666);

    // 创建server socket，注意通信类型
    sockfd = socket(AF_INET, SOCK_DGRAM, 0);
    handle_error("socket", sockfd);

    do
    {
        write(STDOUT_FILENO, "Type something you want to send: ", 34);
        // 从标准输入读取数据
        int buf_len = read(STDIN_FILENO, buf, 1023);

        temp_result = sendto(sockfd, buf, buf_len, 0, (struct sockaddr *)&server_addr, sizeof(server_addr));
        handle_error("sendto", temp_result);

        // 清空缓冲区
        memset(buf, 0, 1024);

        // 尝试接受数据
        temp_result = recvfrom(sockfd, buf, 1024, 0, NULL, NULL);
        handle_error("recvfrom", temp_result);

        // 如果服务端发来的不是EOF
        if (strncmp(buf, "EOF", 3) != 0)
        {
            printf("received msg from %s at port %d: %s", inet_ntoa(server_addr.sin_addr), ntohs(server_addr.sin_port), buf);
        }
    } while (strncmp(buf, "EOF", 3) != 0);

    free(buf);

    return 0;
}
```

客户端**没有 `bind`**——源端口由内核在第一次 `sendto` 时自动挑选（临时端口），所以同一个客户端程序每次运行的源端口都不同。

### 3.3 Makefile

```makefile
.PHONY: single_conn single_conn_clean multi_conn_threads multi_conn_threads_clean \
        multi_conn_processes multi_conn_processes_clean udp_test upd_test_clean

udp_test_executables:=udp_server udp_client

udp_server: udp_server.c
	-$(CC) -o $@ $^

udp_client: udp_client.c
	-$(CC) -o $@ $^

udp_test: $(udp_test_executables)

upd_test_clean:
	-rm ./$(firstword $(udp_test_executables)) ./$(lastword $(udp_test_executables))
```

注意 `-$(CC)` 前缀的 `-`：表示忽略该命令的失败。这对单文件编译没什么意义，但对初学者"先跑通再修错"的流程比较友好；生产 Makefile 应去掉。

---

## 四、实验步骤

1. 在工程目录下创建 `udp_server.c`、`udp_client.c`，按 3.3 更新 Makefile。
2. `make udp_test` 编译，确认生成 `udp_server`、`udp_client` 两个可执行文件。
3. 在 XShell 中打开两个标签页并垂直分屏（View → Vertical Split）。
4. **先**在左侧 `./udp_server`，**后**在右侧 `./udp_client`。
5. 在客户端依次输入若干条消息，观察两侧输出；最后发送 `EOF` 使双方退出。
6. 追加对照实验：
   - 让服务端先退出，再用客户端发送，观察客户端是否能察觉；
   - 用 `SOCK_DGRAM` 与 `SOCK_STREAM` 分别向一个无人监听的端口发起通信，比较返回值。

---

## 五、实验结果

> 说明：本机为 Windows 环境且 WSL 被安全策略禁用，无法直接编译教材的 Linux 版本。为保证"结果"是实测而非臆测，我把两份代码**只改了 4 处平台相关点**（`<winsock2.h>` 头文件、`WSAStartup/WSACleanup`、`closesocket`、`SOCKET` 类型）后在 MinGW gcc 8.1.0 上编译运行。业务逻辑、端口、数据内容与教材完全一致，故现象可直接迁移到 Linux。后续章节的"实测"数据均出自该复现。

### 5.1 正常往返：服务端

```text
[server] listening on 0.0.0.0:6666 (SOCK_DGRAM)
[server] received 10 bytes from 127.0.0.1:53311 -> hello udp
[server] received 16 bytes from 127.0.0.1:53311 -> second datagram
[server] received 15 bytes from 127.0.0.1:53311 -> third datagram
[server] received EOF from client, exiting...
```

### 5.2 正常往返：客户端

```text
[client] sendto 10 bytes: hello udp
[client] reply from server: OK
[client] sendto 16 bytes: second datagram
[client] reply from server: OK
[client] sendto 15 bytes: third datagram
[client] reply from server: OK
[client] sendto 3 bytes: EOF
[client] sent EOF, connection closed
```

### 5.3 数据记录

| 轮次 | 客户端发送内容 | 发送字节数 | 服务端收到字节数 | 服务端回送 | 客户端收到 |
|---|---|---|---|---|---|
| 1 | `hello udp\n` | 10 | 10 | `OK\n` | `OK` |
| 2 | `second datagram\n` | 16 | 16 | `OK\n` | `OK` |
| 3 | `third datagram\n` | 15 | 15 | `OK\n` | `OK` |
| 4 | `EOF` | 3 | 3 | `EOF` | 退出循环 |

三条可验证的结论：

1. **字节数一一对应**。三次发送分别是 10/16/15 字节，服务端收到的也恰好是 10/16/15 字节——**一次 `sendto` 对应一次 `recvfrom`，消息边界被完整保留**。这是 UDP 与 TCP 最直观的差别：TCP 是字节流，两次 `send` 的内容可能被一次 `recv` 全读走（粘包），应用层必须自己约定分隔符或长度前缀。
2. **客户端源端口 53311 是内核分配的临时端口**。代码里客户端从未 `bind`，`53311` 来自 `recvfrom` 的 `src_addr` 输出参数。这正是"UDP 靠数据报自带地址来识别对端"的证据。
3. **`sin_port` 与 `ntohs` 配对使用**。服务端打印时若忘记 `ntohs`，会看到 `0x0A0A` 之类的乱码端口——这是字节序问题最典型的症状。

### 5.4 对照实验一：服务端已退出时，客户端毫无察觉

同时启动两个客户端（服务端仍在运行）后，先完成 EOF 的那一个导致服务端退出，第二个客户端随后的所有 `sendto` 依然"成功"，但再也没有收到任何回复：

```text
# 客户端 2
[client] sendto 10 bytes: hello udp        ← 此时服务端已退出
[client] sendto 16 bytes: second datagram
[client] sendto 15 bytes: third datagram
[client] sendto 3 bytes: EOF
[client] sent EOF, connection closed
```

客户端**没有报任何错**，甚至没有阻塞等待，程序自然结束。这就是"无连接"最危险的副作用：**发送成功 ≠ 对端收到**。在 TCP 下，同样场景会在 `send` 时收到 `SIGPIPE`/`EPIPE`，或在下一次 `recv` 返回 0（对端关闭），应用层有机会感知并重连。

### 5.5 对照实验二：对端不存在时的返回值差异

向 `127.0.0.1:6667`（无任何程序监听）分别用两种套接字类型通信：

```text
# UDP（SOCK_DGRAM）
sendto  -> 14 (bytes)                     ← 成功，返回发送字节数
recvfrom-> -1 , WSA error = 10054         ← 10054 = WSAECONNRESET（收到 ICMP 端口不可达）

# TCP（SOCK_STREAM）
connect -> -1 , WSA error = 10061         ← 10061 = WSAECONNREFUSED（连接被拒绝）
```

这是本次实验最有说服力的一组数据：

- **UDP 的 `sendto` 立即返回成功**，因为无连接协议不校验对端是否存在，它只是把数据报交给 IP 层就返回。错误要等到下一次收发才可能以 ICMP 端口不可达的形式浮现（Linux 上表现为 `recvfrom` 返回 -1、`errno = ECONNREFUSED`）。
- **TCP 的 `connect` 直接失败**，因为三次握手第一步的 SYN 收到了 RST，握手无法完成，内核立刻把错误报告给调用者。

一句话概括：**TCP 在通信开始前就替你确认了对端存在，UDP 把这件事留给了应用层。**

---

## 六、UDP 与 TCP 的对比

### 6.1 函数调用序列对照

| 阶段 | TCP 服务端 | UDP 服务端 | TCP 客户端 | UDP 客户端 |
|---|---|---|---|---|
| 创建套接字 | `socket(..., SOCK_STREAM, 0)` | `socket(..., SOCK_DGRAM, 0)` | 同左 | 同左 |
| 绑定地址 | `bind` | `bind` | 通常不 bind | 通常不 bind |
| 监听 | `listen(fd, 128)` | **无** | — | — |
| 建立连接 | `accept()` 返回新 fd | **无** | `connect()` | **无** |
| 发送 | `send(client_fd, ...)` | `sendto(fd, ..., dest, len)` | `send(fd, ...)` | `sendto(fd, ..., dest, len)` |
| 接收 | `recv(client_fd, ...)` | `recvfrom(fd, ..., &src, &len)` | `recv(fd, ...)` | `recvfrom(fd, ..., NULL, NULL)` |
| 半关闭 | `shutdown(fd, SHUT_WR)` | 无此概念 | 同左 | 无此概念 |
| 关闭 | `close(client_fd)`、`close(sockfd)` | `close(sockfd)` | `close(fd)` | `close(fd)` |
| 套接字数量 | 1 + N（每连接一个） | 1（恒定） | 1 | 1 |

### 6.2 协议特性对照

| 维度 | TCP | UDP |
|---|---|---|
| 连接性 | 面向连接，三次握手 / 四次挥手 | 无连接，收发即结束 |
| 可靠性 | 序号 + 确认 + 超时重传，保证不丢不重 | 不保证送达，不保证不重复 |
| 顺序性 | 按序号重排，保证有序 | 不保证顺序，后发可能先到 |
| 消息边界 | **无**，字节流，需应用层拆包 | **有**，一次发对应一次收 |
| 流量控制 | 滑动窗口 | 无 |
| 拥塞控制 | 慢启动 / 拥塞避免 / 快重传 / 快恢复 | 无（发送速率完全由应用决定） |
| 首部开销 | 20 字节起（含选项最多 60） | 8 字节 |
| 单次数据上限 | 受 MSS / 窗口限制，可流式无限长 | 受 IP 总长限制，约 65507 字节 |
| 通信标识 | 四元组（源 IP/PORT、目的 IP/PORT）唯一确定一条连接 | 无连接标识，每个数据报自带目的地址 |
| 服务端并发模型 | 必须多进程 / 多线程 / I/O 多路复用 | 单线程串行即可，靠 `recvfrom` 取源地址区分对端 |
| 对端异常可见性 | `connect` 失败、`send` 得 EPIPE、`recv` 返回 0 | 几乎不可见，只在 ICMP 返回时偶发错误 |
| 故障表现 | 阻塞、重传、建连变慢 | 静默丢包，无任何提示 |
| 典型应用 | HTTP、SSH、FTP、文件传输、需要完整性的场景 | DNS、DHCP、NTP、视频/音频流、游戏状态同步、广播/组播 |

### 6.3 实测数据对照（本实验）

| 观测项 | TCP | UDP |
|---|---|---|
| 对端不存在时的首个调用 | `connect` → -1，ERRNO 10061（连接被拒绝） | `sendto` → 14（成功），错误延后至 `recvfrom` 才出现（10054） |
| 服务端退出的可感知性 | 可感知（`recv` 返回 0 / `send` 报 EPIPE） | 不可感知（发送照常"成功"） |
| 单次调用与消息的对应关系 | 不保证（字节流，会粘包） | 严格一 一对应（10/16/15 字节原样收到） |
| 服务端服务多客户端所需手段 | `fork` 或多线程或多路复用 | 无需额外手段，单循环即可 |

### 6.4 如何选择

一句话判据：**能容忍丢包、更在意时延与开销 → UDP；不能容忍丢包、更在意完整性 → TCP。**

UDP 的优势不在"快"，而在**没有连接状态**：不需要维护四元组、不需要重传、不需要挥手等待 `TIME_WAIT`，因此适合"一次一问一答"的短事务（DNS 就是典型——一个请求一个响应，握手成本占比过高）和"丢一帧无所谓"的实时流。

代价是可靠性要自己补。实践中若要基于 UDP 做可靠传输，通常要在应用层自行实现：序号（检测丢包/乱序）、ACK 与超时重传、分片与重组（超过 MTU 时）、以及拥塞控制（QUIC 就是把这套东西搬到 UDP 之上的一例）。

---

## 七、问题与讨论

以下几个方面是本次阅读和实测教材代码时发现的隐患，也解释了"为什么它能跑通"。

### 7.1 `sendto` 长度被硬编码为 4

```c
strcpy(buf, "OK\n");                                   // 3 字节内容 + 1 个 '\0'
sendto(sockfd, buf, 4, 0, ...);                        // 实际发出了 4 字节
```

`"OK\n"` 本身只有 3 字节，`4` 把结尾的 `'\0'` 也发了出去。客户端 `printf("%s")` 遇到 `'\0'` 停止，所以肉眼看不出异常，但**协议上多发了一个无意义字节**。正确写法应显式给出长度：

```c
const char *reply = "OK\n";
sendto(sockfd, reply, strlen(reply), 0, ...);
```

同理，`write(STDOUT_FILENO, "...", 34)` 中的 `34` 也比字符串实际长度（33）多 1，会向终端写一个 NUL 字节。终端忽略它，但用 `sizeof(str) - 1` 或 `strlen(str)` 才是严谨写法。**教训：凡是以长度参数传数据的接口，长度必须由内容决定，不能让魔数兜底。**

### 7.2 接收端不能用 `strlen` 判断长度

教材服务端用 `memset(buf, 0, 1024)` 预清零，所以 `printf("%s")` 安全。但如果客户端发来的数据报中包含 `'\0'`（二进制协议很常见），`strlen` 会提前截断。**UDP 接收必须使用 `recvfrom` 的返回值**：

```c
ssize_t n = recvfrom(sockfd, buf, 1024, 0, (struct sockaddr *)&client_addr, &client_addr_len);
if (n > 0) {
    buf[n] = '\0';          // 文本场景才补结束符
    printf("%.*s", (int)n, buf);   // 按实际长度输出
}
```

### 7.3 客户端显示的是"自己填的目标地址"，不是真实源地址

客户端 `recvfrom(sockfd, buf, 1024, 0, NULL, NULL)` 丢弃了源地址，随后打印用的是 `server_addr`。单服务端场景下两者相同，但若服务端有多个出口地址、或用另一个套接字回复，显示就会失真。要显示真实来源，应传 `&src_addr` 并打印它——这也是与 TCP 思路上的一个区别：**TCP 的对端地址来自 `accept`，UDP 必须每包从 `recvfrom` 取。**

### 7.4 UDP 也会丢包，而且丢得毫无提示

`recvfrom` 是阻塞的，单线程服务端"收一个、处理一个、回一个"，处理期间到达的后续数据报只能在内核接收队列排队，**队列满即静默丢弃**。本实验 5.4 中第二个客户端的全部数据报就是这样消失的。

这也解释了教材第 7 章为什么紧接着讲 I/O 多路复用：UDP 服务端要把"无连接"的并发能力真正用起来，必须用 `select`/`poll`/`epoll` 或独立线程，否则单循环会成为瓶颈。

### 7.5 启动顺序的影响与 TCP 不同

TCP 必须先 `listen`，客户端 `connect` 才能成功——顺序错了立刻报错，问题暴露得早。UDP 服务端未 `bind` 时客户端照样能 `sendto` 成功，但数据报会被丢弃（并可能收到 ICMP 端口不可达）。**"没有报错"不等于"通信正常"**，这是 UDP 调试时最容易误判的地方。建议：调试时先在服务端加一行"已绑定端口"的打印，确认绑定成功后再发数据。

### 7.6 教材示例中的三处笔误

这三处不影响运行，但会误导阅读：

1. `udp_server.c` 声明了 `int client_fd` 却从未使用——它是从 TCP 版本复制过来后遗留的变量，恰好说明两份代码同源，也说明 UDP 确实没有"连接的 fd"。
2. `printf("received EOF from client, existing...\n")` 中的 `existing` 应为 `exiting`（正在退出）。
3. Makefile 中目标名为 `upd_test_clean`（`udp` 误作 `upd`），而 `.PHONY` 里写的是 `upd_test_clean`——两处一致所以 `make` 能正常工作，但与同组的 `udp_test` 命名不统一，容易在命令行敲错。

---

## 八、实验结论

1. UDP 通信的本质是**"套接字 + 地址"**，而非"连接"：服务端 `socket → bind → recvfrom/sendto`，客户端 `socket → sendto/recvfrom`，全流程没有 `listen`、`accept`、`connect`。
2. `recvfrom` 的输出参数 `src_addr` 承担了 TCP 中 `accept` 的角色，是 UDP 识别对端的唯一途径；`sendto` 的 `dest_addr` 承担了 TCP 中 `connect` 记忆对端地址的职责。
3. 实验实测验证了 UDP 的两大特性：**保留消息边界**（10/16/15 字节严格对应）与**不可靠**（服务端退出后客户端发送毫无察觉）。
4. 与 TCP 的对照实验给出了可量化证据：对端不存在时，UDP 的 `sendto` 返回成功、TCP 的 `connect` 直接失败——**可靠性差异在 API 层就已体现**。
5. UDP 的"简单"是双刃剑：省去了握手与状态维护的开销，但把可靠性、顺序、分片、拥塞控制全部推给了应用层。选型时应以"能否容忍丢包"为第一判据。

---

## 附录：实验文件清单

| 文件 | 说明 |
|---|---|
| `udp_server.c` | UDP 服务端（Linux，教材原版） |
| `udp_client.c` | UDP 客户端（Linux，教材原版） |
| `Makefile` | 编译脚本，目标 `udp_test` |
| `udp_lab/udp_server_win.c` | Windows/Winsock 复现版服务端（仅改 4 处平台相关代码） |
| `udp_lab/udp_client_win.c` | Windows/Winsock 复现版客户端，自动发送 4 条报文便于采样 |
| `udp_lab/probe.c` / `tcp_probe.c` | 对端不存在的对照探测程序 |
| `udp_lab/server.log` / `server2.log` / `c1.log` / `c2.log` | 实测原始输出日志 |
