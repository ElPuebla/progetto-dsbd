FROM python:3.11-slim
WORKDIR /app

COPY orders/requirements.txt .
RUN pip install -r requirements.txt

COPY orders/app/ app/
COPY proto/portfolio.proto app/portfolio.proto

RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. app/portfolio.proto

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]