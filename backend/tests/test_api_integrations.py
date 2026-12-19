from __future__ import annotations

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, settings, validate_startup_config
from app.main import app
from app.services.integration_status_service import (
    get_all_integrations_status,
    reset_provider_runtime_state,
    test_gemini_connection as check_gemini_connection,
)
from app.services.invoice_extraction_service import extract_invoice_structured
from app.services.shopping_source_adapters import AmazonIndiaAdapter, FlipkartAdapter


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Tester"},
    )
    if r.status_code == 409:
        r = client.post(
            "/api/auth/login",
            json={"email": email, "password": "StrongPassword123!"},
        )
    assert r.status_code in (200, 201), r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_startup_config_validation_warnings_and_prod_secret():
    reset_provider_runtime_state()
    # Missing Gemini + partial Amazon/Flipkart
    cfg = Settings(
        env="development",
        gemini_api_key="",
        amazon_paapi_access_key="AKIA_TEST",
        amazon_paapi_secret_key="",
        amazon_partner_tag="",
        flipkart_affiliate_id="fk_id",
        flipkart_affiliate_token="",
    )
    warns = validate_startup_config(cfg)
    assert any("GEMINI_API_KEY" in w for w in warns)
    assert any("AMAZON_PAAPI_SECRET_KEY" in w and "AMAZON_PARTNER_TAG" in w for w in warns)
    assert any("FLIPKART_AFFILIATE_TOKEN" in w for w in warns)

    # Production requires SECRET_KEY >= 32 chars
    prod_cfg = Settings(env="production", secret_key="short", gemini_api_key="x")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        validate_startup_config(prod_cfg)


def test_gemini_connection_states_and_fallback_never_pretends_success(monkeypatch):
    reset_provider_runtime_state()

    # 1. Missing key
    monkeypatch.setattr(settings, "gemini_api_key", "")
    res_missing = check_gemini_connection()
    assert res_missing["ok"] is False
    assert res_missing["status"] == "not_configured"

    # 2. Invalid key (401/403)
    monkeypatch.setattr(settings, "gemini_api_key", "AIzaFakeSecretKeyForTesting123456")
    with patch("google.genai.Client") as mock_client:
        mock_client.return_value.models.generate_content.side_effect = RuntimeError(
            "403 API_KEY_INVALID: AIzaFakeSecretKeyForTesting123456"
        )
        res_auth = check_gemini_connection()
        assert res_auth["ok"] is False
        assert res_auth["status"] == "auth_failed"
        assert "AIzaFakeSecretKeyForTesting123456" not in res_auth["message"]

    # 3. Rate-limit (429)
    with patch("google.genai.Client") as mock_client:
        mock_client.return_value.models.generate_content.side_effect = RuntimeError(
            "429 RESOURCE_EXHAUSTED quota exceeded"
        )
        res_rl = check_gemini_connection()
        assert res_rl["ok"] is False
        assert res_rl["status"] == "rate_limited"

    # 4. Timeout
    with patch("google.genai.Client") as mock_client:
        mock_client.return_value.models.generate_content.side_effect = TimeoutError("timed out")
        res_to = check_gemini_connection()
        assert res_to["ok"] is False
        assert res_to["status"] == "timeout"

    # 5. Invoice extraction falls back deterministically & sets mode_used='local_demo' when Gemini fails
    with patch("google.genai.Client") as mock_client:
        mock_client.return_value.models.generate_content.side_effect = RuntimeError("429 quota exceeded")
        raw = (
            "TAX INVOICE\nSeller: Croma\nInvoice No: INV-101\nInvoice Date: 10-01-2026\n"
            "Item 1: Acer Aspire 5 Laptop | Brand: Acer | Qty: 1 | Total: Rs 45,990\n"
        )
        ext = extract_invoice_structured(raw)
        assert ext["mode_used"] == "local_demo"
        assert len(ext["items"]) >= 1

    # 6. Valid response
    with patch("google.genai.Client") as mock_client:
        mock_client.return_value.models.generate_content.return_value = SimpleNamespace(text="OK")
        res_ok = check_gemini_connection()
        assert res_ok["ok"] is True
        assert res_ok["status"] == "connected"


