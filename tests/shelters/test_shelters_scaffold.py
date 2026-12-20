"""Member 3 test placeholders – Shelter Requirements & Cold-Night Trigger."""
import pytest
from app.lambda_handlers.shelter_handler import lambda_handler, scheduled_weather_handler
from tests.conftest import build_http_api_v2_event


@pytest.mark.shelters
@pytest.mark.lambda_handler
def test_shelter_lambda_status_scaffold(mock_lambda_context):
    event = build_http_api_v2_event("GET", "/api/v1/shelters/status")
    response = lambda_handler(event, mock_lambda_context)
    assert response["statusCode"] == 200


@pytest.mark.shelters
@pytest.mark.lambda_handler
def test_scheduled_weather_handler_scaffold(mock_lambda_context):
    response = scheduled_weather_handler({"source": "aws.events"}, mock_lambda_context)
    assert response["status"] == "scaffold_ready"
