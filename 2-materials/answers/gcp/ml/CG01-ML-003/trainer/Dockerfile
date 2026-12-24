# 学習用のコンテナ。予測のコンテナと同じ Python 3.10・scikit-learn 1.6 にそろえる
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY features.py train.py ./
RUN useradd --create-home trainer
USER trainer
ENTRYPOINT ["python", "train.py"]
