---
title: CampusCycle AI
emoji: ♻️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# CampusCycle AI — 校园多租户 AI 二手流转平台

零第三方依赖（纯 Python 3 标准库），支持多高校租户管理、精细化多因子 AI 估价与校友级 RAG 校规导购。

## 云端永久部署环境变量

在任意云平台（Render / Zeabur / Railway / Hugging Face Spaces / 阿里云 / 腾讯云）部署时，仅需在平台后台配置以下环境变量：

| 环境变量 | 是否必填 | 说明 |
| :--- | :---: | :--- |
| `DEEPSEEK_API_KEY` | 推荐 | 你的 DeepSeek API 密钥（**切勿写入代码或提交到 GitHub**） |
| `DEEPSEEK_MODEL` | 选填 | 默认 `deepseek-chat` |
| `CAMPUSCYCLE_DAILY_LIMIT` | 选填 | 公开访问每日默认密钥防刷限额，默认 `200` 次/天（超限自动降级演示模式） |
| `PORT` | 自动注入 | 云平台自动注入；Hugging Face Docker 默认 `7860` |

## 各平台快速部署步骤

1. **Zeabur（国内直连最友好）**：将本目录推送到 GitHub → 登录 [zeabur.com](https://zeabur.com) 新建项目导入仓库 → Variables 中填入 `DEEPSEEK_API_KEY` → Networking 绑定免费 `.zeabur.app` 域名即可访问。
2. **Render（完全免信用卡）**：推送到 GitHub → 登录 [render.com](https://render.com) → New → Web Service（或 Blueprint 自动识别 `render.yaml`）→ Environment 中填入 `DEEPSEEK_API_KEY` → Deploy。
3. **Hugging Face Spaces（AI 演示免绑卡）**：在 [huggingface.co/spaces](https://huggingface.co/spaces) 新建 Docker Space → 上传本项目文件（含 `Dockerfile`、`README.md`、`campuscycle_mvp.py`、`static/`）→ Settings → Variables and secrets 中添加 Secret `DEEPSEEK_API_KEY`。
4. **国内云服务器（阿里云 / 腾讯云轻量，速度最快且永不休眠）**：
   ```bash
   docker build -t campuscycle .
   docker run -d --restart=always -p 80:7860 \
     -e DEEPSEEK_API_KEY="你的密钥" \
     -v /data/campuscycle:/data \
     -e CAMPUSCYCLE_DATA_FILE=/data/campuscycle_data.json \
     campuscycle
   ```
