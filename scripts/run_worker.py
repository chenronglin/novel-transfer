#!/usr/bin/env python3
"""
Celery Worker 管理腳本
現在支援根據任務長短拆分兩組 Worker：
- fast：document_processing、postprocessing（短任務，秒級響應）
- slow：knowledge_extraction、translation（長任務，可達數小時）
可單獨啟停指定 profile，便於資源調度
"""

import argparse
import json
import os
import platform
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

# 專案基本路徑
PROJECT_ROOT = Path(__file__).parent.parent
VENV_PATH = PROJECT_ROOT / ".venv"
VENV_PYTHON = VENV_PATH / "bin" / "python"
PID_FILE = PROJECT_ROOT / "celery_worker.pid"
LOGS_DIR = PROJECT_ROOT / "storage" / "logs"
CELERY_APP = "app.tasks.celery_app"
NODE_NAME = platform.node() or "local"

# 將專案加入 Python 路徑
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@dataclass(frozen=True)
class WorkerProfile:
    """Worker 配置模型"""

    name: str
    description: str
    queues: List[str]
    concurrency: int
    max_tasks_per_child: int
    soft_time_limit: Optional[int] = None
    time_limit: Optional[int] = None
    prefetch_multiplier: Optional[int] = None

    @property
    def log_file(self) -> Path:
        """對應的日誌文件"""
        return LOGS_DIR / f"worker_{self.name}.log"

    @property
    def hostname(self) -> str:
        """Celery 節點名稱"""
        return f"{self.name}@{NODE_NAME}"


WORKER_PROFILES: Dict[str, WorkerProfile] = {
    "fast": WorkerProfile(
        name="fast",
        description="短任務隊列（document_processing, postprocessing）",
        queues=["document_processing", "postprocessing"],
        concurrency=4,
        max_tasks_per_child=400,
        soft_time_limit=120,
        time_limit=180,
        prefetch_multiplier=4,
    ),
    "slow": WorkerProfile(
        name="slow",
        description="長任務隊列（knowledge_extraction, translation）",
        queues=["knowledge_extraction", "translation"],
        concurrency=16,
        max_tasks_per_child=5,
        soft_time_limit=28800,  # 8 小時
        time_limit=29400,  # 再預留 10 分鐘處理收尾
        prefetch_multiplier=1,
    ),
}


def check_uv_available() -> bool:
    """檢查 uv 命令是否可用"""
    try:
        result = subprocess.run(["uv", "--version"], capture_output=True, text=True)
        return result.returncode == 0
    except FileNotFoundError:
        return False


def check_venv() -> bool:
    """檢查虛擬環境或 uv 是否就緒"""
    if check_uv_available():
        return True

    if not VENV_PYTHON.exists():
        print("❌ 未找到虛擬環境，請執行 `uv venv` 或 `python -m venv .venv`")
        return False
    return True


def load_pid_map() -> Dict[str, int]:
    """讀取 PID 映射，兼容舊版單 PID 格式"""
    if not PID_FILE.exists():
        return {}

    try:
        content = PID_FILE.read_text(encoding="utf-8").strip()
        if not content:
            return {}
        data = json.loads(content)
        if isinstance(data, dict):
            clean: Dict[str, int] = {}
            for key, value in data.items():
                try:
                    clean[key] = int(value)
                except (TypeError, ValueError):
                    continue
            return clean
    except json.JSONDecodeError:
        # 舊格式僅保存單個 PID
        try:
            legacy_pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            return {"legacy": legacy_pid}
        except (ValueError, OSError):
            return {}
    except OSError:
        return {}
    return {}


def save_pid_map(pid_map: Dict[str, int]) -> None:
    """保存 PID 映射（空映射則刪除文件）"""
    if pid_map:
        PID_FILE.write_text(
            json.dumps(pid_map, indent=2, sort_keys=True),
            encoding="utf-8",
        )
    else:
        try:
            PID_FILE.unlink()
        except FileNotFoundError:
            pass


def set_worker_pid(profile_name: str, pid: int) -> None:
    """記錄指定 profile 的 PID"""
    pid_map = load_pid_map()
    pid_map[profile_name] = pid
    save_pid_map(pid_map)


def remove_worker_pid(profile_name: str) -> None:
    """清理指定 profile 的 PID"""
    pid_map = load_pid_map()
    if profile_name in pid_map:
        pid_map.pop(profile_name, None)
        save_pid_map(pid_map)


def is_pid_active(pid: int) -> bool:
    """檢查 PID 是否仍在運行"""
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


