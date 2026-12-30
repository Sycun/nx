from typing import Annotated, Any, Self, cast
from urllib.parse import quote, unquote

from pydantic import (
    BaseModel,
    Field,
    PostgresDsn,
    RedisDsn,
    field_validator,
    model_validator,
)

from .fields import (
    LogLevel,
    LogMode,
    PostgresHost,
    PostgresName,
    PostgresPassword,
    PostgresPort,
    PostgresUser,
    ServerPort,
)


class ConfigModel(BaseModel):
    log_level: LogLevel = "DEBUG"
    log_mode: LogMode = "text"
    log_context: bool = True
    log_stack: bool = True
    server_host: str = "0.0.0.0"
    server_port: ServerPort = 8765
    postgres_url: PostgresDsn = PostgresDsn("postgresql://nx:nx@postgres:5432/nx")
    redis_url: RedisDsn = RedisDsn("redis://redis")
    postgres_replica_url: Annotated[
        PostgresDsn | None,
        Field(
            title="Postgres read replica URL",
            description=(
                "Read-only replica for queries run with readonly=True; "
                "unset or unreachable = use POSTGRES_URL. A query on a replica "
                "connection that drops fails, later ones use POSTGRES_URL"
            ),
        ),
    ] = None

    # database connection overrides
    # The folowing fields are used to override the default connection settings
    # provided by POSTGRES_URL

    postgres_host: PostgresHost = None
    postgres_port: PostgresPort = None
    postgres_name: PostgresName = None
    postgres_user: PostgresUser = None
    postgres_password: PostgresPassword = None

    #
    # Database tweaks
    #

    postgres_pool_size: Annotated[
        int,
        Field(
            ge=1,
            title="Default Postgres pool size",
        ),
    ] = 10

    postgres_max_inactive_connection_lifetime: Annotated[
        int,
        Field(
            title="Postgres inactive connection lifetime",
            ge=0,
        ),
    ] = 300

    postgres_tcp_timeout: Annotated[
        int,
        Field(
            title="Postgres TCP Timeout",
            description=(
                "Seconds before a connection to an unresponsive server is dropped; "
                "0 = OS default"
            ),
            ge=0,
            le=86400,
        ),
    ] = 30

    #
    # Tools setup
    #

    tool_uuid_use_hyphens: bool = False

    @field_validator("log_level", mode="before")
    @classmethod
    def validate_log_level(cls, v: Any) -> LogLevel:
        assert isinstance(v, str), "Log level must be a string"
        return cast("LogLevel", v.upper())

    @model_validator(mode="after")
    def construct_final_postgres_url(self) -> Self:
        """Synchronize the postgres_url with the individual fields.

        Override values are plain text and get percent-encoded here. A
        multi-host URL keeps all its hosts: host and port overrides are then
        refused, and postgres_host and postgres_port stay unset.
        """
        hosts = self.postgres_url.hosts()
        single = len(hosts) == 1
        if not single and (
            self.postgres_host is not None or self.postgres_port is not None
        ):
            raise ValueError(
                "Postgres host and port overrides need a single-host POSTGRES_URL"
            )

        # The userinfo of a multi-host URL sits on its first host
        first = hosts[0]
        if self.postgres_user is not None:
            first["username"] = quote(self.postgres_user, safe="")
        if self.postgres_password is not None:
            first["password"] = quote(self.postgres_password, safe="")
        if single:
            if self.postgres_host is not None:
                first["host"] = self.postgres_host
            if self.postgres_port is not None:
                first["port"] = self.postgres_port
            first["port"] = first["port"] or 5432
        if not first["host"]:
            raise ValueError("Postgres host is not set")
        database = (
            (self.postgres_url.path or "/")[1:]
            if self.postgres_name is None
            else quote(self.postgres_name, safe="")
        )

        # rebuild the URL with the overrides, keeping its query (sslmode...)

        self.postgres_url = PostgresDsn.build(
            scheme="postgresql",
            hosts=hosts,
            path=database,
            query=self.postgres_url.query,
        )

        # and populate the fields again, decoded, so all values are in sync

        first = self.postgres_url.hosts()[0]
        self.postgres_host = first["host"] if single else None
        self.postgres_port = first["port"] if single else None
        self.postgres_name = unquote((self.postgres_url.path or "/")[1:])
        self.postgres_user = first["username"] and unquote(first["username"])
        self.postgres_password = first["password"] and unquote(first["password"])

        return self

    def initialize(self, **kwargs: Any) -> None:
        _ = kwargs
