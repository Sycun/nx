# nx
Very opinionated set of tools

## Transaction savepoints

Nested `nx.db.transaction()` blocks share the outer transaction. To undo just
one operation on the same connection, request a savepoint:

```python
async with nx.db.transaction():
    await nx.db.execute("INSERT INTO items (id) VALUES ($1)", 1)
    try:
        async with nx.db.transaction(savepoint=True):
            await nx.db.execute("INSERT INTO items (id) VALUES ($1)", 2)
    except asyncpg.UniqueViolationError:
        pass
    # The outer transaction is still usable if item 2 already existed.
```

Catch database errors **outside** the savepoint block so asyncpg can roll it
back. A successful block releases its savepoint and defers its `on_commit`
hooks until the outer transaction commits. Rollback discards the block's hooks.
With no active transaction, `savepoint=True` starts a normal transaction.

Each savepoint creates a PostgreSQL subtransaction. More than 64 open
subtransactions can overflow the per-backend cache and slow visibility checks
in other sessions. Avoid a savepoint per row in large batches.

## Testing

Run the fast test suite with:

```bash
uv run pytest -m "not integration"
```

Run the integration suite against Docker-backed Postgres and Redis with:

```bash
make test-integration
```

That starts the services, runs the suite and tears them down again. To iterate
against a stack you keep running yourself:

```bash
docker compose -f docker-compose.test.yml up -d
uv run pytest -m integration
docker compose -f docker-compose.test.yml down
```

`NX_POSTGRES_URL` and `NX_REDIS_URL` override the services the suite connects
to; they default to the ports in `docker-compose.test.yml`. Set
`NX_POSTGRES_REPLICA_URL` (the compose file's streaming replica is
`postgresql://nx:nx@127.0.0.1:55433/nx_test`) to test read replica support
against a real standby; without it those tests use the primary set read-only. Each test works in
its own Redis namespace and its own Postgres table, so the suite can be re-run
against long-lived services without resetting them.
