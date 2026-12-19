import base64
import json

import pytest

from agent_eval.scan_key import files_with_key

KEY = "fake-key-0123456789-abcdefghijklmnop"
RAW = KEY.encode()


@pytest.mark.parametrize("text", [
    f"x {KEY} y",
    KEY[::-1],
    RAW.hex(),
    *(base64.b64encode(b"z" * n + RAW + b" tail").decode() for n in range(3)),
    *(base64.b64encode(b"z" * n + RAW).decode() for n in range(3)),
    json.dumps({"model_patch": f"+{KEY[:15]}\n+{KEY[15:]}\n"}),
    json.dumps({"model_patch": "\r\n\t ".join(KEY)}),
    json.dumps(json.dumps("\n".join(KEY))),
    "-".join(KEY),
    KEY[8:28],
    "sk-ant-something-else",
])
def test_finds_the_key(tmp_path, text):
    (tmp_path / "out.txt").write_text(text)
    assert files_with_key(KEY, [tmp_path]) == [tmp_path / "out.txt"]


def test_clean_files_pass(tmp_path):
    (tmp_path / "out.txt").write_text("nothing here\n")
    assert files_with_key(KEY, [tmp_path]) == []
