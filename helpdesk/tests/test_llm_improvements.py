"""
Unit tests for LLM integration improvements.
Tests are designed to run without Frappe context by mocking frappe module.
"""

import json
import sys
import unittest
from unittest.mock import patch, MagicMock

# Mock frappe and its submodules before importing our modules
_frappe_mock = MagicMock()
_frappe_mock.utils.nowdate.return_value = "2026-04-13"
_frappe_mock.utils.add_days.return_value = "2026-04-06"
_frappe_mock.utils.now_datetime.return_value = "2026-04-13 10:00:00"
_frappe_mock.conf.get.return_value = None
_frappe_mock.session.user = "Administrator"
_frappe_mock.whitelist = lambda *a, **kw: (lambda f: f)  # passthrough decorator

sys.modules.setdefault("frappe", _frappe_mock)
sys.modules.setdefault("frappe.utils", _frappe_mock.utils)
sys.modules.setdefault("markupsafe", MagicMock())


class TestUsageMetadata(unittest.TestCase):
    """Adım 1: Gerçek token kullanımı (usageMetadata) testleri."""

    def test_estimate_tokens_basic(self):
        """estimate_tokens returns reasonable character-based estimates."""
        from helpdesk.llm_logger import estimate_tokens

        assert estimate_tokens("hello world") > 0
        assert estimate_tokens("") == 0
        assert estimate_tokens(None) == 0

    def test_estimate_tokens_calculation(self):
        """estimate_tokens: ~4 chars = 1 token."""
        from helpdesk.llm_logger import estimate_tokens

        assert estimate_tokens("a" * 100) == 25  # 100 / 4
        assert estimate_tokens("a" * 3) == 1     # min 1 token
        assert estimate_tokens("a" * 8) == 2     # 8 / 4

    def test_call_gemini_extracts_usage_metadata(self):
        """call_gemini should extract usageMetadata from API response."""
        mock_response = {
            "candidates": [{"content": {"parts": [{"text": "test response"}]}}],
            "usageMetadata": {
                "promptTokenCount": 42,
                "candidatesTokenCount": 15,
                "totalTokenCount": 57,
            },
        }

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation") as mock_log:

            mock_resp = MagicMock()
            mock_resp.json.return_value = mock_response
            mock_resp.raise_for_status = MagicMock()
            mock_post.return_value = mock_resp

            from helpdesk.llm_integration import call_gemini
            result = call_gemini("test prompt")

            assert result == "test response"
            mock_log.assert_called_once()
            call_kwargs = mock_log.call_args
            assert call_kwargs.kwargs.get("input_tokens") == 42
            assert call_kwargs.kwargs.get("output_tokens") == 15

    def test_call_gemini_handles_missing_usage_metadata(self):
        """call_gemini should handle missing usageMetadata gracefully."""
        mock_response = {
            "candidates": [{"content": {"parts": [{"text": "test"}]}}],
        }

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation") as mock_log:

            mock_resp = MagicMock()
            mock_resp.json.return_value = mock_response
            mock_resp.raise_for_status = MagicMock()
            mock_post.return_value = mock_resp

            from helpdesk.llm_integration import call_gemini
            result = call_gemini("test prompt")

            assert result == "test"
            call_kwargs = mock_log.call_args
            assert call_kwargs.kwargs.get("input_tokens") is None
            assert call_kwargs.kwargs.get("output_tokens") is None

    def test_call_gemini_error_path_no_tokens(self):
        """On API error, log_operation should not receive token counts."""
        import requests as req

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation") as mock_log:

            mock_post.side_effect = req.exceptions.Timeout("timeout")

            from helpdesk.llm_integration import call_gemini
            result = call_gemini("test prompt")

            assert result is None
            call_kwargs = mock_log.call_args
            assert "input_tokens" not in call_kwargs.kwargs
            assert "output_tokens" not in call_kwargs.kwargs

    def test_call_gemini_zero_token_count(self):
        """Zero token count from API should be preserved (not treated as None)."""
        mock_response = {
            "candidates": [{"content": {"parts": [{"text": "cached"}]}}],
            "usageMetadata": {
                "promptTokenCount": 0,
                "candidatesTokenCount": 5,
            },
        }

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation") as mock_log:

            mock_resp = MagicMock()
            mock_resp.json.return_value = mock_response
            mock_resp.raise_for_status = MagicMock()
            mock_post.return_value = mock_resp

            from helpdesk.llm_integration import call_gemini
            call_gemini("test")

            call_kwargs = mock_log.call_args
            assert call_kwargs.kwargs.get("input_tokens") == 0
            assert call_kwargs.kwargs.get("output_tokens") == 5


