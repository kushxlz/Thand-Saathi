from botocore.exceptions import ClientError
from ingestion import core


class FakeTable:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def update_item(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return {}


def conditional_error():
    return ClientError(
        {
            "Error": {
                "Code": "ConditionalCheckFailedException",
                "Message": "Condition not met",
            }
        },
        "UpdateItem",
    )


def test_first_checkin_acquires_lock(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(core.common, "table", lambda name: table)

    assert core._acquire_checkin_lock("p1", "chk-1", 1000, 7200)
    assert table.calls[0]["ExpressionAttributeValues"][":expires"] == 8200


def test_active_lock_prevents_second_checkin(monkeypatch):
    table = FakeTable(error=conditional_error())
    monkeypatch.setattr(core.common, "table", lambda name: table)

    assert not core._acquire_checkin_lock("p1", "chk-2", 1000, 7200)


def test_expired_lock_can_be_reacquired(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(core.common, "table", lambda name: table)

    assert core._acquire_checkin_lock("p1", "chk-new", 9000, 7200)
    assert table.calls[0]["ExpressionAttributeValues"][":expires"] == 16200


def test_workflow_releases_its_own_lock(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(core.common, "table", lambda name: table)

    assert core.release_checkin_lock("p1", "chk-1")
    assert "REMOVE active_checkin_id" in table.calls[0]["UpdateExpression"]


def test_old_workflow_cannot_release_newer_lock(monkeypatch):
    table = FakeTable(error=conditional_error())
    monkeypatch.setattr(core.common, "table", lambda name: table)

    assert not core.release_checkin_lock("p1", "chk-old")
