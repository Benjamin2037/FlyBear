import os
import json
import hashlib
import time
import requests
from flask import Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# 飞书凭证
APP_ID = os.getenv("FEISHU_APP_ID")
APP_SECRET = os.getenv("FEISHU_APP_SECRET")
VERIFICATION_TOKEN = os.getenv("FEISHU_VERIFICATION_TOKEN")

# 已注册的机器 {机器名: {"ws": websocket, "capabilities": [...]}}
machines = {}

# tenant_access_token 缓存
_token_cache = {"token": None, "expire": 0}


def get_tenant_token():
    """获取飞书 tenant_access_token"""
    if _token_cache["token"] and time.time() < _token_cache["expire"]:
        return _token_cache["token"]
    resp = requests.post(
        "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
        json={"app_id": APP_ID, "app_secret": APP_SECRET},
    )
    data = resp.json()
    _token_cache["token"] = data.get("tenant_access_token")
    _token_cache["expire"] = time.time() + data.get("expire", 7200) - 300
    return _token_cache["token"]


def send_feishu_message(chat_id, text):
    """向飞书群发送文本消息"""
    token = get_tenant_token()
    requests.post(
        "https://open.feishu.cn/open-apis/im/v1/messages",
        headers={"Authorization": f"Bearer {token}"},
        params={"receive_id_type": "chat_id"},
        json={
            "receive_id": chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": text}),
        },
    )


def parse_command(text):
    """解析用户指令，提取目标机器和任务内容
    格式: @机器名 任务内容  或  直接任务内容(使用默认机器)
    """
    text = text.strip()
    if text.startswith("@"):
        parts = text.split(maxsplit=1)
        machine = parts[0][1:]
        task = parts[1] if len(parts) > 1 else ""
        return machine, task
    return None, text


def dispatch_task(machine_name, task, chat_id):
    """将任务分发到指定机器"""
    if machine_name and machine_name not in machines:
        send_feishu_message(chat_id, f"❌ 机器 [{machine_name}] 未注册")
        return
    target = machine_name or next(iter(machines), None)
    if not target:
        send_feishu_message(chat_id, "❌ 没有可用的执行机器")
        return
    machines[target]["tasks"].append({"task": task, "chat_id": chat_id})
    send_feishu_message(chat_id, f"✅ 任务已下发到 [{target}]:\n{task}")


@app.route("/webhook/event", methods=["POST"])
def feishu_event():
    """飞书事件回调"""
    data = request.json

    # URL 验证
    if data.get("type") == "url_verification":
        return jsonify({"challenge": data.get("challenge")})

    # 消息事件
    header = data.get("header", {})
    event = data.get("event", {})
    if header.get("event_type") == "im.message.receive_v1":
        msg = event.get("message", {})
        chat_id = msg.get("chat_id")
        content = json.loads(msg.get("content", "{}"))
        text = content.get("text", "")

        machine, task = parse_command(text)
        if task:
            dispatch_task(machine, task, chat_id)

    return jsonify({"code": 0})


@app.route("/api/machines", methods=["GET"])
def list_machines():
    """列出已注册机器"""
    return jsonify({name: {"task_queue": len(m["tasks"])} for name, m in machines.items()})


@app.route("/api/register", methods=["POST"])
def register_machine():
    """Agent 注册机器"""
    data = request.json
    name = data.get("name")
    if not name:
        return jsonify({"error": "name required"}), 400
    machines[name] = {
        "capabilities": data.get("capabilities", []),
        "tasks": [],
        "registered_at": time.time(),
    }
    return jsonify({"status": "ok", "machine": name})


@app.route("/api/tasks/<machine_name>", methods=["GET"])
def poll_tasks(machine_name):
    """Agent 拉取待执行任务"""
    if machine_name not in machines:
        return jsonify({"error": "machine not found"}), 404
    tasks = machines[machine_name]["tasks"]
    machines[machine_name]["tasks"] = []
    return jsonify({"tasks": tasks})


@app.route("/api/report", methods=["POST"])
def report_result():
    """Agent 回传执行结果"""
    data = request.json
    chat_id = data.get("chat_id")
    result = data.get("result", "")
    if chat_id:
        send_feishu_message(chat_id, f"📋 执行结果:\n{result[:2000]}")
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    host = os.getenv("SERVER_HOST", "0.0.0.0")
    port = int(os.getenv("SERVER_PORT", 8080))
    print(f"🐻 FlyBear Server starting on {host}:{port}")
    app.run(host=host, port=port, debug=True)
