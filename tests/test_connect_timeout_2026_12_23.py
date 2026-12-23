"""連不上的主機要照設定的秒數放棄。以前逾時沒有傳到，每次等 21 秒，同一批的醫師都跟著等。"""
import socket

import pytest
import requests
from urllib3.connection import HTTPConnection

import main
from cmuh_common import reg52_fetch

HOST = "61.66.117.10"


class _Socket:
    made: list = []

    def __init__(self, *_a):
        self.timeout, self.options = "not set", []
        _Socket.made.append(self)

    def settimeout(self, seconds):
        self.timeout = seconds

    def setsockopt(self, *option):
        self.options.append(option)

    def connect(self, _address):
        raise TimeoutError("timed out")

    def close(self):
        pass


@pytest.fixture
def sockets(monkeypatch):
    _Socket.made = []
    entry = (socket.AF_INET, socket.SOCK_STREAM, 6, "", (HOST, 80))
    monkeypatch.setattr(main._socket, "getaddrinfo", lambda *_a, **_k: [entry])
    monkeypatch.setattr(main._socket, "socket", _Socket)
    return _Socket.made


@pytest.mark.parametrize("seconds", [2, 5.0, None])
def test_the_timeout_given_to_urllib3_reaches_the_socket(sockets, monkeypatch, seconds):
    monkeypatch.setattr("urllib3.connection.connection.create_connection", main._ipv4_aware_create_connection)
    with pytest.raises(Exception, match="timed out"):
        HTTPConnection(HOST, 80, timeout=seconds)._new_conn()
    assert [s.timeout for s in sockets] == [seconds]
    assert (socket.IPPROTO_TCP, socket.TCP_NODELAY, 1) in sockets[0].options


def test_without_a_timeout_the_system_default_stays(sockets):
    with pytest.raises(TimeoutError):
        main._create_ipv4_connection((HOST, 80))
    assert sockets[0].timeout == "not set"


@pytest.mark.parametrize("error, tries", [
    (requests.exceptions.ConnectTimeout("x"), 1), (requests.exceptions.ReadTimeout("x"), 2), (requests.exceptions.ConnectionError("x"), 2)])
@pytest.mark.parametrize("fetch", ["east_district", "huisheng"])
def test_a_host_that_cannot_be_reached_is_tried_once(monkeypatch, fetch, error, tries):
    asked, failed = [], []

    class Session:
        def get(self, url, **_k):
            asked.append(url)
            raise error
    monkeypatch.setattr(reg52_fetch, "_source_backoff_allow", lambda _k: (True, 0))
    monkeypatch.setattr(reg52_fetch, "_source_backoff_fail", lambda *a: failed.append(a) or (300, 1))
    monkeypatch.setattr(reg52_fetch, "_circuit_record_fail", lambda _k: False)
    monkeypatch.setattr(reg52_fetch, "_circuit_allows", lambda _k: True, raising=False)
    assert getattr(reg52_fetch, f"_fetch_{fetch}_reg52_html")(Session(), "D00001", "甲乙丙") is None
    assert len(asked) == tries and len(failed) == 1
