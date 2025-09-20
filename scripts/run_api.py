#!/usr/bin/env python3
"""
FastAPI 服务管理脚本
支持启动虚拟环境、启动和停止API服务功能
"""

import sys
import os
import subprocess
import signal
import time
import argparse
from pathlib import Path

# 可选导入requests（用于健康检查）
try:
    import requests

    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
VENV_PATH = PROJECT_ROOT / ".venv"
VENV_PYTHON = VENV_PATH / "bin" / "python"
VENV_ACTIVATE = VENV_PATH / "bin" / "activate"
PID_FILE = PROJECT_ROOT / "fastapi_server.pid"

# 添加项目路径到Python路径
sys.path.insert(0, str(PROJECT_ROOT))


def check_venv():
    """检查虚拟环境是否存在"""
    if not VENV_PATH.exists():
        print(f"❌ 虚拟环境不存在: {VENV_PATH}")
        print("请先创建虚拟环境:")
        print(f"  python -m venv {VENV_PATH}")
        return False

    if not VENV_PYTHON.exists():
        print(f"❌ 虚拟环境Python不存在: {VENV_PYTHON}")
        return False

    return True


def get_server_pid():
    """获取API服务器进程ID"""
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


def is_server_running():
    """检查API服务器是否正在运行"""
    pid = get_server_pid()
    if pid:
        return True

    # 也可以通过进程名检查
    try:
        result = subprocess.run(
            ["pgrep", "-f", "uvicorn.*app.main:app"], capture_output=True, text=True
        )
        return result.returncode == 0 and result.stdout.strip()
    except FileNotFoundError:
        # pgrep命令不存在时的备用方法
        try:
            result = subprocess.run(["ps", "aux"], capture_output=True, text=True)
            return "uvicorn" in result.stdout and "app.main:app" in result.stdout
        except Exception:
            return False


def check_server_health(host="127.0.0.1", port=8000, timeout=5):
    """检查服务器健康状态"""
    if not HAS_REQUESTS:
        return False

    try:
        response = requests.get(f"http://{host}:{port}/health", timeout=timeout)
        return response.status_code == 200
    except Exception:
        return False


def get_api_config():
    """获取API配置"""
    try:
        # 使用虚拟环境的Python执行配置加载，避免依赖问题
        import subprocess

        # 构建获取配置的Python脚本
        config_script = f"""
import sys
sys.path.insert(0, "{PROJECT_ROOT}")
try:
    from app.config import settings
    config = {{
        "host": settings.api_host,
        "port": settings.api_port,
        "log_level": settings.log_level.lower(),
        "project_name": settings.project_name,
        "version": settings.version
    }}
    print(repr(config))
except Exception as e:
    print("ERROR:" + str(e))
"""

        # 使用虚拟环境的Python执行配置加载
        result = subprocess.run(
            [str(VENV_PYTHON), "-c", config_script],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
        )

        if result.returncode == 0 and not result.stdout.startswith("ERROR:"):
            # 解析输出的配置字典
            config_str = result.stdout.strip()
            config = eval(config_str)  # 安全的，因为是我们自己生成的repr
            return config
        else:
            # 执行失败，记录错误信息
            error_msg = (
                result.stdout if result.stdout.startswith("ERROR:") else result.stderr
            )
            print(f"⚠️  虚拟环境配置加载失败: {error_msg}")

    except Exception as e:
        print(f"⚠️  配置加载过程异常: {e}")

    # 返回默认配置
    print("📋 使用默认配置")
    return {
        "host": "127.0.0.1",
        "port": 8000,
        "log_level": "info",
        "project_name": "小说翻译任务队列系统",
        "version": "1.0.0",
    }


