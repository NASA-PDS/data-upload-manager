import logging

import pds.ingress.util.config_util as config_util
import pytest
from pds.ingress.util.config_util import AuthFileError
from pds.ingress.util.config_util import ConfigUtil


@pytest.fixture(autouse=True)
def reset_config():
    """Clears the cached config singleton before and after each test."""
    config_util.CONFIG = None
    yield
    config_util.CONFIG = None


def write_config(tmp_path, cognito_lines):
    config_path = tmp_path / "client.ini"
    config_path.write_text("[COGNITO]\nclient_id = abc\nregion = us-west-2\n" + cognito_lines + "\n")
    return str(config_path)


def write_auth_file(tmp_path, contents, name="auth"):
    auth_path = tmp_path / name
    auth_path.write_text(contents)
    return auth_path


def test_auth_file_used(tmp_path):
    auth_path = write_auth_file(tmp_path, "user = file_user\npassword = file_pass\n")
    config = ConfigUtil.get_config(write_config(tmp_path, f"auth_file = {auth_path}"))

    assert config["COGNITO"]["username"] == "file_user"
    assert config["COGNITO"]["password"] == "file_pass"


def test_auth_file_takes_precedence_over_inline(tmp_path, caplog):
    auth_path = write_auth_file(tmp_path, "user = file_user\npassword = file_pass\n")
    cognito_lines = f"username = inline_user\npassword = inline_pass\nauth_file = {auth_path}"

    with caplog.at_level(logging.WARNING):
        config = ConfigUtil.get_config(write_config(tmp_path, cognito_lines))

    assert config["COGNITO"]["username"] == "file_user"
    assert config["COGNITO"]["password"] == "file_pass"
    assert "auth_file" in caplog.text


def test_inline_credentials_without_auth_file(tmp_path):
    config = ConfigUtil.get_config(write_config(tmp_path, "username = inline_user\npassword = inline_pass"))

    assert config["COGNITO"]["username"] == "inline_user"
    assert config["COGNITO"]["password"] == "inline_pass"


def test_tilde_expansion(tmp_path, monkeypatch):
    write_auth_file(tmp_path, "user = home_user\npassword = home_pass\n", name="dum_auth")
    monkeypatch.setenv("HOME", str(tmp_path))
    config = ConfigUtil.get_config(write_config(tmp_path, "auth_file = ~/dum_auth"))

    assert config["COGNITO"]["username"] == "home_user"
    assert config["COGNITO"]["password"] == "home_pass"


def test_environment_variable_expansion(tmp_path, monkeypatch):
    write_auth_file(tmp_path, "user = env_user\npassword = env_pass\n", name="dum_auth")
    monkeypatch.setenv("DUM_AUTH_DIR", str(tmp_path))
    config = ConfigUtil.get_config(write_config(tmp_path, "auth_file = $DUM_AUTH_DIR/dum_auth"))

    assert config["COGNITO"]["username"] == "env_user"
    assert config["COGNITO"]["password"] == "env_pass"


def test_missing_auth_file(tmp_path):
    missing = tmp_path / "does_not_exist"

    with pytest.raises(AuthFileError, match="Unable to read auth_file"):
        ConfigUtil.get_config(write_config(tmp_path, f"auth_file = {missing}"))


@pytest.mark.parametrize(
    "contents,missing_key",
    [
        ("password = file_pass\n", "user"),
        ("user = file_user\n", "password"),
        ("user =\npassword = file_pass\n", "user"),
        ("", "user"),
    ],
)
def test_missing_key(tmp_path, contents, missing_key):
    auth_path = write_auth_file(tmp_path, contents)

    with pytest.raises(AuthFileError, match=f"'{missing_key}'"):
        ConfigUtil.get_config(write_config(tmp_path, f"auth_file = {auth_path}"))


def test_auth_file_error_is_value_error():
    assert issubclass(AuthFileError, ValueError)
