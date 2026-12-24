# 学習・予測・推論で同じイメージを使う。SageMaker で動かすので linux/amd64 で作る
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY features.py train.py predict.py serve.py main.py ./
# SageMaker の処理ジョブは、出力のフォルダを root の持ち物として作る。
# 一般ユーザー（USER）にすると書き込めないので、ここでは root のまま動かす
EXPOSE 8080
ENTRYPOINT ["python", "main.py"]
