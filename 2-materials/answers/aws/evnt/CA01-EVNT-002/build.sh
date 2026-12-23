#!/usr/bin/env bash
# Pillow を、Lambda（Python 3.13・arm64）用のレイヤーにまとめる
# 手元の Mac 用ではなく、Linux（aarch64）用の完成品（wheel）を取ってくるのがポイント
# Pillow 13 の wheel は manylinux_2_28（glibc 2.28 以上）。Lambda の python3.13（Amazon Linux 2023）で動く
set -euo pipefail
cd "$(dirname "$0")"
rm -rf build/layer && mkdir -p build/layer/python
pip install --quiet --target build/layer/python \
  --platform manylinux_2_28_aarch64 --implementation cp --python-version 3.13 \
  --only-binary=:all: pillow==13.0.0
(cd build/layer && zip -qr ../pillow-layer.zip python)
ls -l build/pillow-layer.zip
