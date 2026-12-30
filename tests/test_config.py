import pytest
from pydantic import ValidationError

from nx.config.config_model import ConfigModel


def test_postgres_overrides_rebuild_url() -> None:
    config = ConfigModel(
        postgres_url="postgresql://nx:nx@postgres:5432/nx",
        postgres_host="db.example",
        postgres_port=6543,
        postgres_name="other",
    )

    assert str(config.postgres_url) == "postgresql://nx:nx@db.example:6543/other"
    assert config.postgres_user == "nx"


def test_postgres_fields_populated_from_url() -> None:
    config = ConfigModel(postgres_url="postgresql://u:p@h:1234/d")

    assert config.postgres_host == "h"
    assert config.postgres_port == 1234
    assert config.postgres_name == "d"
    assert config.postgres_user == "u"
    assert config.postgres_password == "p"  # noqa: S105


@pytest.mark.parametrize(
    ("overrides", "url", "password"),
    [
        # Override values are encoded
        (
            {"postgres_password": "p@ss/word"},
            "postgresql://nx:p%40ss%2Fword@postgres:5432/nx",
            "p@ss/word",
        ),
        # Values from the URL stay encoded in it, and are decoded in the fields
        (
            {"postgres_url": "postgresql://u:p%40x@h/d"},
            "postgresql://u:p%40x@h:5432/d",
            "p@x",
        ),
        # The query is kept
        (
            {"postgres_url": "postgresql://u:p@h/d?sslmode=require"},
            "postgresql://u:p@h:5432/d?sslmode=require",
            "p",
        ),
        # Multi-host URLs pass, also with userinfo overrides
        (
            {
                "postgres_url": "postgresql://u:p@h1:5432,h2:5433/d",
                "postgres_password": "new",
            },
            "postgresql://u:new@h1:5432,h2:5433/d",
            "new",
        ),
    ],
)
def test_postgres_url_round_trips(
    overrides: dict[str, str], url: str, password: str
) -> None:
    config = ConfigModel(**overrides)  # type: ignore[arg-type]

    assert str(config.postgres_url) == url
    assert config.postgres_password == password
    # The rebuilt URL validates again to itself
    again = ConfigModel(postgres_url=config.postgres_url)
    assert str(again.postgres_url) == url


def test_postgres_multi_host_url_leaves_host_and_port_unset() -> None:
    config = ConfigModel(postgres_url="postgresql://u:p@h1:5432,h2:5433/d")

    assert config.postgres_host is None
    assert config.postgres_port is None
    assert config.postgres_name == "d"
    assert config.postgres_user == "u"


def test_postgres_host_override_on_multi_host_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="need a single-host"):
        ConfigModel(
            postgres_url="postgresql://u:p@h1:5432,h2:5433/d",
            postgres_host="other",
        )


def test_postgres_empty_host_override_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Postgres host is not set"):
        ConfigModel(postgres_host="")


@pytest.mark.parametrize(
    "overrides",
    [
        {"postgres_pool_size": 0},
        {"postgres_max_inactive_connection_lifetime": -1},
        {"postgres_tcp_timeout": -1},
        {"postgres_tcp_timeout": 86401},
        {"postgres_port": 0},
    ],
)
def test_invalid_pool_settings_are_rejected(overrides: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        ConfigModel(**overrides)
