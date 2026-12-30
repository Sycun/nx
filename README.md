# nx
Very opinionated set of tools

## Read replica

Set `NX_POSTGRES_REPLICA_URL` to send queries run with `readonly=True` to a
read replica. Its data may lag behind the primary. When the replica can't be
reached, those queries use `NX_POSTGRES_URL` for 30 seconds, then the replica
is tried again.

The URL can list several replicas, and should ask for a read-only server:

```
NX_POSTGRES_REPLICA_URL=postgresql://nx:pass@replica1:5432,replica2:5432/nx?target_session_attrs=read-only
```

- Each new connection tries the hosts in order and uses the first one that
  works. This is failover, not load balancing: all reads go to the first
  healthy replica. To spread reads, point the URL at a load balancer or a
  Kubernetes Service in front of the replicas.
- The next host is only tried when a host refuses the connection. A host that
  hangs uses up the whole 10 second connect timeout, and the read falls back
  to the primary instead.
- `target_session_attrs=read-only` refuses a replica that was promoted to
  primary after a failover, so `readonly` queries don't end up running on it.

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
