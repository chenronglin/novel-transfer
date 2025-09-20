#!/usr/bin/env python3
"""
Celery Worker 管理脚本
支持启动虚拟环境、启动和停止worker功能
适配uv工具和项目正确的队列配置
"""

import sys
import os
import subprocess
import signal
import time
import argparse
from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
VENV_PATH = PROJECT_ROOT / ".venv"
VENV_PYTHON = VENV_PATH / "bin" / "python"
VENV_ACTIVATE = VENV_PATH / "bin" / "activate"
PID_FILE = PROJECT_ROOT / "celery_worker.pid"

# 添加项目路径到Python路径
sys.path.insert(0, str(PROJECT_ROOT))


def check_uv_available():
    """检查uv命令是否可用"""
    try:
        result = subprocess.run(["uv", "--version"], capture_output=True, text=True)
        return result.returncode == 0
    except FileNotFoundError:
        return False


def check_venv():
    """检查虚拟环境是否存在（支持uv和标准venv）"""
    # 首先检查是否有uv工具
    if check_uv_available():
        # 使用uv运行，不需要虚拟环境检查
        return True

    # 检查标准虚拟环境
    if not VENV_PATH.exists():
        print(f"❌ 虚拟环境不存在: {VENV_PATH}")
        print("请先创建虚拟环境或安装uv工具:")
        print(f"  方法1: python -m venv {VENV_PATH}")
        print("  方法2: pip install uv")
        return False

    if not VENV_PYTHON.exists():
        print(f"❌ 虚拟环境Python不存在: {VENV_PYTHON}")
        return False

    return True


def get_worker_pid():
    """获取worker进程ID"""
    if PID_FILE.exists():
        try:
            with open(PID_FILE, "r") as f:
                pid = int(f.read().strip())
            # 检查进程是否还在运行
            try:
                os.kill(pid, 0)  # 发送信号0检查进程是否存在
                return pid
            except (OSError, ProcessLookupError):
                # 进程不存在，删除过期的PID文件
                PID_FILE.unlink()
                return None
        except (ValueError, FileNotFoundError):
            return None
    return None


def is_worker_running():
    """检查worker是否正在运行"""
    pid = get_worker_pid()
    if pid:
        return True

    # 也可以通过进程名检查
    try:
        result = subprocess.run(
            ["pgrep", "-f", "celery.*worker"], capture_output=True, text=True
        )
        return result.returncode == 0 and result.stdout.strip()
    except FileNotFoundError:
        # pgrep命令不存在时的备用方法
        try:
            result = subprocess.run(["ps", "aux"], capture_output=True, text=True)
            return "celery" in result.stdout and "worker" in result.stdout
        except Exception:
            return False


def start_worker(daemon_mode=False):
    """启动Celery Worker"""
    if not check_venv():
        return False

    if is_worker_running():
        print("⚠️  Celery Worker 已在运行")
        if not daemon_mode:
            status_worker()
        return True

    print("🚀 正在启动 Celery Worker...")
    print(f"📁 项目路径: {PROJECT_ROOT}")

    use_uv = check_uv_available()
    if use_uv:
        print("🐍 使用uv工具运行")
    else:
        print(f"🐍 虚拟环境: {VENV_PATH}")

    if daemon_mode:
        print("⚡ 后台模式启动")
    print("-" * 60)

    try:
        # 创建logs目录
        logs_dir = PROJECT_ROOT / "storage/logs"
        logs_dir.mkdir(exist_ok=True)

        # 设置日志文件路径
        log_file = logs_dir / "worker.log"

        # 构建启动命令
        if use_uv:
            # 使用uv运行
            cmd = [
                "nohup",
                "uv",
                "run",
                "celery",
                "-A",
                "app.tasks.celery_app",
                "worker",
                "--loglevel=info",
                "--concurrency=4",
                "--queues=document_processing,knowledge_extraction,translation,postprocessing",
                f"--hostname=worker@{os.uname().nodename}",
                "--max-tasks-per-child=1000",
            ]
        else:
            # 使用虚拟环境
            cmd = [
                "nohup",
                str(VENV_PYTHON),
                "-m",
                "celery",
                "-A",
                "app.tasks.celery_app",
                "worker",
                "--loglevel=info",
                "--concurrency=4",
                "--queues=document_processing,knowledge_extraction,translation,postprocessing",
                f"--hostname=worker@{os.uname().nodename}",
                "--max-tasks-per-child=1000",
            ]

        # 设置环境变量
        env = os.environ.copy()
        env["PYTHONPATH"] = str(PROJECT_ROOT)

        print(f"📋 启动命令: {' '.join(cmd[1:])}")  # 显示命令（不包含nohup）
        print(f"📄 日志文件: {log_file}")

        # 使用nohup启动worker进程，重定向输出到日志文件
        with open(log_file, "a") as log_f:
            process = subprocess.Popen(
                cmd,
                cwd=PROJECT_ROOT,
                env=env,
                stdout=log_f,
                stderr=subprocess.STDOUT,
                start_new_session=True,  # 创建新会话，脱离终端
            )

            # 保存PID到文件
            with open(PID_FILE, "w") as pid_f:
                pid_f.write(str(process.pid))

        print("✅ Celery Worker 已启动为后台进程!")
        print(f"📋 进程ID: {process.pid}")
        print(f"📁 PID文件: {PID_FILE}")
        print(f"📄 日志文件: {log_file}")

        if daemon_mode:
            # 后台模式：简化输出，快速返回
            print("🌟 Worker将持续在后台运行，即使退出终端也不会停止")
            return True
        else:
            # 正常模式：等待验证
            print("🔄 等待Worker就绪...")

            # 等待进程启动并验证
            for i in range(15):  # 等待最多15秒
                time.sleep(1)
                if is_worker_running():
                    print("✅ Celery Worker 启动成功并运行中!")
                    print("\n💡 使用以下命令管理worker:")
                    print("  python scripts/run_worker.py status  # 查看状态")
                    print("  python scripts/run_worker.py stop    # 停止worker")
                    print("  python scripts/run_worker.py logs    # 查看日志")
                    print("\n🌟 Worker将持续在后台运行，即使退出终端也不会停止")
                    return True
                print(f"⏳ 启动中... ({i + 1}/15)")

            print("⚠️  Worker启动超时，请检查日志文件")
            print(f"📄 日志位置: {log_file}")
            return False

    except Exception as e:
        print(f"❌ 启动Worker时发生错误: {e}")
        return False


