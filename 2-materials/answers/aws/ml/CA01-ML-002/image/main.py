"""入口。最初の引数で、学習・予測・推論のサーバーを切り替える。"""

import sys

if __name__ == "__main__":
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if cmd == "train":
        import train
        train.main(args)
    elif cmd == "predict":
        import predict
        predict.main(args)
    elif cmd == "serve":
        import serve
        serve.main()
    else:
        sys.exit("使い方：train | predict | serve")
