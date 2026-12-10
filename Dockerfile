FROM python:3.11-slim
WORKDIR /app
COPY . .
EXPOSE 53/udp 80/tcp 443/tcp 3000/tcp 10010/tcp 10100/udp
CMD ["python", "server.py"]
