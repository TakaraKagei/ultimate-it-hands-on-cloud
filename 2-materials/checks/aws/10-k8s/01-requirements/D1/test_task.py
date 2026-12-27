"""CA01-K8S-001-D1 のチェック内容（Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェストの構成図）。

ここで確かめるのは、図の骨組み（だれが、何を通って、どこにつながるか）だけです。
何を確かめるかは spec.yml に書いてあります。選んだ理由や、足りない部品は、Claude のレビューで確かめます。
"""

from diagram import Spec

spec = Spec(__file__)


def test_1_図形と矢印を読める():
    spec.readable()


def test_2_必要な部品がある():
    spec.parts()


def test_3_つながりがある():
    spec.links()


def test_4_つないではいけないところ():
    spec.never()


def test_5_要件に合う():
    spec.fits()
