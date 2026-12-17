
def test_unauthenticated_user_cannot_access_dashboard(test_client):
    response = test_client.get("/dashboard/summary")

    assert response.status_code == 401


def test_user_a_can_access_own_client(authenticated_client_a, seeded_data):
    client_id = seeded_data["client_a"].id

    response = authenticated_client_a.get(
        f"/clients/{client_id}"
    )

    assert response.status_code == 200


def test_user_a_cannot_access_client_b(authenticated_client_a, seeded_data):
    client_id = seeded_data["client_b"].id

    response = authenticated_client_a.get(
        f"/clients/{client_id}"
    )

    assert response.status_code == 404


def test_user_b_cannot_access_client_a(authenticated_client_b, seeded_data):
    client_id = seeded_data["client_a"].id

    response = authenticated_client_b.get(
        f"/clients/{client_id}"
    )

    assert response.status_code == 404


def test_client_list_only_shows_assigned_clients(authenticated_client_a):
    response = authenticated_client_a.get("/clients")

    assert response.status_code == 200

    client_names = [
        client["name"]
        for client in response.json()
    ]

    assert "Test Client A" in client_names
    assert "Test Client B" not in client_names


def test_dashboard_only_lists_assigned_clients(authenticated_client_a):
    response = authenticated_client_a.get("/dashboard")

    assert response.status_code == 200

    assert "Test Client A" in response.text
    assert "Test Client B" not in response.text


def test_dashboard_summary_requires_login(test_client):
    response = test_client.get("/dashboard/summary")

    assert response.status_code == 401


def test_user_a_cannot_filter_dashboard_by_client_b(
    authenticated_client_a,
    seeded_data,
):
    client_id = seeded_data["client_b"].id

    response = authenticated_client_a.get(
        "/dashboard/summary",
        params={"client_id": client_id},
    )

    assert response.status_code == 404


def test_user_a_cannot_list_client_b_documents(
    authenticated_client_a,
    seeded_data,
):
    client_id = seeded_data["client_b"].id
    financial_year_id = seeded_data["financial_year_b"].id

    response = authenticated_client_a.get(
        f"/clients/{client_id}/financial-years/"
        f"{financial_year_id}/documents"
    )

    assert response.status_code == 404


def test_user_a_cannot_upload_to_client_b(
    authenticated_client_a,
    seeded_data,
):
    client_id = seeded_data["client_b"].id
    financial_year_id = seeded_data["financial_year_b"].id

    response = authenticated_client_a.post(
        f"/clients/{client_id}/financial-years/"
        f"{financial_year_id}/documents",
        files={
            "file": (
                "test.pdf",
                b"%PDF-1.4 test content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 404
