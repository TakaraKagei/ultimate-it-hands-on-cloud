"""通知のキュー（SQS）に届いたものを、決めた秒数だけ読んで短く出す。読んだものはキューから消す。

使い方：python read_alerts.py キューのURL [秒数（既定 60）]
"""

import json
import sys
import time

import boto3


def line(event):
    d = event["detail"]
    if event["source"] == "aws.guardduty":
        return f"GuardDuty  {d['type']}  重大度 {d['severity']}"
    if event["source"] == "aws.config":
        return f"Config     {d.get('configRuleName')}  {d.get('resourceType')}  {d['newEvaluationResult']['complianceType']}"
    return f"{event['source']}  {event['detail-type']}"


def main():
    queue = sys.argv[1]
    seconds = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    sqs = boto3.client("sqs")
    start = time.time()
    count = 0
    while time.time() - start < seconds:
        res = sqs.receive_message(QueueUrl=queue, MaxNumberOfMessages=10, WaitTimeSeconds=10)
        for m in res.get("Messages", []):
            print(f"+{int(time.time() - start):>3}秒  {line(json.loads(m['Body']))}", flush=True)
            sqs.delete_message(QueueUrl=queue, ReceiptHandle=m["ReceiptHandle"])
            count += 1
    print(f"{count} 件")


if __name__ == "__main__":
    main()