def start_server(dev_mode=True, daemon_mode=False):
    """启动FastAPI服务器"""
    if not check_venv():
        return False

    if is_server_running():
        print("⚠️  FastAPI 服务器已在运行")
        status_server()
        return True

    config = get_api_config()

    print("🚀 正在启动 FastAPI 服务器...")
    print(f"📁 项目路径: {PROJECT_ROOT}")
    print(f"🐍 虚拟环境: {VENV_PATH}")
    print(f"📋 项目名称: {config['project_name']}")
    print(f"📌 版本: {config['version']}")
    print(f"🌐 监听地址: {config['host']}:{config['port']}")
    print(f"📚 API文档: http://{config['host']}:{config['port']}/docs")
    print(f"🔧 模式: {'开发模式' if dev_mode else '生产模式'}")
    print("-" * 60)

    try:
        # 创建logs目录
        logs_dir = PROJECT_ROOT / "storage/logs"
        logs_dir.mkdir(exist_ok=True)

        if dev_mode:
            # 开发模式：前台运行，支持热重载
            print("🔥 开发模式启动中...")
            print("按 Ctrl+C 停止服务器")
            print("=" * 60)

            # 设置环境变量
            env = os.environ.copy()
            env["PYTHONPATH"] = str(PROJECT_ROOT)

            # 开发模式直接运行，不后台化
            cmd = [
                str(VENV_PYTHON),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                config["host"],
                "--port",
                str(config["port"]),
                "--reload",
                "--reload-dir",
                str(PROJECT_ROOT / "app"),
                "--log-level",
                config["log_level"],
                "--access-log",
            ]

            # 直接运行，不返回（阻塞式）
            try:
                subprocess.run(cmd, cwd=PROJECT_ROOT, env=env)
                return True
            except KeyboardInterrupt:
                print("\n🛑 服务器已停止")
                return True

        else:
            # 生产模式：使用nohup后台运行
            print("🏭 生产模式启动中...")

            # 设置日志文件路径
            log_file = logs_dir / "api.log"

            # 构建nohup启动命令
            cmd = [
                "nohup",
                str(VENV_PYTHON),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                config["host"],
                "--port",
                str(config["port"]),
                "--log-level",
                config["log_level"],
                "--access-log",
                "--workers",
                "4",  # 生产模式使用多个worker
            ]

            # 设置环境变量
            env = os.environ.copy()
            env["PYTHONPATH"] = str(PROJECT_ROOT)

            # 使用nohup启动后台进程，重定向输出到日志文件
            with open(log_file, "a") as log_f:
                process = subprocess.Popen(
                    cmd,
                    cwd=PROJECT_ROOT,
                    env=env,
                    stdout=log_f,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,  # 创建新会话，脱离终端
                )

                # 保存PID
                with open(PID_FILE, "w") as pid_f:
                    pid_f.write(str(process.pid))

                print("✅ FastAPI 服务器已启动为后台进程!")
                print(f"📋 进程ID: {process.pid}")
                print(f"📁 PID文件: {PID_FILE}")
                print(f"📄 日志文件: {log_file}")

                if daemon_mode:
                    # 后台模式：简化输出，快速返回
                    print("🌟 API服务将持续在后台运行，即使退出终端也不会停止")
                    return True
                else:
                    # 正常模式：等待验证
                    print("🔄 等待服务器就绪...")

                    # 等待服务器启动
                    for i in range(30):  # 最多等待30秒
                        time.sleep(1)
                        if check_server_health(config["host"], config["port"]):
                            print("✅ 服务器健康检查通过!")
                            print(
                                f"🌐 服务地址: http://{config['host']}:{config['port']}"
                            )
                            print(
                                f"📚 API文档: http://{config['host']}:{config['port']}/docs"
                            )
                            print(
                                f"📊 状态监控: http://{config['host']}:{config['port']}/health"
                            )
                            print("\n💡 使用以下命令管理服务:")
                            print("  python scripts/run_api.py status  # 查看状态")
                            print("  python scripts/run_api.py stop    # 停止服务")
                            print("  python scripts/run_api.py logs    # 查看日志")
                            print(
                                "\n🌟 API服务将持续在后台运行，即使退出终端也不会停止"
                            )
                            return True
                        print(f"⏳ 等待中... ({i + 1}/30)")

                    print("⚠️  服务器启动超时，请检查日志")
                    print(f"📄 日志位置: {log_file}")
                    return False

    except Exception as e:
        print(f"❌ 启动服务器时发生错误: {e}")
        return False


def stop_server():
    """停止FastAPI服务器"""
    if not is_server_running():
        print("ℹ️  FastAPI 服务器未在运行")
        return True

    print("⏹️  正在停止 FastAPI 服务器...")

    pid = get_server_pid()
    if pid:
        try:
            # 先尝试优雅停止 (SIGTERM)
            print(f"📋 向进程 {pid} 发送SIGTERM信号...")
            os.kill(pid, signal.SIGTERM)

            # 等待进程停止
            for i in range(15):  # 最多等待15秒
                time.sleep(1)
                try:
                    os.kill(pid, 0)  # 检查进程是否还存在
                except (OSError, ProcessLookupError):
                    # 进程已停止
                    if PID_FILE.exists():
                        PID_FILE.unlink()
                    print("✅ FastAPI 服务器已成功停止")
                    return True
                print(f"⏳ 等待进程停止... ({i + 1}/15)")

            # 如果优雅停止失败，强制停止
            print("⚠️  优雅停止超时，强制停止进程...")
            os.kill(pid, signal.SIGKILL)
            time.sleep(1)

            if PID_FILE.exists():
                PID_FILE.unlink()
            print("✅ FastAPI 服务器已强制停止")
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
            subprocess.run(["pkill", "-f", "uvicorn.*app.main:app"], check=False)
            print("✅ FastAPI 服务器已停止")
            return True
        except FileNotFoundError:
            print("❌ 无法找到pkill命令")
            return False


