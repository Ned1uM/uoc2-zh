"""Approval for the stock keys absent in both languages on Build 25892462."""
import csv
import hashlib
from io import StringIO

from prepare import W
from project_status import require


SUPPLEMENT_TABLE = W / "reports/recheck-152/supplements.csv"
SUPPLEMENT_SHA256 = "b538cbcb713794b18baed509e17b96e69e53fcd7a22d3916507d872d3e0d24ef"
EXTENSION_TABLE = W / "reports/director-integration/supplements.csv"
# SHA-256 of the original table bytes followed by the approved extension table bytes.
CUMULATIVE_SUPPLEMENT_SHA256 = "6ab039e16b1b33ec04d1051ae92aafd5c0abd0616e484b1bdc042c7e0b4db38f"
STRING_TAG = "tag:yaml.org,2002:str"


def _table_values(data, expected_count):
    rows = list(csv.DictReader(StringIO(data.decode("utf-8-sig"), newline="")))
    values = {row["补缺键"]: row["补入文本"] for row in rows}
    require(len(values) == len(rows) == expected_count
            and all(key.startswith("id_") and value.strip() for key, value in values.items()),
            "补缺键重复、格式无效或缺少文本")
    return values


def reviewed_supplements(build, fingerprint):
    if fingerprint is None:
        return {}
    require(str(build) == "25892462", "版本变化，须复查补缺范围")
    require(fingerprint in (SUPPLEMENT_SHA256, CUMULATIVE_SUPPLEMENT_SHA256), "补缺许可指纹不符")
    data = SUPPLEMENT_TABLE.read_bytes()
    require(hashlib.sha256(data).hexdigest() == SUPPLEMENT_SHA256, "原补缺清单已变，须重新核准")
    inherited = _table_values(data, 10)
    if fingerprint == SUPPLEMENT_SHA256:
        return inherited
    extension = EXTENSION_TABLE.read_bytes()
    require(hashlib.sha256(data + extension).hexdigest() == fingerprint, "累计补缺清单已变，须重新核准")
    additions = _table_values(extension, 1)
    require(inherited.keys().isdisjoint(additions), "新增补缺重复或覆盖已核准键")
    return inherited | additions


def check_stock_keys(source, additions):
    official = {path[0] for lang in ("eng", "chi") for path in source[lang]}
    require(official.isdisjoint(additions), "原版已有补缺键，须重新核对")


def check_dictionary_keys(dictionary, original, additions):
    """Compare decoded leaves (text, line, tag) with the stock leaf paths."""
    original = set(original)
    require({path[0] for path in original}.isdisjoint(additions), "补缺不得覆盖原版已有主键")
    require(dictionary.keys() == original | {(k,) for k in additions}, "候选与核准的中文键集不同")
    for key, text in additions.items():
        value, _, tag = dictionary[key,]
        require(tag == STRING_TAG and value == text, f"补缺类型或译文变化 {key}")


def supplement_fingerprint(version, inherited, approval):
    require(inherited in (None, SUPPLEMENT_SHA256, CUMULATIVE_SUPPLEMENT_SHA256), "稳定版补缺指纹不符")
    if inherited is None:
        require(approval in (None, SUPPLEMENT_SHA256), "追加补缺须继承已核准的十键清单")
    elif approval is not None:
        require(inherited == SUPPLEMENT_SHA256 and approval == CUMULATIVE_SUPPLEMENT_SHA256,
                "补缺只接受已核准的累计范围，禁止重复新增或覆盖")
    fingerprint = inherited if approval is None else approval
    if version.split("-rc.", 1)[0] == "v1.5.3":
        require(fingerprint == SUPPLEMENT_SHA256, "v1.5.3 范围须包含已核准的 10 个补缺键")
    return fingerprint