def stop_worker():
    """停止Celery Worker"""
    if not is_worker_running():
        print("ℹ️  Celery Worker 未在运行")
        return True

    print("⏹️  正在停止 Celery Worker...")

    pid = get_worker_pid()
    if pid:
        try:
            # 先尝试优雅停止 (SIGTERM)
            print(f"📋 向进程 {pid} 发送SIGTERM信号...")
            os.kill(pid, signal.SIGTERM)

            # 等待进程停止
            for i in range(10):  # 最多等待10秒
                time.sleep(1)
                try:
                    os.kill(pid, 0)  # 检查进程是否还存在
                except (OSError, ProcessLookupError):
                    # 进程已停止
                    if PID_FILE.exists():
                        PID_FILE.unlink()
                    print("✅ Celery Worker 已成功停止")
                    return True
                print(f"⏳ 等待进程停止... ({i + 1}/10)")

            # 如果优雅停止失败，强制停止
            print("⚠️  优雅停止超时，强制停止进程...")
            os.kill(pid, signal.SIGKILL)
            time.sleep(1)

            if PID_FILE.exists():
                PID_FILE.unlink()
            print("✅ Celery Worker 已强制停止")
            return True

        except (OSError, ProcessLookupError) as e:
            print(f"❌ 停止进程时出错: {e}")
            # 清理PID文件
            if PID_FILE.exists():
                PID_FILE.unlink()
            return False
    else:
        # 没有PID文件，尝试通过pkill停止
        try:
            subprocess.run(["pkill", "-f", "celery.*worker"], check=False)
            print("✅ Celery Worker 已停止")
            return True
        except FileNotFoundError:
            print("❌ 无法找到pkill命令")
            return False


def restart_worker():
    """重启Celery Worker"""
    print("🔄 正在重启 Celery Worker...")
    stop_worker()
    time.sleep(2)
    return start_worker()


def status_worker():
    """查看Worker状态"""
    print("📊 Celery Worker 状态:")
    print("-" * 40)

    if is_worker_running():
        pid = get_worker_pid()
        print("🟢 状态: 运行中")
        if pid:
            print(f"📋 进程ID: {pid}")
            print(f"📁 PID文件: {PID_FILE}")

        # 显示日志文件信息
        log_file = PROJECT_ROOT / "logs" / "worker.log"
        if log_file.exists():
            print(f"📄 日志文件: {log_file}")
            file_size = log_file.stat().st_size
            print(f"📏 日志大小: {file_size:,} bytes")

        # 尝试获取更详细的进程信息
        try:
            result = subprocess.run(
                ["ps", "-p", str(pid), "-o", "pid,ppid,cmd,etime"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                print("\n进程信息:")
                print(result.stdout)
        except Exception:
            pass

    else:
        print("🔴 状态: 未运行")
        if PID_FILE.exists():
            print(f"⚠️  发现孤立的PID文件: {PID_FILE}")


def show_logs():
    """显示Worker日志"""
    log_file = PROJECT_ROOT / "logs" / "worker.log"
    if not log_file.exists():
        print(f"❌ 日志文件不存在: {log_file}")
        return

    print(f"📄 显示最近50行日志 ({log_file}):")
    print("=" * 60)

    try:
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            # 显示最后50行
            for line in lines[-50:]:
                print(line.rstrip())
    except Exception as e:
        print(f"❌ 读取日志文件失败: {e}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Celery Worker 管理脚本")
    parser.add_argument(
        "action",
        choices=["start", "stop", "restart", "status", "logs"],
        help="要执行的操作",
    )
    parser.add_argument(
        "--daemon", action="store_true", help="后台模式启动，跳过验证等待"
    )

    args = parser.parse_args()

    print("🔧 Celery Worker 管理工具")
    print(f"📁 项目路径: {PROJECT_ROOT}")
    print("=" * 60)

    if args.action == "start":
        success = start_worker(daemon_mode=args.daemon)
        sys.exit(0 if success else 1)

    elif args.action == "stop":
        success = stop_worker()
        sys.exit(0 if success else 1)

    elif args.action == "restart":
        success = restart_worker()
        sys.exit(0 if success else 1)

    elif args.action == "status":
        status_worker()

    elif args.action == "logs":
        show_logs()


if __name__ == "__main__":
    main()
