# FlyBear (会飞的熊)

飞书机器人任务调度系统 —— 通过飞书对话远程控制多台机器执行 AI 任务。

## 功能

- 飞书机器人接入，自然语言对话交互
- 多机器注册与任务路由
- 本地 AI 执行器（Codex / Claude / OpenClaw）
- 插件系统：BearWorkSpace、Tifore、OnCallRCA

## 架构

```
飞书工作群 → 飞书机器人服务(中控) → 各执行机器(本地Agent)
```

## 快速开始

```bash
pip install -r requirements.txt
cp .env.example .env  # 填入飞书 App 凭证
python server/app.py
```
