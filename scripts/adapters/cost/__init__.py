"""What an agent session cost, where the agent didn't say (SPEC-018). There's no built-in one: an extension can add
one here, such as usage.py, and loop.json's "cost" names it.

A file here has a class Cost built on the one below.
From Sanvio Factory Skeleton by Sanvio Labs, MIT: https://github.com/SanvioLabs/sanvio-factory-skeleton
"""
from adapters import Adapter


class Cost(Adapter):
    METHODS = ("estimate",)
    checked = None  # the date its prices were checked, such as 2026-12-25, said wherever an estimate is

    def estimate(self, record):
        """Dollars for one line of usage.jsonl (scripts/usage_records.py), or None when it can't say. It opens no
        connection: the loop asks between agents."""
        raise NotImplementedError
