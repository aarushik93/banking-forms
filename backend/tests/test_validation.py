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
    "PO Box 12",
    "p.o. box 12",
    "PO  BOX 12",
    "P.O.Box 12",
    "pobox 12",
    "GPO Box 1234",
    "G.P.O. Box 1234",
    "Post Office Box 7",
    "Locked Bag 5",
    "Private Bag 3",
    "Parcel Locker 1023456789",
    "  po   box   9  ",
    "PO Box12",
    "POBox123",
    "GPO Box1234",
    "Locked Bag5",
    "Parcel Locker10234",
    "P/O Box 1",
    "PO-Box 1",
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


@pytest.mark.parametrize(
    "line1,line2,city",
    [
        ("12 Boxhill Road", None, "Sydney"),
        ("3 Station Street", None, "Box Hill"),
        ("7 Box Street", "Unit 4", "Melbourne"),
        ("1 Post Office Lane", None, "Hobart"),
        ("15 Expo Boulevard", None, "Brisbane"),
        ("9 Lockedbay Avenue", "Apartment 2", "Perth"),
    ],
)
def test_street_address_accepted(client, line1, line2, city):
    app_id, headers = _create(client)
    sections = valid_sections()
    sections["address"].update({"line1": line1, "line2": line2, "city": city})
    resp = client.put(f"/api/v1/applications/{app_id}", json=sections, headers=headers)
    assert resp.status_code == 200, resp.text
