# いまの仕組み（ひだまりアプリ 野口さんが書いたもの）

- サーバー1台（2vCPU・4GB）で、5分ごとに次のスクリプトを動かしている（cron）
- 処理した原本は、`done/` の下に移す

```python
# batch_resize.py（いまの仕組み。抜粋）
import boto3
from PIL import Image
import io, psycopg2

s3 = boto3.client("s3")
BUCKET = "photorelay-photos"
db = psycopg2.connect("dbname=photorelay")


def main():
    # 1. まだ処理していない原本を、全部並べる
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET, Prefix="uploads/").get("Contents", [])]
    # 2. 1枚ずつ順に処理する
    for key in keys:
        body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        img = Image.open(io.BytesIO(body))
        for name, size in (("thumb", 320), ("display", 1280)):
            out = img.copy()
            out.thumbnail((size, size))
            buf = io.BytesIO()
            out.save(buf, "JPEG", exif=img.info.get("exif", b""))
            s3.put_object(Bucket=BUCKET, Key=f"public/{name}/{key.split('/')[-1]}", Body=buf.getvalue())
        # 3. フィードに投稿する
        with db.cursor() as cur:
            cur.execute("INSERT INTO feed_posts (photo_key, created_at) VALUES (%s, now())", (key,))
        db.commit()
        # 4. 原本を done/ に移す
        s3.copy_object(Bucket=BUCKET, Key=key.replace("uploads/", "done/"), CopySource={"Bucket": BUCKET, "Key": key})
        s3.delete_object(Bucket=BUCKET, Key=key)


main()
```

## かわべ夏祭りの夜の記録

| 時刻 | できごと |
|---|---|
| 20:30〜20:40 | 1秒に約50枚、合わせて約3万枚が上がる |
| 20:35 | 20:30に始まった実行が、まだ終わっていない。次の実行も始まり、2つが同じ原本を処理し始める |
| 21:10 | 写真がフィードに出るまで、最大40分 |
| 22:02 | 1枚の壊れたJPEGで `PIL.UnidentifiedImageError`。スクリプトが止まる。以降の実行も、毎回同じ写真で止まる |
| 翌04:05 | 野口さんが気づき、壊れた写真を手で消して、やり直す |
| 翌04:30 | 同じ写真の投稿が312件、二重に出ていると問い合わせ |
