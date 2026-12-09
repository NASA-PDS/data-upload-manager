"""
Regression tests for the COGNITO credential check in pds_status_client.main.

A missing username OR password must raise the same ValueError as pds_ingress_client.
"""
from argparse import Namespace
from unittest.mock import patch

import pytest
from pds.ingress.client import pds_status_client


class StopAfterAuthentication(RuntimeError):
    """Raised by the mocked authentication call to halt main() once credentials pass."""


def _run_main(username, password, tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}")
    args = Namespace(config_path=None, log_level=None, node="sbn", manifest_path=str(manifest))
    config = {"COGNITO": {"username": username, "password": password}}

    with patch.object(pds_status_client.ConfigUtil, "get_config", return_value=config), patch.object(
        pds_status_client, "get_logger"
    ), patch.object(
        pds_status_client.AuthUtil, "perform_cognito_authentication", side_effect=StopAfterAuthentication
    ) as mock_auth:
        try:
            pds_status_client.main(args)
        finally:
            _run_main.auth_called = mock_auth.called


@pytest.mark.parametrize(
    "username,password",
    [("", "secret"), ("user", ""), ("", "")],
    ids=["missing-username", "missing-password", "missing-both"],
)
def test_missing_credentials_raise(username, password, tmp_path):
    """Missing username, password, or both raises ValueError before authentication."""
    with pytest.raises(ValueError, match="Username and Password must be specified"):
        _run_main(username, password, tmp_path)

    assert not _run_main.auth_called


def test_valid_credentials_proceed_to_authentication(tmp_path):
    """Valid credentials pass the check and reach the authentication call."""
    with pytest.raises(StopAfterAuthentication):
        _run_main("user", "secret", tmp_path)

    assert _run_main.auth_called
