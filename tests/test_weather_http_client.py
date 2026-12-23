from unittest.mock import Mock, patch

import pytest
import requests

import api_client

URL = "https://api.openweathermap.org/data/2.5/weather"
SECRET = "secret-for-test"


def test_get_passes_params_and_timeout():
    response = Mock()
    response.json.return_value = {"name": "London"}
    with patch.object(api_client.requests, "get", return_value=response) as send:
        assert api_client.get(URL, {"appid": SECRET, "lat": 0}, timeout=3) == {"name": "London"}
    send.assert_called_once_with(URL, params={"appid": SECRET, "lat": 0}, timeout=3)


@pytest.mark.parametrize("error, expected", [
    (requests.Timeout(SECRET), "время"),
    (requests.ConnectionError(SECRET), "Сетевая"),
    (requests.HTTPError(response=Mock(status_code=401)), "HTTP 401"),
    (requests.HTTPError(response=Mock(status_code=429)), "HTTP 429"),
    (requests.HTTPError(response=Mock(status_code=500)), "HTTP 500"),
    (requests.HTTPError(response=Mock(status_code=503)), "HTTP 503"),
])
def test_errors_hide_key(error, expected):
    with patch.object(api_client.requests, "get", side_effect=error):
        with pytest.raises(api_client.ApiError) as caught:
            api_client.get(URL, {"appid": SECRET})
    assert expected in str(caught.value)
    assert SECRET not in str(caught.value)


def test_invalid_json_hides_key():
    response = Mock()
    response.json.side_effect = requests.exceptions.JSONDecodeError(SECRET, "x", 0)
    with patch.object(api_client.requests, "get", return_value=response):
        with pytest.raises(api_client.ApiError, match="JSON") as caught:
            api_client.get(URL, {"appid": SECRET})
    assert SECRET not in str(caught.value)


def test_get_api_key_from_environment(monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", SECRET)
    assert api_client.get_api_key() == SECRET


def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPENWEATHER_API_KEY", raising=False)
    with patch.object(api_client, "load_dotenv"):
        with pytest.raises(api_client.ApiError, match="OPENWEATHER_API_KEY"):
            api_client.get_api_key()


def test_url_with_query_is_rejected():
    with pytest.raises(api_client.ApiError, match="адрес"):
        api_client.get(URL + "?appid=" + SECRET)
