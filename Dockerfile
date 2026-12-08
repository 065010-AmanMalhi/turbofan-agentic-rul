# Image for the Python side of the project (agents + api). Built by docker-compose.yml.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# the project folder itself is mounted at /app by docker-compose (so runs/ appear on the PC)
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8765"]
