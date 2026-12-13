import jira_client
from jira_client import JiraError


def test_timeout_retries_then_fail_safe(monkeypatch):
    calls = {"n": 0}

    class BoomClient:
        def get(self, *_a, **_k):
            calls["n"] += 1
            raise jira_client.httpx.TimeoutException("timeout")

        def close(self):
            return None

    monkeypatch.setattr(jira_client, "JIRA_INPROCESS", False)
    monkeypatch.setattr(jira_client, "MOCK_JIRA_RETRIES", 3)
    monkeypatch.setattr(jira_client, "_client", lambda: BoomClient())
    monkeypatch.setattr(jira_client, "_sleep", lambda *_a, **_k: None)

    try:
        jira_client.request_json("/projects/ALPHA", "ALPHA")
        assert False, "expected JiraError"
    except JiraError as err:
        assert err.status_code == 504
    assert calls["n"] == 3
