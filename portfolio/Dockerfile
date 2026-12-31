FROM python:3.11-slim
WORKDIR /app
COPY portfolio/requirements.txt .
RUN pip install -r requirements.txt
COPY portfolio/app/ app/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
