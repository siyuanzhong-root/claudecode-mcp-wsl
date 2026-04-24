# Claude Code 通过 MCP 连接 WSL 教程

> 适用场景：Windows 宿主机运行 Claude Code，通过 MCP Bash 工具直接操作 WSL2 Linux 环境
> 实测环境：Windows 11 + WSL2 Ubuntu-22.04 + Claude Code CLI + Git Bash (MINGW64)

---

## 一、环境准备

### 1.1 安装 WSL2

```powershell
# 以管理员身份打开 PowerShell
# 安装 WSL2 并指定 Ubuntu-22.04
wsl --install -d Ubuntu-22.04

# 验证安装
wsl --list --verbose
# 期望输出：
#   NAME            STATE           VERSION
# * Ubuntu-22.04   Running         2
```

### 1.2 确认 WSL 版本为 2

```powershell
# 如果已有旧版 WSL1，升级为 WSL2
wsl --set-version Ubuntu-22.04 2
wsl --set-default-version 2
```

### 1.3 安装 Claude Code CLI

```bash
# 在 Windows 终端（CMD / PowerShell / Git Bash）中安装
npm install -g @anthropic-ai/claude-code

# 验证
claude --version
```

---

## 二、Claude Code 连接 WSL 的原理

Claude Code 在 Windows 上运行时，其内置的 **Bash 工具**会优先检测系统中是否存在 `wsl.exe`。所有发往 WSL 的命令都通过以下形式执行：

```
wsl -d <发行版名称> -- <linux命令>
```

**调用链路：**

```
Claude Code (Windows)
  └─ Bash Tool
       └─ wsl -d Ubuntu-22.04 -- bash -c "<command>"
            └─ Ubuntu-22.04 Linux 环境执行
```

**无需额外配置 MCP Server**，Claude Code 自动将 `wsl` 命令作为 Bash 工具的后端。

---

## 三、基础连接测试

### 3.1 测试 WSL 连通性

在 Git Bash (MINGW64) 或 PowerShell 中，Claude Code 可执行：

```bash
# 测试基本连通
wsl -d Ubuntu-22.04 -- whoami
# 期望输出：siyuanzhong (你的用户名)

# 查看 WSL 内的 Linux 发行版信息
wsl -d Ubuntu-22.04 -- cat /etc/os-release | grep PRETTY_NAME
# 期望输出：PRETTY_NAME="Ubuntu 22.04.x LTS"

# 查看 WSL 当前工作目录
wsl -d Ubuntu-22.04 -- pwd
```

### 3.2 查看 WSL 内的 Docker 信息

```bash
# 查看 Docker 版本
wsl -d Ubuntu-22.04 -- docker --version
# 输出示例：Docker version 29.4.0, build ...

# 查看运行中的容器
wsl -d Ubuntu-22.04 -- docker ps

# 查看所有容器（含已停止）
wsl -d Ubuntu-22.04 -- docker ps -a
```

---

## 四、Docker 权限问题修复

### 4.1 问题现象

```
permission denied while trying to connect to the Docker daemon socket
at unix:///var/run/docker.sock
```

**原因**：当前用户不在 `docker` 用户组，无法访问 Docker socket。

### 4.2 修复步骤

**Step 1 — 以 root 身份将用户加入 docker 组**

```bash
# 必须用 -u root 参数，否则普通用户无权执行 usermod
wsl -d Ubuntu-22.04 -u root -- usermod -aG docker siyuanzhong
# 将 siyuanzhong 替换为你的 WSL 用户名
```

**Step 2 — 完全重启 WSL 使组变更生效**

```bash
# 关闭所有 WSL 实例（等同于重启）
wsl --shutdown

# 等待 2~3 秒后重新打开
wsl -d Ubuntu-22.04 -- echo "WSL 重启成功"
```

**Step 3 — 验证修复结果**

```bash
# 查看用户所在的组（应包含 docker）
wsl -d Ubuntu-22.04 -- groups
# 期望输出包含：... docker ...

# 不加 sudo 直接执行 docker ps（应正常）
wsl -d Ubuntu-22.04 -- docker ps
```

> **注意**：`usermod -aG docker <user>` 的修改是持久化的，重启后不会丢失。但组变更需要**完整重启 WSL**（`wsl --shutdown`）才会生效，单纯关闭终端窗口无效。

---

## 五、文件操作

### 5.1 Windows → WSL 文件传输

```bash
# 基本复制（文件名无特殊字符时）
wsl -d Ubuntu-22.04 -- cp /mnt/e/teamhelper/file.md /home/siyuanzhong/

# 文件名含特殊字符（如 & 符号）时，必须用 bash -c + 单引号包裹
wsl -d Ubuntu-22.04 -- bash -c 'cp "/mnt/e/teamhelper/开放平台&网关体系任务拆分--司源钟.md" "/home/siyuanzhong/"'
```

**为什么要用 `bash -c`？**

| 方式 | 问题 |
|------|------|
| `wsl -- cp "...&..." "..."` | `&` 被 Shell 解释为后台运行操作符，命令拆断 |
| `wsl -- bash -c 'cp "...&..." "..."'` | 单引号内字符串传给 bash 处理，`&` 不被外层 Shell 解释 |

### 5.2 WSL 路径与 Windows 路径对照

| Windows 路径 | WSL 内访问路径 |
|-------------|--------------|
| `C:\Users\siyuanzhong` | `/mnt/c/Users/siyuanzhong` |
| `E:\teamhelper` | `/mnt/e/teamhelper` |
| WSL 用户主目录 | `/home/siyuanzhong` |

