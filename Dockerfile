FROM python:3.11-slim
WORKDIR /desk
COPY src /desk/src
ENV PYTHONPATH=/desk/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "-m", "clubpair", "--book", "/desk/var/chess.db", "serve", "--host", "0.0.0.0", "--port", "8080"]
