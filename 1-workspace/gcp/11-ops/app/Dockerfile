FROM python:3.13-slim
RUN useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY shop.py products.json main.py ./
USER 10001
CMD ["python", "-u", "main.py"]
