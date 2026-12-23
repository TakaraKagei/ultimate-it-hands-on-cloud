FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY checks.py engines.py main.py ./
USER nobody
ENTRYPOINT ["python", "main.py"]