def restart_server(dev_mode=True):
    """重启FastAPI服务器"""
    print("🔄 正在重启 FastAPI 服务器...")
    stop_server()
    time.sleep(3)
    return start_server(dev_mode)


def status_server():
    """查看服务器状态"""
    config = get_api_config()

    print("📊 FastAPI 服务器状态:")
    print("-" * 40)

    if is_server_running():
        pid = get_server_pid()
        print("🟢 状态: 运行中")
        if pid:
            print(f"📋 进程ID: {pid}")
            print(f"📁 PID文件: {PID_FILE}")

        print(f"🌐 服务地址: http://{config['host']}:{config['port']}")
        print(f"📚 API文档: http://{config['host']}:{config['port']}/docs")

        # 健康检查
        if HAS_REQUESTS and check_server_health(config["host"], config["port"]):
            print("💚 健康状态: 正常")
        elif HAS_REQUESTS:
            print("💔 健康状态: 异常 (无法连接)")
        else:
            print("⚠️  健康状态: 无法检查 (缺少requests模块)")

        # 显示日志文件信息
        log_file = PROJECT_ROOT / "logs" / "api.log"
        if log_file.exists():
            print(f"📄 日志文件: {log_file}")
            file_size = log_file.stat().st_size
            print(f"📏 日志大小: {file_size:,} bytes")

        # 尝试获取更详细的进程信息
        if pid:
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
    """显示服务器日志"""
    log_file = PROJECT_ROOT / "logs" / "api.log"
    if not log_file.exists():
        print(f"❌ 日志文件不存在: {log_file}")
        print("💡 提示: 只有生产模式才会记录日志文件")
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


def test_api():
    """测试API连接"""
    if not HAS_REQUESTS:
        print("❌ requests模块未安装，无法进行API测试")
        print("请安装requests模块: pip install requests")
        return

    config = get_api_config()

    print("🧪 测试API连接...")
    print(f"🌐 目标地址: http://{config['host']}:{config['port']}")
    print("-" * 40)

    # 测试健康检查端点
    try:
        response = requests.get(
            f"http://{config['host']}:{config['port']}/health", timeout=10
        )
        if response.status_code == 200:
            print("✅ 健康检查: 通过")
            data = response.json()
            print(f"📊 响应数据: {data}")
        else:
            print(f"❌ 健康检查: 失败 (状态码: {response.status_code})")
    except requests.RequestException as e:
        print(f"❌ 健康检查: 连接失败 ({e})")

    # 测试API文档
    try:
        response = requests.get(
            f"http://{config['host']}:{config['port']}/docs", timeout=10
        )
        if response.status_code == 200:
            print("✅ API文档: 可访问")
        else:
            print(f"❌ API文档: 失败 (状态码: {response.status_code})")
    except requests.RequestException as e:
        print(f"❌ API文档: 连接失败 ({e})")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="FastAPI 服务管理脚本")
    parser.add_argument(
        "action",
        choices=["start", "stop", "restart", "status", "logs", "test"],
        help="要执行的操作",
    )
    parser.add_argument(
        "--prod", action="store_true", help="使用生产模式（后台运行，多worker）"
    )
    parser.add_argument(
        "--daemon", action="store_true", help="后台模式启动，跳过健康检查等待"
    )

    args = parser.parse_args()

    print("🔧 FastAPI 服务管理工具")
    print(f"📁 项目路径: {PROJECT_ROOT}")
    print("=" * 60)

    dev_mode = not args.prod

    if args.action == "start":
        success = start_server(dev_mode, daemon_mode=args.daemon)
        sys.exit(0 if success else 1)

    elif args.action == "stop":
        success = stop_server()
        sys.exit(0 if success else 1)

    elif args.action == "restart":
        success = restart_server(dev_mode)
        sys.exit(0 if success else 1)

    elif args.action == "status":
        status_server()

    elif args.action == "logs":
        show_logs()

    elif args.action == "test":
        test_api()


if __name__ == "__main__":
    main()
