import os

import psycopg
from django.core.management.base import BaseCommand
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from psycopg.rows import dict_row


class Command(BaseCommand):
    help = "Create LangGraph checkpoint and preference tables on the direct database connection"

    def handle(self, *args, **options):
        direct_url = os.getenv("DATABASE_URL_DIRECT") or os.getenv("DATABASE_URL")
        if not direct_url:
            raise RuntimeError("A database URL is required for graph storage setup")
        with psycopg.connect(
            direct_url, autocommit=True, row_factory=dict_row
        ) as connection:
            PostgresSaver(connection).setup()
            PostgresStore(connection).setup()
        self.stdout.write(self.style.SUCCESS("LangGraph storage is ready"))
