from datetime import date

import pytest

from tests.conftest import valid_sections, verify_email


def _create(client) -> tuple[str, dict]:
    created = client.post("/api/v1/applications").json()
    return created["id"], {"X-Resume-Token": created["resume_token"]}


def test_underage_applicant_rejected(client):
    app_id, headers = _create(client)
    sections = valid_sections()
    today = date.today()
    sections["personal"]["date_of_birth"] = f"{today.year - 17}-01-01"
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 422
    assert "18" in resp.text


def test_bad_bsb_rejected(client):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["bank"]["bsb"] = "06-2000"
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 422


def test_bad_postcode_rejected(client):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["address"]["postcode"] = "SW1A 1AA"
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 422


def test_investment_below_minimum_rejected(client):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["investment"]["initial_investment"] = 100
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 422


def test_submit_incomplete_application(client):
    app_id, headers = _create(client)
    sections = {"personal": valid_sections()["personal"]}
    client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    resp = client.post(f"/api/v1/applications/{app_id}/submit", headers=headers)
    assert resp.status_code == 400
    missing = resp.json()["detail"]["missing_sections"]
    assert "investment" in missing and "bank" in missing


def test_submit_without_consent(client):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["declarations"]["consent_kyc"] = False
    client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    verify_email(client, app_id, headers)
    resp = client.post(f"/api/v1/applications/{app_id}/submit", headers=headers)
    assert resp.status_code == 400
    assert "declarations" in resp.json()["detail"]["message"].lower()


def test_submit_unknown_fund(client):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["investment"]["fund_code"] = "NOPE"
    client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    verify_email(client, app_id, headers)
    resp = client.post(f"/api/v1/applications/{app_id}/submit", headers=headers)
    assert resp.status_code == 400
    assert "fund" in resp.json()["detail"]["message"].lower()


POSTAL_ONLY_LINES = [
    "PO Box 123",
    "p.o. box 12",
    "PO  BOX 12",
    "P.O.Box 12",
    "POBox 12",
    "P/O Box 7",
    "GPO Box 1000",
    "G.P.O. Box 1000",
    "Post Office Box 55",
    "Locked Bag 4",
    "LOCKED  BAG 4",
    "Private Bag 9",
    "Parcel Locker 1023456789",
    "Locked Bags 4",
    "P.O, Box 5",
    "Post-Office Box 2",
]

RESIDENTIAL_LINES = [
    "12 Boxhill Road",
    "3 Box Hill Crescent",
    "Unit 4, 12 Station Street",
    "5 Post Office Lane",
    "7 Bagot Road",
    "9 Hippo Boxwood Avenue",
    "12-14 Smith Street",
]


@pytest.mark.parametrize("field", ["line1", "line2"])
@pytest.mark.parametrize("line", POSTAL_ONLY_LINES)
def test_postal_only_address_rejected(client, field, line):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["address"][field] = line
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 422
    assert "residential street address" in resp.text


@pytest.mark.parametrize("line", RESIDENTIAL_LINES)
def test_street_address_with_similar_words_accepted(client, line):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["address"]["line1"] = line
    sections["address"]["city"] = "Box Hill"
    sections["address"]["state"] = "VIC"
    sections["address"]["postcode"] = "3128"
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 200, resp.text