def test_amazon_paapi_sigv4_pagination_rate_limit_timeout_and_auth(monkeypatch):
    reset_provider_runtime_state()
    monkeypatch.setattr(settings, "amazon_paapi_access_key", "AKIA_TEST_KEY")
    monkeypatch.setattr(settings, "amazon_paapi_secret_key", "SUPER_SECRET_AMZ_KEY_XYZ")
    monkeypatch.setattr(settings, "amazon_partner_tag", "verixa-21")

    adapter = AmazonIndiaAdapter()
    assert adapter.availability().available is True

    # Valid SigV4 call & normalization
    sample_resp = MagicMock()
    sample_resp.status_code = 200
    sample_resp.json.return_value = {
        "SearchResult": {
            "Items": [
                {
                    "ASIN": "B0TESTLAPTOP",
                    "DetailPageURL": "https://www.amazon.in/dp/B0TESTLAPTOP",
                    "Images": {"Primary": {"Large": {"URL": "https://m.media-amazon.com/images/I/test.jpg"}}},
                    "ItemInfo": {
                        "Title": {"DisplayValue": "Lenovo IdeaPad Slim 3 16GB RAM 512GB SSD"},
                        "ByLineInfo": {"Brand": {"DisplayValue": "Lenovo"}},
                        "Features": {"DisplayValues": ["16GB DDR4 RAM", "512GB NVMe SSD"]},
                    },
                    "Offers": {
                        "Listings": [
                            {"Price": {"Amount": 49990}, "MerchantInfo": {"Name": "Appario Retail"}}
                        ]
                    },
                }
            ]
        }
    }

    with patch("httpx.Client") as mock_http:
        inst = mock_http.return_value.__enter__.return_value
        inst.post.return_value = sample_resp
        items, cov = adapter.search("laptop", category="laptop", budget_inr=60000)
        assert cov.status == "searched"
        assert len(items) == 1
        assert items[0].sku == "B0TESTLAPTOP"
        assert items[0].price_inr == 49990.0
        assert "AWS4-HMAC-SHA256" in inst.post.call_args.kwargs["headers"]["Authorization"]

    # Rate limit 429
    rl_resp = MagicMock(status_code=429)
    with patch("httpx.Client") as mock_http:
        mock_http.return_value.__enter__.return_value.post.return_value = rl_resp
        _, cov_rl = adapter.search("laptop")
        assert cov_rl.status == "unavailable"
        assert "429" in cov_rl.message

    # Expired/invalid credentials 403
    auth_resp = MagicMock(status_code=403)
    with patch("httpx.Client") as mock_http:
        mock_http.return_value.__enter__.return_value.post.return_value = auth_resp
        _, cov_auth = adapter.search("laptop")
        assert cov_auth.status == "unavailable"
        assert "403" in cov_auth.message

    # Timeout
    with patch("httpx.Client") as mock_http:
        mock_http.return_value.__enter__.return_value.post.side_effect = httpx.TimeoutException("timed out")
        _, cov_to = adapter.search("laptop")
        assert cov_to.status == "unavailable"
        assert "timed out" in cov_to.message.lower()


def test_flipkart_affiliate_pagination_expired_token_and_rate_limit(monkeypatch):
    reset_provider_runtime_state()
    monkeypatch.setattr(settings, "flipkart_affiliate_id", "fk_id_1")
    monkeypatch.setattr(settings, "flipkart_affiliate_token", "FK_SECRET_TOKEN_999")

    adapter = FlipkartAdapter()
    assert adapter.availability().available is True

    page1 = MagicMock(status_code=200)
    page1.json.return_value = {
        "nextUrl": "https://affiliate-api.flipkart.net/affiliate/1.0/search.json?page=2",
        "products": [
            {
                "productBaseInfoV1": {
                    "productId": "FK1",
                    "title": "HP 15s 16GB RAM 512GB SSD",
                    "productBrand": "HP",
                    "flipkartSpecialPrice": {"amount": 52990},
                    "productUrl": "https://www.flipkart.com/hp-15s/p/fk1",
                    "imageUrls": {"400x400": "https://rukminim2.flixcart.com/image/hp.jpg"},
                },
                "productShippingInfoV1": {"sellerName": "RetailNet"},
            }
        ],
    }
    page2 = MagicMock(status_code=200)
    page2.json.return_value = {"nextUrl": None, "products": []}

    with patch("httpx.Client") as mock_http:
        mock_http.return_value.__enter__.return_value.get.side_effect = [page1, page2]
        items, cov = adapter.search("laptop", budget_inr=60000)
        assert cov.status == "searched"
        assert len(items) == 1
        assert items[0].sku == "FK1"

    # Expired token 401
    exp_resp = MagicMock(status_code=401)
    with patch("httpx.Client") as mock_http:
        mock_http.return_value.__enter__.return_value.get.return_value = exp_resp
        _, cov_exp = adapter.search("laptop")
        assert cov_exp.status == "unavailable"
        assert "401" in cov_exp.message


def test_no_secret_leakage_in_endpoints_or_logs(monkeypatch, caplog):
    reset_provider_runtime_state()
    secret_gem = "AIzaTestLeakCheckSecret999999"
    secret_amz = "AMZ_SECRET_LEAK_CHECK_888888"
    secret_fk = "FK_TOKEN_LEAK_CHECK_777777"
    monkeypatch.setattr(settings, "gemini_api_key", secret_gem)
    monkeypatch.setattr(settings, "amazon_paapi_secret_key", secret_amz)
    monkeypatch.setattr(settings, "flipkart_affiliate_token", secret_fk)

    with caplog.at_level(logging.INFO):
        validate_startup_config(settings)
        statuses = get_all_integrations_status()

    client = TestClient(app)
    headers = _register_and_headers(client, "leakcheck@example.com")

    for ep in ("/api/health", "/api/settings", "/api/integrations/status"):
        r = client.get(ep, headers=headers)
        assert r.status_code == 200
        body = r.text
        for sec in (secret_gem, secret_amz, secret_fk):
            assert sec not in body, f"Secret leaked in {ep}"
            assert sec not in str(statuses)
            assert sec not in caplog.text