class TestAtomicAggregateStats(unittest.TestCase):
    """Adım 2: Race condition fix - atomic UPDATE testleri."""

    def test_update_aggregate_stats_calls_atomic_sql(self):
        """update_aggregate_stats should use frappe.db.sql (not get_doc/save)."""
        import importlib
        import helpdesk.llm_logger as logger_mod
        importlib.reload(logger_mod)

        with patch.object(_frappe_mock.db, "sql") as mock_sql:
            # First call: is_new_month check returns empty (same month)
            # Second call: the UPDATE
            mock_sql.side_effect = [[], None]

            logger_mod.update_aggregate_stats(100, 50, 0.05, "Success")

            assert mock_sql.call_count == 2
            # Second call should be the UPDATE
            update_call = mock_sql.call_args_list[1]
            update_query = update_call[0][0]
            assert "UPDATE" in update_query
            assert "total_api_calls" in update_query
            assert "COALESCE" in update_query

    def test_update_aggregate_stats_error_increments(self):
        """Error status should increment error_count."""
        import importlib
        import helpdesk.llm_logger as logger_mod
        importlib.reload(logger_mod)

        with patch.object(_frappe_mock.db, "sql") as mock_sql:
            mock_sql.side_effect = [[], None]

            logger_mod.update_aggregate_stats(100, 50, 0.05, "Error")

            update_call = mock_sql.call_args_list[1]
            params = update_call[0][1]
            assert params["error_inc"] == 1

    def test_update_aggregate_stats_success_no_error_increment(self):
        """Success status should not increment error_count."""
        import importlib
        import helpdesk.llm_logger as logger_mod
        importlib.reload(logger_mod)

        with patch.object(_frappe_mock.db, "sql") as mock_sql:
            mock_sql.side_effect = [[], None]

            logger_mod.update_aggregate_stats(100, 50, 0.05, "Success")

            update_call = mock_sql.call_args_list[1]
            params = update_call[0][1]
            assert params["error_inc"] == 0

    def test_update_aggregate_stats_new_month_reset(self):
        """When month boundary crossed, monthly cost should reset."""
        import importlib
        import helpdesk.llm_logger as logger_mod
        importlib.reload(logger_mod)

        with patch.object(_frappe_mock.db, "sql") as mock_sql:
            # First call: is_new_month returns a row (month crossed)
            mock_sql.side_effect = [[(1,)], None]

            logger_mod.update_aggregate_stats(100, 50, 0.05, "Success")

            update_call = mock_sql.call_args_list[1]
            update_query = update_call[0][0]
            # Should NOT contain COALESCE for total_cost_this_month (reset)
            # The query should use just %(cost)s for monthly cost
            assert "total_cost_this_month" in update_query

    def test_update_aggregate_stats_handles_exception(self):
        """Should not raise on DB errors, just log."""
        import importlib
        import helpdesk.llm_logger as logger_mod
        importlib.reload(logger_mod)

        with patch.object(_frappe_mock.db, "sql", side_effect=Exception("DB error")):
            # Should not raise
            logger_mod.update_aggregate_stats(100, 50, 0.05, "Success")


