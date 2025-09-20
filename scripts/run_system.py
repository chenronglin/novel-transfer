#!/usr/bin/env python3
"""
TaskSystem 服务管理脚本
统一管理 FastAPI 服务和 Celery Worker
"""

import os
import shutil
import sys
import subprocess
import time
import argparse
from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _detect_python_binary() -> str:
    """优先使用虚拟环境中的 Python，可回退到当前解释器"""
    venv_dir = PROJECT_ROOT / ".venv"
    if os.name == "nt":
        candidate = venv_dir / "Scripts" / "python.exe"
    else:
        candidate = venv_dir / "bin" / "python"

    if candidate.exists():
        return str(candidate)

    return sys.executable


PYTHON_BIN = _detect_python_binary()


def run_command(command, description="", wait_for_completion=True):
    """运行命令并显示结果"""
    if description:
        print(f"🔧 {description}")

    try:
        if wait_for_completion:
            result = subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                capture_output=False,
                text=True,
            )
            return result.returncode == 0
        else:
            # 对于后台服务，启动后立即返回
            process = subprocess.Popen(
                command,
                cwd=PROJECT_ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            time.sleep(1)
            return process.poll() in (None, 0)
    except Exception as e:
        print(f"❌ 命令执行失败: {e}")
        return False


def start_all(dev_mode=False):
    """启动所有服务"""
    print("🚀 正在启动 NovelTransfer 所有服务...")
    print("=" * 60)

    success_count = 0
    total_services = 2

    # 启动 Celery Worker
    print("1️⃣ 启动 Celery Worker...")
    worker_cmd = [PYTHON_BIN, "scripts/run_worker.py", "start", "--daemon"]
    if run_command(worker_cmd, "启动后台任务处理器"):
        print("✅ Celery Worker 启动成功")
        success_count += 1
    else:
        print("❌ Celery Worker 启动失败")

    print()

    # 启动 FastAPI 服务
    print("2️⃣ 启动 FastAPI 服务...")
    api_cmd = [PYTHON_BIN, "scripts/run_api.py", "start"]
    if not dev_mode:
        api_cmd.append("--prod")
        api_cmd.append("--daemon")  # 生产模式使用daemon模式快速启动

    mode_text = "开发模式" if dev_mode else "生产模式"
    if run_command(api_cmd, f"启动API服务 ({mode_text})"):
        print("✅ FastAPI 服务启动成功")
        success_count += 1
    else:
        print("❌ FastAPI 服务启动失败")

    print()
    print("=" * 60)

    if success_count == total_services:
        print("🎉 所有服务启动成功!")
        print_service_urls()
        print_management_commands()
    else:
        print(f"⚠️  部分服务启动失败 ({success_count}/{total_services})")
        print("请检查错误信息并重新尝试")

    return success_count == total_services


def stop_all():
    """停止所有服务"""
    print("⏹️  正在停止 TaskSystem 所有服务...")
    print("=" * 60)

    success_count = 0
    total_services = 2

    # 停止 FastAPI 服务
    print("1️⃣ 停止 FastAPI 服务...")
    if run_command([PYTHON_BIN, "scripts/run_api.py", "stop"], "停止API服务"):
        print("✅ FastAPI 服务已停止")
        success_count += 1
    else:
        print("❌ FastAPI 服务停止失败")

    print()

    # 停止 Celery Worker
    print("2️⃣ 停止 Celery Worker...")
    if run_command([PYTHON_BIN, "scripts/run_worker.py", "stop"], "停止后台任务处理器"):
        print("✅ Celery Worker 已停止")
        success_count += 1
    else:
        print("❌ Celery Worker 停止失败")

    print()
    print("=" * 60)

    if success_count == total_services:
        print("✅ 所有服务已停止")
    else:
        print(f"⚠️  部分服务停止失败 ({success_count}/{total_services})")

    return success_count == total_services


def restart_all(dev_mode=True):
    """重启所有服务"""
    print("🔄 正在重启 TaskSystem 所有服务...")
    stop_all()
    time.sleep(3)
    return start_all(dev_mode)


def status_all():
    """查看所有服务状态"""
    print("📊 TaskSystem 服务状态总览")
    print("=" * 60)

    # 查看 Celery Worker 状态
    print("1️⃣ Celery Worker 状态:")
    run_command([PYTHON_BIN, "scripts/run_worker.py", "status"])

    print()

    # 查看 FastAPI 服务状态
    print("2️⃣ FastAPI 服务状态:")
    run_command([PYTHON_BIN, "scripts/run_api.py", "status"])

    print()
    print("=" * 60)
    print_service_urls()
    print_management_commands()


def logs_all():
    """查看所有服务日志"""
    print("📄 TaskSystem 服务日志")
    print("=" * 60)

    # Worker 日志
    print("1️⃣ Celery Worker 日志 (最近20行):")
    print("-" * 40)

    worker_log = PROJECT_ROOT / "storage/logs" / "worker.log"
    if worker_log.exists():
        try:
            with open(worker_log, "r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-20:]:
                    print(line.rstrip())
        except Exception as e:
            print(f"❌ 读取Worker日志失败: {e}")
    else:
        print("📝 Worker日志文件不存在")

    print("\n" + "=" * 60)

    # API 日志
    print("2️⃣ FastAPI 服务日志 (最近20行):")
    print("-" * 40)

    api_log = PROJECT_ROOT / "storage/logs" / "api.log"
    if api_log.exists():
        try:
            with open(api_log, "r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-20:]:
                    print(line.rstrip())
        except Exception as e:
            print(f"❌ 读取API日志失败: {e}")
    else:
        print("📝 API日志文件不存在 (开发模式不记录日志文件)")


def print_service_urls():
    """显示服务访问地址"""
    try:
        from app.config import settings
        host = getattr(settings, "api_host", "127.0.0.1")
        port = getattr(settings, "api_port", 8000)
    except ImportError:
        # 导入失败，可能是依赖缺失，静默使用默认值
        host = "127.0.0.1"
        port = 8000
    except Exception:
        # 其他异常，静默使用默认值
        host = "127.0.0.1"
        port = 8000

    print("🌐 服务访问地址:")
    print(f"   📚 API文档: http://{host}:{port}/docs")
    print(f"   🩺 健康检查: http://{host}:{port}/health")
    print(f"   ℹ️  系统信息: http://{host}:{port}/info")


def print_management_commands():
    """显示管理命令提示"""
    print("\n💡 管理命令:")
    print("   python scripts/run_system.py status    # 查看状态")
    print("   python scripts/run_system.py logs      # 查看日志")
    print("   python scripts/run_system.py stop      # 停止服务")
    print("   python scripts/run_system.py restart   # 重启服务")


def check_requirements():
    """检查运行环境"""
    print("🔍 检查运行环境...")

    # 检查虚拟环境
    venv_path = PROJECT_ROOT / ".venv"
    if not venv_path.exists():
        # 支持 uv 运行，无需虚拟环境
        if shutil.which("uv") is None:
            print("❌ 未找到虚拟环境或 uv，请先配置运行环境:")
            print("   方法1: python -m venv .venv && source .venv/bin/activate")
            print("   方法2: pip install uv")
            return False
    else:
        python_path = Path(PYTHON_BIN)
        if not python_path.exists():
            print(f"❌ 虚拟环境Python不存在: {python_path}")
            return False

    # 检查脚本文件
    required_scripts = ["run_api.py", "run_worker.py"]
    for script in required_scripts:
        script_path = SCRIPTS_DIR / script
        if not script_path.exists():
            print(f"❌ 缺少脚本文件: {script_path}")
            return False

    print("✅ 运行环境检查通过")
    return True


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="TaskSystem 服务管理脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python scripts/run_system.py start           # 启动所有服务（开发模式）
  python scripts/run_system.py start --prod    # 启动所有服务（生产模式）
  python scripts/run_system.py status          # 查看服务状态
  python scripts/run_system.py stop            # 停止所有服务
  python scripts/run_system.py restart --prod  # 重启服务（生产模式）
  python scripts/run_system.py logs            # 查看服务日志
        """,
    )

    parser.add_argument(
        "action",
        choices=["start", "stop", "restart", "status", "logs", "check"],
        help="要执行的操作",
    )
    parser.add_argument("--prod", action="store_true", help="使用生产模式（后台运行）")

    args = parser.parse_args()

    print("🏗️  TaskSystem 服务管理工具")
    print(f"📁 项目路径: {PROJECT_ROOT}")
    print("=" * 60)

    # 检查环境（除了check命令）
    if args.action != "check" and not check_requirements():
        sys.exit(1)

    dev_mode = not args.prod

    if args.action == "start":
        success = start_all(dev_mode)
        sys.exit(0 if success else 1)

    elif args.action == "stop":
        success = stop_all()
        sys.exit(0 if success else 1)

    elif args.action == "restart":
        success = restart_all(dev_mode)
        sys.exit(0 if success else 1)

    elif args.action == "status":
        status_all()

    elif args.action == "logs":
        logs_all()

    elif args.action == "check":
        success = check_requirements()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
