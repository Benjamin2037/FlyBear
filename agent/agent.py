import os
import time
import json
import subprocess
import requests
from dotenv import load_dotenv

load_dotenv()

SERVER_URL = os.getenv("FLYBEAR_SERVER_URL", "http://localhost:8080")
MACHINE_NAME = os.getenv("MACHINE_NAME", "default")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", 5))
DEFAULT_EXECUTOR = os.getenv("DEFAULT_EXECUTOR", "codex")


def register():
    """向中控注册本机"""
    resp = requests.post(
        f"{SERVER_URL}/api/register",
        json={"name": MACHINE_NAME, "capabilities": [DEFAULT_EXECUTOR]},
    )
    print(f"🐻 Agent [{MACHINE_NAME}] registered: {resp.json()}")


def execute_task(task_text):
    """调用本地 AI 执行器执行任务"""
    executor = DEFAULT_EXECUTOR
    # 支持 @executor 前缀切换执行器
    if task_text.startswith("#"):
        parts = task_text.split(maxsplit=1)
        executor = parts[0][1:]
        task_text = parts[1] if len(parts) > 1 else ""

    cmd_map = {
        "codex": ["codex", "--quiet", "-p", task_text],
        "claude": ["claude", "-p", task_text],
        "openclaw": ["openclaw", "run", task_text],
    }
    cmd = cmd_map.get(executor, cmd_map["codex"])

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return result.stdout or result.stderr or "(no output)"
    except FileNotFoundError:
        return f"❌ 执行器 [{executor}] 未安装"
    except subprocess.TimeoutExpired:
        return "❌ 任务执行超时(300s)"


def report_result(chat_id, result):
    """将结果回传给中控，由中控发送到飞书"""
    requests.post(
        f"{SERVER_URL}/api/report",
        json={"chat_id": chat_id, "result": result},
    )


def poll_loop():
    """轮询拉取任务并执行"""
    print(f"🐻 Agent [{MACHINE_NAME}] polling tasks from {SERVER_URL}")
    while True:
        try:
            resp = requests.get(f"{SERVER_URL}/api/tasks/{MACHINE_NAME}", timeout=10)
            tasks = resp.json().get("tasks", [])
            for t in tasks:
                print(f"📋 Executing: {t['task']}")
                result = execute_task(t["task"])
                print(f"✅ Result: {result[:200]}")
                if t.get("chat_id"):
                    report_result(t["chat_id"], result)
        except Exception as e:
            print(f"⚠️ Poll error: {e}")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    register()
    poll_loop()