def find_pid_by_hostname(hostname: str) -> Optional[int]:
    """透過節點名稱尋找 Celery 進程（當 PID 文件缺失時）"""
    try:
        result = subprocess.run(
            ["pgrep", "-f", hostname],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None

    if result.returncode != 0:
        return None

    line = result.stdout.strip().splitlines()
    if not line:
        return None

    try:
        return int(line[0])
    except ValueError:
        return None


def get_worker_pid(profile_name: str) -> Optional[int]:
    """獲取 profile 對應的 PID，順便清理失效記錄"""
    pid_map = load_pid_map()
    pid = pid_map.get(profile_name)

    if pid and is_pid_active(pid):
        return pid

    # 清理失效 PID
    if pid:
        pid_map.pop(profile_name, None)
        save_pid_map(pid_map)

    profile = WORKER_PROFILES.get(profile_name)
    if profile:
        fallback_pid = find_pid_by_hostname(profile.hostname)
        if fallback_pid:
            set_worker_pid(profile_name, fallback_pid)
            return fallback_pid

    return None


def is_worker_running(profile_name: str) -> bool:
    """判斷指定 profile 的 worker 是否運行"""
    return get_worker_pid(profile_name) is not None


def resolve_profiles(target: Optional[str], include_unknown: bool) -> List[str]:
    """根據使用者輸入決定要操作的 profile 列表"""
    if target and target != "all":
        return [target]

    names = list(WORKER_PROFILES.keys())
    if include_unknown:
        pid_map = load_pid_map()
        for extra in pid_map.keys():
            if extra not in WORKER_PROFILES and extra not in names:
                names.append(extra)
    return names


def start_worker(profiles: List[str], daemon_mode: bool = False) -> bool:
    """啟動多個 profile 的 Worker"""
    if not profiles:
        print("⚠️  未指定任何 profile，無需啟動")
        return False

    if not check_venv():
        return False

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    use_uv = check_uv_available()

    print("🚀 正在啟動 Celery Worker ...")
    print(f"📁 專案路徑: {PROJECT_ROOT}")
    print(f"📄 PID 記錄: {PID_FILE}")
    print(f"🐍 運行方式: {'uv run' if use_uv else VENV_PYTHON}")
    print("-" * 60)

    overall_success = True
    for name in profiles:
        profile = WORKER_PROFILES.get(name)
        if not profile:
            print(f"⚠️  未知的 profile: {name}，略過")
            overall_success = False
            continue

        if is_worker_running(name):
            print(f"ℹ️  {name} worker 已在運行，跳過啟動")
            continue

        success = start_single_worker(profile, use_uv, daemon_mode)
        overall_success = overall_success and success

    return overall_success


def start_single_worker(profile: WorkerProfile, use_uv: bool, daemon_mode: bool) -> bool:
    """啟動單個 worker profile"""
    log_file = profile.log_file
    hostname = profile.hostname

    if use_uv:
        worker_cmd = [
            "uv",
            "run",
            "celery",
            "-A",
            CELERY_APP,
            "worker",
        ]
    else:
        worker_cmd = [
            str(VENV_PYTHON),
            "-m",
            "celery",
            "-A",
            CELERY_APP,
            "worker",
        ]

    worker_cmd.extend(
        [
            "--loglevel=info",
            f"--concurrency={profile.concurrency}",
            f"--queues={','.join(profile.queues)}",
            f"--hostname={hostname}",
            f"--max-tasks-per-child={profile.max_tasks_per_child}",
        ]
    )

    if profile.prefetch_multiplier is not None:
        worker_cmd.append(f"--prefetch-multiplier={profile.prefetch_multiplier}")
    if profile.soft_time_limit is not None:
        worker_cmd.append(f"--soft-time-limit={profile.soft_time_limit}")
    if profile.time_limit is not None:
        worker_cmd.append(f"--time-limit={profile.time_limit}")

    cmd = ["nohup", *worker_cmd]

    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    print(f"🧩 Profile: {profile.name} | {profile.description}")
    print(f"   📋 命令: {' '.join(worker_cmd)}")
    print(f"   📄 日誌: {log_file}")

    try:
        with open(log_file, "a", encoding="utf-8") as log_f:
            process = subprocess.Popen(
                cmd,
                cwd=PROJECT_ROOT,
                env=env,
                stdout=log_f,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        set_worker_pid(profile.name, process.pid)
    except OSError as exc:
        print(f"❌ 無法啟動 {profile.name} worker: {exc}")
        return False

    print(f"   ✅ 已啟動，PID: {process.pid}")

    if daemon_mode:
        print("   🌙 daemon 模式，跳過啟動驗證")
        return True

    for i in range(15):
        time.sleep(1)
        if is_worker_running(profile.name):
            print("   🟢 啟動完成，開始處理任務")
            return True
        print(f"   ⏳ 等待中的 {i + 1}/15 ...")

    print(f"   ⚠️  {profile.name} 啟動超時，請檢查日誌")
    return False


def stop_worker(profiles: List[str]) -> bool:
    """停止多個 profile"""
    if not profiles:
        print("ℹ️  無需停止，沒有匹配的 profile")
        return True

    overall = True
    for name in profiles:
        success = stop_single_worker(name)
        overall = overall and success
    return overall


def stop_single_worker(profile_name: str) -> bool:
    """停止指定 profile"""
    pid = get_worker_pid(profile_name)
    profile = WORKER_PROFILES.get(profile_name)
    display_name = f"{profile_name} ({profile.description})" if profile else profile_name

    if not pid:
        print(f"ℹ️  {display_name} worker 未在運行")
        return True

    print(f"⏹️  正在停止 {display_name} worker (PID {pid})")

    try:
        os.kill(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError) as exc:
        print(f"⚠️  無法發送 SIGTERM: {exc}，直接清理 PID")
        remove_worker_pid(profile_name)
        return False

    for i in range(10):
        time.sleep(1)
        if not is_pid_active(pid):
            remove_worker_pid(profile_name)
            print("✅ 已優雅停止")
            return True
        print(f"   ⏳ 等待進程結束 ({i + 1}/10)")

    try:
        print("⚠️  優雅停止超時，發送 SIGKILL")
        os.kill(pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass

    remove_worker_pid(profile_name)
    print("✅ 已強制停止")
    return True


def restart_worker(
    stop_profiles: List[str], start_profiles: List[str], daemon_mode: bool
) -> bool:
    """重啟指定 profile"""
    stop_success = stop_worker(stop_profiles)
    time.sleep(2)
    start_success = start_worker(
        [p for p in start_profiles if p in WORKER_PROFILES],
        daemon_mode=daemon_mode,
    )
    return stop_success and start_success


def get_log_file(profile_name: str) -> Path:
    """取得 profile 對應的日誌路徑"""
    profile = WORKER_PROFILES.get(profile_name)
    if profile:
        return profile.log_file
    # 兼容舊版單 worker 日誌
    if profile_name == "legacy":
        return LOGS_DIR / "worker.log"
    return LOGS_DIR / f"worker_{profile_name}.log"


def status_worker(profiles: List[str]) -> None:
    """顯示 worker 狀態"""
    print("📊 Celery Worker 狀態總覽")
    print("-" * 60)
    if not profiles:
        print("ℹ️  沒有可顯示的 profile")
        return

    for name in profiles:
        profile = WORKER_PROFILES.get(name)
        pid = get_worker_pid(name)
        print(f"🔸 Profile: {name} ({profile.description if profile else '歷史進程'})")
        if pid:
            print("   🟢 狀態: 運行中")
            print(f"   📋 PID: {pid}")
            log_file = get_log_file(name)
            print(f"   📄 日誌: {log_file}")
            if profile:
                print(f"   🎯 隊列: {', '.join(profile.queues)}")
                print(f"   👥 併發: {profile.concurrency}")
            try:
                result = subprocess.run(
                    ["ps", "-p", str(pid), "-o", "pid,ppid,cmd,etime"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if result.returncode == 0 and result.stdout.strip():
                    print(result.stdout.strip())
            except Exception:
                pass
        else:
            print("   🔴 狀態: 未運行")

        print("-" * 60)


def show_logs(profiles: List[str]) -> None:
    """展示各 profile 的最近日誌"""
    if not profiles:
        print("ℹ️  沒有可顯示的 profile")
        return

    for name in profiles:
        log_file = get_log_file(name)
        print(f"📄 {name} 日誌 ({log_file}) - 最近 50 行")
        print("=" * 60)
        if not log_file.exists():
            print("❌ 日誌文件不存在")
            print("=" * 60)
            continue

        try:
            with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except OSError as exc:
            print(f"❌ 無法讀取日誌: {exc}")
            print("=" * 60)
            continue

        for line in lines[-50:]:
            print(line.rstrip())
        print("=" * 60)


def main() -> None:
    """命令列入口"""
    parser = argparse.ArgumentParser(description="Celery Worker 管理腳本")
    parser.add_argument(
        "action",
        choices=["start", "stop", "restart", "status", "logs"],
        help="要執行的動作",
    )
    parser.add_argument(
        "--daemon",
        action="store_true",
        help="後台啟動，不等待 worker 檢查（僅 start/restart 使用）",
    )
    parser.add_argument(
        "--profile",
        choices=["all", *WORKER_PROFILES.keys()],
        default="all",
        help="指定要操作的 worker profile",
    )
    args = parser.parse_args()

    print("🔧 Celery Worker 管理工具")
    print(f"📁 專案路徑: {PROJECT_ROOT}")
    print("=" * 60)

    if args.action == "start":
        profiles = resolve_profiles(args.profile, include_unknown=False)
        success = start_worker(profiles, daemon_mode=args.daemon)
        sys.exit(0 if success else 1)

    if args.action == "stop":
        profiles = resolve_profiles(args.profile, include_unknown=True)
        success = stop_worker(profiles)
        sys.exit(0 if success else 1)

    if args.action == "restart":
        stop_profiles = resolve_profiles(args.profile, include_unknown=True)
        start_profiles = resolve_profiles(args.profile, include_unknown=False)
        success = restart_worker(
            stop_profiles, start_profiles, daemon_mode=args.daemon
        )
        sys.exit(0 if success else 1)

    if args.action == "status":
        profiles = resolve_profiles(args.profile, include_unknown=True)
        status_worker(profiles)
        return

    if args.action == "logs":
        profiles = resolve_profiles(args.profile, include_unknown=True)
        show_logs(profiles)
        return


if __name__ == "__main__":
    main()
