from __future__ import annotations
import sqlite3
import os
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "memory.db")
_CONNECTION = None
_CHECKPOINTER = None


def get_checkpointer():
    global _CONNECTION, _CHECKPOINTER
    if _CHECKPOINTER is None:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        _CONNECTION = sqlite3.connect(DB_PATH, check_same_thread=False)
        serde = JsonPlusSerializer(
            allowed_msgpack_modules=[
                ("core.state", "UserFinancialState"),
                ("core.state", "TaxProfile"),
                ("core.state", "HealthProfile"),
                ("core.state", "MFHolding"),
                ("core.state", "LifeEvent"),
            ]
        )
        _CHECKPOINTER = SqliteSaver(_CONNECTION, serde=serde)
    return _CHECKPOINTER
