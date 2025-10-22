FROM python:3.11-slim

# Thư mục làm việc trong container
WORKDIR /app

# Copy source code vào container
COPY BotRestart.py .

# Cài dependencies cần thiết
RUN pip install --no-cache-dir python-telegram-bot==20.8 requests

# Tạo thư mục lưu dữ liệu user
RUN mkdir -p /data

# ENV default (có thể override khi docker run)
ENV USERS_FILE=/data/authorized_users.json

# Chạy bot
CMD ["python", "BotRestart.py"]