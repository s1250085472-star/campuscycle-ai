FROM python:3.12-slim

WORKDIR /app

# 仅复制应用运行所需文件（绝不打包本地密钥或临时文件）
COPY campuscycle_mvp.py ./
COPY static ./static

# Hugging Face Spaces 默认端口 7860；Render / Zeabur / Railway 会在运行时自动覆盖 PORT
ENV PORT=7860
ENV CAMPUSCYCLE_HOST=0.0.0.0
ENV CAMPUSCYCLE_DATA_FILE=/tmp/campuscycle_data.json
ENV CAMPUSCYCLE_DAILY_LIMIT=200
ENV PYTHONUNBUFFERED=1

EXPOSE 7860

CMD ["python", "campuscycle_mvp.py"]
