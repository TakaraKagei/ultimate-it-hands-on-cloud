"""CA01-CAP-004-H2 のチェック内容（片付けのあとに残っているものを探す）。偽物のクライアントで確かめる。"""

from helpers import load


def mod():
    return load("leftovers")


class FakeTagging:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def get_resources(self, **kw):
        self.calls.append(kw)
        i = len(self.calls) - 1
        return self.pages[i]


class FakePaginator:
    def __init__(self, roles):
        self.roles = roles

    def paginate(self):
        return [{"Roles": self.roles}]


class FakeIAM:
    def __init__(self, roles, tags):
        self.roles, self.tags = roles, tags

    def get_paginator(self, name):
        assert name == "list_roles"
        return FakePaginator(self.roles)

    def list_role_tags(self, RoleName):
        return {"Tags": self.tags.get(RoleName, [])}


A = "arn:aws:lambda:ap-northeast-1:111122223333:function:uitho-aoba"
B = "arn:aws:dynamodb:ap-northeast-1:111122223333:table/uitho-aoba"


def test_1_ARNを分ける():
    m = mod()
    assert m.parse_arn(A) == ("lambda", "function:uitho-aoba")
    assert m.parse_arn("arn:aws:logs:ap-northeast-1:111122223333:log-group:/aws/lambda/x:*") == ("logs", "log-group:/aws/lambda/x:*"), \
        "リソースの部分に : があっても、6つ目から後ろはまとめて1つ"


def test_2_ページをたどる():
    m = mod()
    t = FakeTagging([{"ResourceTagMappingList": [{"ResourceARN": A}], "PaginationToken": "next"},
                     {"ResourceTagMappingList": [{"ResourceARN": B}], "PaginationToken": ""}])
    assert m.tagged_arns(t, "lesson", "16-cap") == [A, B], "PaginationToken が空になるまで続ける"
    assert t.calls[0]["TagFilters"] == [{"Key": "lesson", "Values": ["16-cap"]}]
    assert t.calls[1]["PaginationToken"] == "next"


def test_3_IAMのロールも見る():
    m = mod()
    iam = FakeIAM([{"RoleName": "uitho-aoba-fn", "Arn": "arn:aws:iam::111122223333:role/uitho-aoba-fn"},
                   {"RoleName": "uitho-other", "Arn": "arn:aws:iam::111122223333:role/uitho-other"},
                   {"RoleName": "someone-else", "Arn": "arn:aws:iam::111122223333:role/someone-else"}],
                  {"uitho-aoba-fn": [{"Key": "lesson", "Value": "16-cap"}], "uitho-other": [{"Key": "lesson", "Value": "04-svls"}]})
    assert m.tagged_roles(iam, "lesson", "16-cap") == ["arn:aws:iam::111122223333:role/uitho-aoba-fn"], \
        "IAM のロールはリージョンの Tagging API に出てこない。タグを見て拾う"


def test_4_まとめる():
    m = mod()
    t = FakeTagging([{"ResourceTagMappingList": [{"ResourceARN": A}, {"ResourceARN": B}]}])
    out = m.find("lesson", "16-cap", t, FakeIAM([], {}))
    assert out == {"dynamodb": ["table/uitho-aoba"], "lambda": ["function:uitho-aoba"]}, "サービスごとにまとめ、アカウントIDは出さない"
    assert m.find("lesson", "16-cap", FakeTagging([{"ResourceTagMappingList": []}]), FakeIAM([], {})) == {}, "なければ空"