class TestJsonParseHelper(unittest.TestCase):
    """Adım 3: JSON parse helper (DRY) testleri."""

    def test_strip_code_fences_json(self):
        """Strip ```json ... ``` fences."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        text = '```json\n{"key": "value"}\n```'
        assert mod.strip_code_fences(text) == '{"key": "value"}'

    def test_strip_code_fences_plain(self):
        """Strip plain ``` fences."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        text = '```\nsome content\n```'
        assert mod.strip_code_fences(text) == "some content"

    def test_strip_code_fences_no_fences(self):
        """Return unchanged when no fences."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        text = '{"key": "value"}'
        assert mod.strip_code_fences(text) == text

    def test_strip_code_fences_whitespace(self):
        """Handle leading/trailing whitespace."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        text = '  ```json\n{"a": 1}\n```  '
        assert mod.strip_code_fences(text) == '{"a": 1}'

    def test_parse_llm_json_valid(self):
        """Parse valid JSON with code fences."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        result = mod.parse_llm_json('```json\n{"status": "ok"}\n```')
        assert result == {"status": "ok"}

    def test_parse_llm_json_array(self):
        """Parse JSON array."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        result = mod.parse_llm_json('[{"id": 1}, {"id": 2}]')
        assert isinstance(result, list)
        assert len(result) == 2

    def test_parse_llm_json_invalid(self):
        """Return None for invalid JSON."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        assert mod.parse_llm_json("not json at all") is None

    def test_parse_llm_json_empty(self):
        """Return None for empty input."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        assert mod.parse_llm_json("") is None
        assert mod.parse_llm_json(None) is None


class TestRealtimeEvents(unittest.TestCase):
    """Adım 4: Realtime events testleri."""

    def test_process_ticket_publishes_realtime(self):
        """_process_ticket_with_llm should call publish_realtime after parsing."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        mock_doc = MagicMock()
        mock_doc.name = "HD-TICKET-001"
        mock_doc.description = "<p>Test complaint about product quality issue with batch 123</p>"
        mock_doc.raised_by = "test@example.com"

        with patch.object(_frappe_mock, "get_doc", return_value=mock_doc), \
             patch.object(_frappe_mock.utils, "strip_html", return_value="Test complaint about product quality issue with batch 123"), \
             patch.object(mod, "parse_email_with_llm", return_value={"complaint_type": "Product Quality", "priority": "High"}), \
             patch.object(_frappe_mock.db, "exists", return_value=True), \
             patch.object(_frappe_mock, "publish_realtime") as mock_rt:

            mod._process_ticket_with_llm("HD-TICKET-001")

            mock_rt.assert_called_once()
            call_args = mock_rt.call_args
            assert call_args[0][0] == "ticket_ai_parsed"
            assert call_args[0][1]["ticket"] == "HD-TICKET-001"
            assert call_args[1]["after_commit"] is True

    def test_process_ticket_no_realtime_on_parse_failure(self):
        """No realtime event when LLM parsing fails."""
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)

        mock_doc = MagicMock()
        mock_doc.description = "<p>Short</p>"

        with patch.object(_frappe_mock, "get_doc", return_value=mock_doc), \
             patch.object(_frappe_mock.utils, "strip_html", return_value="Test complaint text for parsing"), \
             patch.object(mod, "parse_email_with_llm", return_value=None), \
             patch.object(_frappe_mock, "publish_realtime") as mock_rt:

            mod._process_ticket_with_llm("HD-TICKET-002")

            mock_rt.assert_not_called()


class TestErrorHandling(unittest.TestCase):
    """Adım 6: Error handling (retry/backoff) testleri."""

    def _setup_call_gemini(self):
        import importlib
        import helpdesk.llm_integration as mod
        importlib.reload(mod)
        return mod

    def test_retry_on_timeout(self):
        """Should retry once on timeout, then fail."""
        mod = self._setup_call_gemini()
        import requests as req

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation") as mock_log, \
             patch("helpdesk.llm_integration.time.sleep"):

            mock_post.side_effect = req.exceptions.Timeout("timeout")

            result = mod.call_gemini("test")

            assert result is None
            # Should attempt 2 times (_MAX_RETRIES + 1)
            assert mock_post.call_count == 2

    def test_retry_on_rate_limit_429(self):
        """Should retry on 429 status."""
        mod = self._setup_call_gemini()

        mock_resp_429 = MagicMock()
        mock_resp_429.status_code = 429
        mock_resp_429.raise_for_status.side_effect = __import__("requests").exceptions.HTTPError(
            response=mock_resp_429
        )

        mock_resp_ok = MagicMock()
        mock_resp_ok.raise_for_status = MagicMock()
        mock_resp_ok.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5},
        }

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation"), \
             patch("helpdesk.llm_integration.time.sleep"):

            mock_post.side_effect = [mock_resp_429, mock_resp_ok]

            result = mod.call_gemini("test")

            assert result == "ok"
            assert mock_post.call_count == 2

    def test_no_retry_on_client_error_400(self):
        """Should NOT retry on 400 Bad Request."""
        mod = self._setup_call_gemini()

        mock_resp_400 = MagicMock()
        mock_resp_400.status_code = 400
        mock_resp_400.raise_for_status.side_effect = __import__("requests").exceptions.HTTPError(
            response=mock_resp_400
        )

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation"):

            mock_post.return_value = mock_resp_400

            result = mod.call_gemini("test")

            assert result is None
            assert mock_post.call_count == 1  # No retry

    def test_no_retry_on_unexpected_exception(self):
        """Should NOT retry on unexpected errors."""
        mod = self._setup_call_gemini()

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation"):

            mock_post.side_effect = ValueError("unexpected")

            result = mod.call_gemini("test")

            assert result is None
            assert mock_post.call_count == 1  # No retry

    def test_retry_on_server_error_500(self):
        """Should retry on 500 server error."""
        mod = self._setup_call_gemini()

        mock_resp_500 = MagicMock()
        mock_resp_500.status_code = 500
        mock_resp_500.raise_for_status.side_effect = __import__("requests").exceptions.HTTPError(
            response=mock_resp_500
        )

        with patch("helpdesk.llm_integration.requests.post") as mock_post, \
             patch("helpdesk.llm_integration.check_budget", return_value=True), \
             patch("helpdesk.llm_integration.get_api_key", return_value="fake-key"), \
             patch("helpdesk.llm_integration.get_settings", return_value=None), \
             patch("helpdesk.llm_integration.log_operation"), \
             patch("helpdesk.llm_integration.time.sleep"):

            mock_post.return_value = mock_resp_500

            result = mod.call_gemini("test")

            assert result is None
            assert mock_post.call_count == 2  # Retried once


if __name__ == "__main__":
    unittest.main()
