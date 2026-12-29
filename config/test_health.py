import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_ok(client):
	response = client.get(reverse("health"))
	assert response.status_code == 200
	assert response.json() == {"ok": True, "service": "kaku-api"}
