#!/usr/bin/env python3
"""WSL Operations MCP Server — command execution, file ops, and DevOps tools."""

import os
import subprocess
from pathlib import Path
from typing import Optional

from fastmcp import FastMCP

mcp = FastMCP("wsl-ops", description="WSL 运维服务：命令执行、文件操作、服务管理")


# ─── 核心：通用命令执行 ───────────────────────────────────────────────────────

@mcp.tool()
def execute_command(
    command: str,
    cwd: Optional[str] = None,
    timeout: int = 60,
) -> dict:
    """在 WSL 中执行任意 shell 命令，返回 stdout、stderr 和退出码。

    command: 要执行的 shell 命令（支持管道、重定向等）
    cwd: 工作目录（可选，默认当前目录）
    timeout: 超时秒数（默认 60）
    """
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=timeout,
            env={**os.environ, "TERM": "xterm-256color"},
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.returncode,
            "success": result.returncode == 0,
        }
    except subprocess.TimeoutExpired:
        return {"error": f"命令超时（{timeout}s）", "exit_code": -1, "success": False}
    except Exception as e:
        return {"error": str(e), "exit_code": -1, "success": False}


# ─── 文件操作 ─────────────────────────────────────────────────────────────────

@mcp.tool()
def read_file(path: str) -> str:
    """读取 WSL 文件系统中的文件内容。支持 ~ 路径展开。"""
    return Path(path).expanduser().read_text(encoding="utf-8")


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """向 WSL 文件系统写入文件（自动创建父目录）。支持 ~ 路径展开。"""
    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"已写入 {len(content)} 字节到 {p}"


@mcp.tool()
def list_directory(path: str = ".", show_hidden: bool = False) -> list:
    """列出目录内容，返回文件名、类型和大小。支持 ~ 路径展开。"""
    p = Path(path).expanduser()
    entries = []
    for item in sorted(p.iterdir()):
        if not show_hidden and item.name.startswith("."):
            continue
        try:
            stat = item.stat()
            entries.append({
                "name": item.name,
                "type": "dir" if item.is_dir() else "file",
                "size": stat.st_size if item.is_file() else None,
                "path": str(item),
            })
        except PermissionError:
            entries.append({"name": item.name, "type": "unknown", "error": "permission denied"})
    return entries


# ─── 系统信息 ─────────────────────────────────────────────────────────────────

@mcp.tool()
def get_system_info() -> dict:
    """获取系统资源使用情况：CPU、内存、磁盘。"""
    def run(cmd):
        return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()

    return {
        "cpu": run("top -bn1 | grep 'Cpu(s)' | awk '{print $2\"%\"}'"),
        "memory": run("free -h | awk 'NR==2{printf \"total:%s used:%s free:%s\", $2,$3,$4}'"),
        "disk": run("df -h / | awk 'NR==2{printf \"total:%s used:%s free:%s use%%:%s\", $2,$3,$4,$5}'"),
        "uptime": run("uptime -p"),
        "hostname": run("hostname"),
        "kernel": run("uname -r"),
    }


@mcp.tool()
def list_processes(filter_name: Optional[str] = None, top_n: int = 20) -> str:
    """列出进程列表。filter_name 可按名称过滤，top_n 限制返回数量。"""
    cmd = "ps aux --sort=-%cpu"
    if filter_name:
        cmd += f" | grep {filter_name} | grep -v grep"
    cmd += f" | head -{top_n + 1}"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return result.stdout


# ─── 日志查看 ─────────────────────────────────────────────────────────────────

@mcp.tool()
def tail_log(path: str, lines: int = 100) -> str:
    """查看日志文件最后 N 行。支持 ~ 路径展开和 /var/log 系统日志。"""
    expanded = str(Path(path).expanduser())
    result = subprocess.run(
        f"tail -n {lines} {expanded}",
        shell=True, capture_output=True, text=True
    )
    return result.stdout or result.stderr


@mcp.tool()
def search_log(path: str, pattern: str, lines_context: int = 3) -> str:
    """在日志文件中搜索匹配模式，返回匹配行及上下文。"""
    expanded = str(Path(path).expanduser())
    result = subprocess.run(
        f"grep -n -C {lines_context} '{pattern}' {expanded} | tail -200",
        shell=True, capture_output=True, text=True
    )
    return result.stdout or "无匹配结果"


# ─── 服务管理 ─────────────────────────────────────────────────────────────────

@mcp.tool()
def check_service(service_name: str) -> dict:
    """检查 systemd 服务或 Docker 容器的运行状态（自动识别类型）。"""
    results = {}

    # systemd
    r = subprocess.run(
        f"systemctl status {service_name} 2>&1 | head -20",
        shell=True, capture_output=True, text=True
    )
    results["systemd"] = {
        "output": r.stdout,
        "active": "active (running)" in r.stdout,
    }

    # docker
    r = subprocess.run(
        f"docker ps -a --filter name=^{service_name}$ --format '{{{{.Names}}}}\t{{{{.Status}}}}\t{{{{.Ports}}}}'",
        shell=True, capture_output=True, text=True
    )
    results["docker"] = {
        "output": r.stdout.strip(),
        "found": bool(r.stdout.strip()),
    }

    return results


# ─── Docker / Compose ────────────────────────────────────────────────────────

@mcp.tool()
def docker_compose(
    compose_file: str,
    action: str,
    services: Optional[list] = None,
) -> dict:
    """执行 docker compose 操作。

    compose_file: compose 文件路径
    action: up | down | restart | logs | ps | pull | build
    services: 可选，指定操作的服务名列表（为空则操作所有服务）
    """
    allowed = {"up", "down", "restart", "logs", "ps", "pull", "build"}
    if action not in allowed:
        return {"error": f"action 须为: {allowed}"}

    svc_str = " ".join(services) if services else ""
    flags = "-d" if action == "up" else ""
    cmd = f"docker compose -f {compose_file} {action} {flags} {svc_str}".strip()

    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=180)
    return {
        "command": cmd,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exit_code": result.returncode,
        "success": result.returncode == 0,
    }


@mcp.tool()
def docker_exec(container: str, command: str) -> dict:
    """在运行中的 Docker 容器内执行命令。"""
    result = subprocess.run(
        f"docker exec {container} sh -c '{command}'",
        shell=True, capture_output=True, text=True, timeout=30
    )
    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exit_code": result.returncode,
    }


# ─── 网络诊断 ─────────────────────────────────────────────────────────────────

@mcp.tool()
def check_port(host: str, port: int) -> dict:
    """检查指定主机端口是否可达。"""
    result = subprocess.run(
        f"timeout 3 bash -c 'cat < /dev/null > /dev/tcp/{host}/{port}' 2>&1",
        shell=True, capture_output=True, text=True
    )
    open_ = result.returncode == 0
    return {"host": host, "port": port, "open": open_, "status": "open" if open_ else "closed/filtered"}


@mcp.tool()
def check_network() -> dict:
    """检查网络连通性：DNS、公网访问、本地端口监听。"""
    def run(cmd):
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return r.stdout.strip() or r.stderr.strip()

    return {
        "listening_ports": run("ss -tlnp | tail -30"),
        "default_route": run("ip route | grep default"),
        "dns": run("cat /etc/resolv.conf | grep nameserver"),
        "ping_test": run("ping -c 2 -W 2 8.8.8.8 2>&1 | tail -3"),
    }


if __name__ == "__main__":
    mcp.run()
