"""ひなた農園（架空）の温室センサーのまねっこ。07章のすべてのレッスンで使う。

最初から用意してあるファイル。自分では書き換えない。
12棟 × 3台 ＝ 36台のセンサーが、10秒ごとに1件ずつ測った値を送る。
本物の現場で起きることを、フラグで起こせる。

  --heat H05           H05 の棟が、2分後から6分間、38℃まで暑くなる
  --offline H09-N1     H09-N1 が、1分後に止まる（電池切れ）
  --flaky H02-N3       H02-N3 の電波が、2〜5分の間だけ切れる。つながったら、溜めた分をまとめて送る
  --skew H07-N2:+90    H07-N2 の時計が、90秒進んでいる
  --dup-rate 0.02      2%の確率で、同じメッセージを2回送る（返事が届かず送り直した）
  --speed 60           60倍速。「いまから○分前まで」の分を、早送りで作って送る（--speed 0 は待たずに全部）

送り先（--sink）
  stdout                         画面に JSON を1行ずつ
  pubsub  --topic projects/…/topics/…
  kinesis --stream ストリームの名前

例：python sensor_sim.py --minutes 3 --sink stdout | head
"""

import argparse
import datetime as dt
import json
import math
import random
import sys
import time

JST = dt.timezone(dt.timedelta(hours=9))
HOUSES = [f"H{i:02d}" for i in range(1, 13)]
DEVICES = [f"{h}-N{n}" for h in HOUSES for n in (1, 2, 3)]


def gcp_credentials():
    """ADC（gcloud auth application-default login）があれば、それを使う。なければ gcloud のログインを借りる"""
    import google.auth
    try:
        return google.auth.default()[0]
    except google.auth.exceptions.DefaultCredentialsError:
        import subprocess
        from google.oauth2.credentials import Credentials
        token = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True, check=True).stdout.strip()
        return Credentials(token)  # 1時間で切れる。長く動かすときは ADC を作る


class Sink:
    def __init__(self, a):
        self.kind, self.n = a.sink, 0
        if a.sink == "pubsub":
            from google.cloud import pubsub_v1
            self.pub = pubsub_v1.PublisherClient(credentials=gcp_credentials())
            self.topic, self.futures = a.topic, []
        elif a.sink == "kinesis":
            import boto3
            self.kin, self.stream, self.buf = boto3.client("kinesis"), a.stream, []

    def send(self, msg):
        data = json.dumps(msg, ensure_ascii=False).encode()
        self.n += 1
        if self.kind == "stdout":
            print(data.decode(), flush=True)
        elif self.kind == "pubsub":
            self.futures.append(self.pub.publish(self.topic, data, device_id=msg["device_id"]))
        else:
            self.buf.append({"Data": data, "PartitionKey": msg["device_id"]})  # 同じ機械の順番を保つ
            if len(self.buf) >= 500:
                self.flush()

    def flush(self):
        if self.kind == "pubsub":
            for f in self.futures:
                f.result()  # 断られたら（スキーマに合わないなど）、ここで例外になる
            self.futures = []
        elif self.kind == "kinesis" and self.buf:
            res = self.kin.put_records(StreamName=self.stream, Records=self.buf)
            failed = [r for r, out in zip(self.buf, res["Records"]) if "ErrorCode" in out]
            self.buf = failed  # 断られた分は、次の flush で送り直す（このとき順番が変わることがある）
            if failed:
                time.sleep(1)
                self.flush()


def reading(rng, device, seq, at, a, minute):
    house = device.split("-")[0]
    hour = at.astimezone(JST).hour + at.astimezone(JST).minute / 60
    temp = 18 + 8 * math.sin((hour - 8) / 24 * 2 * math.pi) + rng.gauss(0, 0.3)
    if a.heat == house and 2 <= minute < 8:
        temp = min(38.0, 30 + (minute - 2) * 4) + rng.gauss(0, 0.2)
    return {
        "device_id": device, "house_id": house, "seq": seq,
        "measured_at": at.astimezone(JST).isoformat(timespec="milliseconds"),
        "temp_c": round(temp, 2), "humidity": round(min(99.0, 60 + 15 * rng.random()), 1),
        "co2_ppm": int(420 + 300 * rng.random()), "soil_moisture": round(30 + 10 * rng.random(), 1),
        "battery_v": round(3.6 + 0.2 * rng.random(), 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=10)
    ap.add_argument("--interval", type=float, default=10, help="測る間隔（秒）")
    ap.add_argument("--speed", type=float, default=1, help="時間を何倍速で進めるか（1＝本物の速さ）")
    ap.add_argument("--sink", choices=["stdout", "pubsub", "kinesis"], default="stdout")
    ap.add_argument("--topic")
    ap.add_argument("--stream")
    ap.add_argument("--heat")
    ap.add_argument("--offline")
    ap.add_argument("--flaky")
    ap.add_argument("--skew", default="")
    ap.add_argument("--dup-rate", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    skew_dev, _, skew_s = a.skew.partition(":")
    sink = Sink(a)
    seq = {d: 0 for d in DEVICES}
    held, stats = [], {"sent": 0, "dup": 0, "late": 0}
    start = dt.datetime.now(dt.timezone.utc)
    if a.speed != 1:  # 早送り：測った時刻が未来にならないよう、「いままでの○分」を作る
        start -= dt.timedelta(minutes=a.minutes)
    ticks = int(a.minutes * 60 / a.interval)
    for k in range(ticks):
        sim_now = start + dt.timedelta(seconds=k * a.interval)
        minute = k * a.interval / 60
        for d in DEVICES:
            if a.offline == d and minute >= 1:
                continue
            seq[d] += 1
            at = sim_now + dt.timedelta(seconds=float(skew_s) if d == skew_dev else 0) \
                + dt.timedelta(milliseconds=rng.randint(0, 900))
            msg = reading(rng, d, seq[d], at, a, minute)
            if a.flaky == d and 2 <= minute < 5:
                held.append(msg)  # 電波がない。機械の中に溜める
                continue
            sink.send(msg)
            stats["sent"] += 1
            if rng.random() < a.dup_rate:
                sink.send(msg)
                stats["dup"] += 1
        if held and not (2 <= minute < 5):
            for m in held:  # つながった。溜めた分をまとめて送る（届くのが遅れる）
                sink.send(m)
                stats["late"] += 1
                if rng.random() < 0.3:
                    sink.send(m)  # 返事が届かず、送り直した
                    stats["dup"] += 1
            held = []
        sink.flush()
        if a.speed > 0 and a.speed != 1:
            time.sleep(a.interval / a.speed)
        elif a.speed == 1:
            wait = (start + dt.timedelta(seconds=(k + 1) * a.interval / a.speed)) - dt.datetime.now(dt.timezone.utc)
            time.sleep(max(0.0, wait.total_seconds()))
    sink.flush()
    print(json.dumps({"summary": stats, "devices": len(DEVICES), "ticks": ticks}, ensure_ascii=False), file=sys.stderr)


if __name__ == "__main__":
    main()
