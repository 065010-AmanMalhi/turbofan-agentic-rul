# Image for the Python side of the project (agents + api). Built by docker-compose.yml.
# Fixed version, never a moving tag: on the shared college PC this cannot re-tag an image others use.
FROM python:3.12.8-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# the project folder itself is mounted at /app by docker-compose (so runs/ appear on the PC)
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8765"]