```bash
# 在 WSL 内访问 Windows 盘符
wsl -d Ubuntu-22.04 -- ls /mnt/e/teamhelper/

# 查看 WSL 当前工作目录下的文件
wsl -d Ubuntu-22.04 -- ls -la ~/
```

---

## 六、Docker 配置（镜像加速）

### 6.1 配置国内镜像源

```bash
# 以 root 创建/修改 Docker daemon 配置
wsl -d Ubuntu-22.04 -u root -- bash -c 'cat > /etc/docker/daemon.json << EOF
{
  "registry-mirrors": [
    "https://docker.1panel.live",
    "https://hub-mirror.c.163.com",
    "https://mirror.baidubce.com"
  ]
}
EOF'

# 重启 Docker 服务
wsl -d Ubuntu-22.04 -u root -- systemctl restart docker

# 验证配置
wsl -d Ubuntu-22.04 -- docker info | grep -A 5 "Registry Mirrors"
```

### 6.2 查看容器状态

```bash
# 查看所有容器及状态
wsl -d Ubuntu-22.04 -- docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 启动已停止的容器
wsl -d Ubuntu-22.04 -- docker start <容器名>

# 查看容器日志
wsl -d Ubuntu-22.04 -- docker logs --tail 50 <容器名>
```

---

## 七、在 Claude Code 中的使用方式

Claude Code 的 Bash 工具在 Windows 环境下自动识别 WSL，以下是典型用法：

### 7.1 直接在对话中请求操作

```
用户：帮我查看 WSL 里的 Docker 容器状态
Claude：[自动调用 Bash Tool 执行 wsl -d Ubuntu-22.04 -- docker ps]
```

### 7.2 指定特定 WSL 发行版

如果你安装了多个 WSL 发行版（Ubuntu-22.04、Debian 等），Claude Code 执行时需明确指定：

```bash
# 查看所有已安装的发行版
wsl --list --verbose

# 切换默认发行版
wsl --set-default Ubuntu-22.04
```

设置默认发行版后，Claude Code 的 Bash 工具会优先使用默认发行版，也可在对话中明确说明"在 Ubuntu-22.04 中执行"。

### 7.3 执行多步命令

```bash
# 链式命令，使用 && 保证顺序和失败中断
wsl -d Ubuntu-22.04 -- bash -c 'cd /home/siyuanzhong/project && git pull && docker compose up -d'

# 需要输出中间结果时分开执行（Claude Code 会逐步调用）
wsl -d Ubuntu-22.04 -- git -C /home/siyuanzhong/project status
wsl -d Ubuntu-22.04 -- git -C /home/siyuanzhong/project pull
```

---

## 八、SSH 远程服务器连接

Claude Code 本身**不原生支持 SSH 长连接**。如需操作远程服务器，有以下两种方案：

### 方案 A：在 WSL 中使用 SSH（Claude 代为执行）

```bash
# Claude Code 通过 WSL 执行 SSH 命令（适合无交互的单次命令）
wsl -d Ubuntu-22.04 -- ssh user@192.168.1.100 'docker ps'
wsl -d Ubuntu-22.04 -- ssh user@192.168.1.100 'systemctl status nginx'

# 前提：WSL 内的 SSH 密钥已配置免密登录
# 配置免密登录：
wsl -d Ubuntu-22.04 -- bash -c 'ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ""'
wsl -d Ubuntu-22.04 -- bash -c 'ssh-copy-id user@192.168.1.100'
```

### 方案 B：用户手动 SSH 后在终端操作

若需要交互式 SSH 会话（如 `vim`、`top`、需要密码输入），在 Claude Code 对话中输入：

```
! ssh user@192.168.1.100
```

`!` 前缀会在当前会话的终端内直接运行命令，SSH 输出内容直接进入对话上下文。

---

## 九、常见问题排查

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| `permission denied` (Docker) | 用户不在 docker 组 | `usermod -aG docker <user>` + `wsl --shutdown` |
| `&` 导致命令截断 | Shell 特殊字符解析 | 用 `bash -c '...'` 包裹，单引号内文件名加双引号 |
| `wsl: command not found` | Git Bash 路径问题 | 改用 PowerShell 或 CMD，或将 WSL 路径加入 PATH |
| 组变更后 `groups` 仍无 docker | WSL 未完全重启 | 执行 `wsl --shutdown` 而非关闭终端窗口 |
| Docker 镜像拉取超时 | 无法访问 Docker Hub | 配置 `daemon.json` 添加国内镜像源并重启 Docker |
| WSL 内无法访问 Windows 文件 | 挂载未生效 | 确认 `/mnt/c`、`/mnt/e` 等挂载点存在 |

---

## 十、快速参考卡片

```bash
# ====== 连通性测试 ======
wsl -d Ubuntu-22.04 -- whoami
wsl -d Ubuntu-22.04 -- docker ps

# ====== 权限修复 ======
wsl -d Ubuntu-22.04 -u root -- usermod -aG docker $(wsl -d Ubuntu-22.04 -- whoami)
wsl --shutdown

# ====== 文件操作 ======
# 普通文件
wsl -d Ubuntu-22.04 -- cp /mnt/e/path/file.txt ~/
# 含特殊字符的文件名
wsl -d Ubuntu-22.04 -- bash -c 'cp "/mnt/e/path/含&特殊字符.txt" ~/'

# ====== Docker 操作 ======
wsl -d Ubuntu-22.04 -- docker ps -a
wsl -d Ubuntu-22.04 -- docker start <name>
wsl -d Ubuntu-22.04 -- docker logs --tail 100 <name>

# ====== WSL 管理 ======
wsl --list --verbose          # 列出所有发行版
wsl --shutdown                # 关闭所有实例
wsl --set-default Ubuntu-22.04  # 设置默认发行版
```
