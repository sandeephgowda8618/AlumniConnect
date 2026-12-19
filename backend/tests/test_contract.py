import pytest

from scripts.openapi_contract import CONTRACT, current_contract


@pytest.mark.qa("UX-004", partial=("UX-004",))
def test_committed_contract_is_current():
    assert CONTRACT.read_text() == current_contract(), (
        "The API changed. If that is intended, run: python scripts/openapi_contract.py"
    )
