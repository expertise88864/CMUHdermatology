# -*- coding: utf-8 -*-
"""[2026-12-22 使用者定案] 通知信收件人從程式碼移到各電腦的本機設定。

最重要的一點:換版過程中不能有任何一台電腦的通知突然沒人收到。
"""
import inspect
import json
import re
from pathlib import Path

import pytest

from cmuh_common import app_settings, mail_contacts, settings_defaults
from cmuh_common.paths import get_conf_path

ROLES = ("developer", "stop_signup", "consult", "consult_test",
         "consult_trigger_reply", "consult_trigger_allowed")


def _local() -> Path:
    return Path(get_conf_path(mail_contacts.FILENAME))


def _write(data) -> None:
    text = data if isinstance(data, str) else json.dumps(data)
    _local().write_text(text, encoding="utf-8")


@pytest.mark.parametrize("role", ROLES)
def test_without_a_local_file_everyone_keeps_receiving_mail(role):
    assert mail_contacts.contacts(role) == mail_contacts.builtin(role) != []


def test_first_start_writes_the_same_people_to_the_local_file():
    mail_contacts.ensure_local_file()
    saved = json.loads(_local().read_text(encoding="utf-8"))
    assert saved == {role: mail_contacts.builtin(role) for role in ROLES}


def test_the_local_file_wins():
    _write({"developer": [" dev@example.com "], "stop_signup": ["a@example.com"]})
    assert mail_contacts.contacts("developer") == ["dev@example.com"]
    assert settings_defaults.developer_alert_recipients() == ["dev@example.com"]
    assert (settings_defaults.default_threshold_settings()["alert_email_recipients"]
            == ["a@example.com"])
    # 沒寫到的用途仍有人收
    assert mail_contacts.contacts("consult") == mail_contacts.builtin("consult")


@pytest.mark.parametrize("content", [
    "{壞掉的 json", "[]", '{"developer": []}', '{"developer": "dev@example.com"}',
    '{"developer": [null, 3, "  "]}'])
def test_an_unusable_local_file_never_silences_the_alerts(content):
    _write(content)
    assert mail_contacts.contacts("developer") == mail_contacts.builtin("developer")
    assert _local().read_text(encoding="utf-8") == content, "只是讀取,不可改動或搬走原檔"


@pytest.mark.parametrize("content", ['{"developer": ["dev@example.com"]}', "{壞掉的 json"])
def test_start_up_never_overwrites_an_existing_file(content):
    _write(content)
    mail_contacts.ensure_local_file()
    assert _local().read_text(encoding="utf-8") == content


def test_start_up_survives_a_folder_that_cannot_be_written(monkeypatch):
    def refuse(*_a, **_k):
        raise PermissionError("locked")
    monkeypatch.setattr(mail_contacts, "atomic_write_json", refuse)
    mail_contacts.ensure_local_file()
    assert not _local().exists()


def test_recipients_saved_on_the_settings_page_still_win():
    _write({"stop_signup": ["a@example.com"]})
    path = Path(get_conf_path("threshold_settings.json"))
    for saved in ([], ["mine@example.com"]):
        path.write_text(json.dumps({"alert_email_recipients": saved}), encoding="utf-8")
        assert app_settings.load_threshold_settings()["alert_email_recipients"] == saved


def test_consult_uses_the_local_names_only_for_fields_nobody_saved(monkeypatch, tmp_path):
    import consult_query as cq
    _write({"consult": ["c@example.com"], "consult_trigger_allowed": ["Boss@Example.com"]})
    config = tmp_path / "consult.json"
    monkeypatch.setattr(cq, "CONFIG_FILE", config)
    cfg = cq.load_config()
    assert cfg["recipients"] == ["c@example.com"]
    assert cfg["allowed_trigger_senders"] == ["boss@example.com"]
    config.write_text(json.dumps({"recipients": ["mine@example.com"], "test_recipients": 5}),
                      encoding="utf-8")
    cfg = cq.load_config()
    assert cfg["recipients"] == ["mine@example.com"]
    assert cfg["test_recipients"] == mail_contacts.builtin("consult_test")


def test_both_programs_create_the_file_when_they_start():
    import consult_query as cq
    import main
    call = "_mail_contacts.ensure_local_file()"
    app_start = inspect.getsource(main.AutomationApp.__init__)
    assert app_start.index(call) < app_start.index("self.load_threshold_settings()")
    consult_start = inspect.getsource(cq.main)
    assert consult_start.index("_setup_logging()\n") < consult_start.index(call)


def test_personal_addresses_live_in_one_place_only():
    """科別共用的寄件帳號不算個人地址。"""
    root = Path(__file__).resolve().parents[1]
    found = []
    for path in (root / "src").rglob("*.py"):
        if path.name == "mail_contacts.py":
            continue
        for address in re.findall(r"[\w.+-]+@gmail\.com", path.read_text(encoding="utf-8-sig")):
            if address not in ("cmuhdermatology@gmail.com", "doctor@gmail.com"):
                found.append(path.name)
    assert not found
