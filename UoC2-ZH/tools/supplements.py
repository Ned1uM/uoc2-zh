"""Approval for the stock keys absent in both languages on Build 25892462."""
import csv
import hashlib
from io import StringIO

from prepare import W
from project_status import require


SUPPLEMENT_TABLE = W / "reports/recheck-152/supplements.csv"
SUPPLEMENT_SHA256 = "b538cbcb713794b18baed509e17b96e69e53fcd7a22d3916507d872d3e0d24ef"
STRING_TAG = "tag:yaml.org,2002:str"


def reviewed_supplements(build, fingerprint):
    if fingerprint is None:
        return {}
    require(str(build) == "25892462", "版本变化，须复查补缺范围")
    require(fingerprint == SUPPLEMENT_SHA256, "补缺许可指纹不符")
    data = SUPPLEMENT_TABLE.read_bytes()
    require(hashlib.sha256(data).hexdigest() == fingerprint, "补缺清单已变，须重新核准")
    rows = list(csv.DictReader(StringIO(data.decode("utf-8-sig"), newline="")))
    values = {r["补缺键"]: r["补入文本"] for r in rows}
    require(len(values) == len(rows) == 10 and all(v.strip() for v in values.values()), "补缺键重复或缺少文本")
    return values


def check_stock_keys(source, additions):
    official = {path[0] for lang in ("eng", "chi") for path in source[lang]}
    require(official.isdisjoint(additions), "原版已有补缺键，须重新核对")


def check_dictionary_keys(dictionary, original, additions):
    """Compare decoded leaves (text, line, tag) with the stock leaf paths."""
    require(dictionary.keys() == set(original) | {(k,) for k in additions}, "候选与核准的中文键集不同")
    for key, text in additions.items():
        value, _, tag = dictionary[key,]
        require(tag == STRING_TAG and value == text, f"补缺类型或译文变化 {key}")


def supplement_fingerprint(version, inherited, approval):
    require(inherited is None or approval is None, "稳定版已含补缺，禁止重复新增或覆盖")
    fingerprint = inherited if approval is None else approval
    if version.split("-rc.", 1)[0] == "v1.5.3":
        require(fingerprint == SUPPLEMENT_SHA256, "v1.5.3 范围须包含已核准的 10 个补缺键")
    return fingerprint
