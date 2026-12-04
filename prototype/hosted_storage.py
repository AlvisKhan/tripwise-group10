"""Postgres storage for the hosted app; the local demo continues to use SQLite."""

from contextlib import contextmanager


class PostgresSession:
    def __init__(self, connection, lock_key):
        self.connection = connection
        self.lock_key = lock_key

    def execute(self, sql, params=()):
        if sql == 'BEGIN IMMEDIATE':
            return self.connection.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', (self.lock_key,))
        if 'ORDER BY rowid' in sql:
            sql = sql.replace('ORDER BY rowid', 'ORDER BY sequence')
        if sql.startswith('INSERT INTO destination_itineraries VALUES'):
            sql = sql.replace('destination_itineraries VALUES', 'destination_itineraries (id,profile,destination,plan) VALUES')
        return self.connection.execute(sql.replace('?', '%s'), params)


@contextmanager
def connect(database_url, lock_key):
    import psycopg

    with psycopg.connect(database_url, connect_timeout=8) as connection:
        with connection.transaction():
            connection.execute('SELECT pg_advisory_xact_lock(27182)')
            connection.execute('CREATE TABLE IF NOT EXISTS models (profile TEXT PRIMARY KEY, B TEXT, f TEXT)')
            connection.execute('CREATE TABLE IF NOT EXISTS feedback (id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, profile TEXT, item TEXT, reward REAL)')
            connection.execute('CREATE TABLE IF NOT EXISTS destination_profiles (profile TEXT PRIMARY KEY, preferences TEXT, a TEXT, b TEXT)')
            connection.execute('CREATE TABLE IF NOT EXISTS destination_slates (id TEXT PRIMARY KEY, profile TEXT, destination INTEGER, x TEXT, action TEXT)')
            connection.execute('CREATE TABLE IF NOT EXISTS destination_itineraries (id TEXT PRIMARY KEY, profile TEXT, destination INTEGER, plan TEXT, sequence BIGINT GENERATED ALWAYS AS IDENTITY)')
        with connection.transaction():
            connection.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', (lock_key,))
            yield PostgresSession(connection, lock_key)
