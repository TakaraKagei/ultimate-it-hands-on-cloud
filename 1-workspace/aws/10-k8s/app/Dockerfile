FROM python:3.13-slim
RUN pip install --no-cache-dir boto3==1.45.6 && useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY app.py .
USER 10001
EXPOSE 8080
CMD ["python", "-u", "app.py"]
