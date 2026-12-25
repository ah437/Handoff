"""Works out what is in a customer's files and what still has to be asked.

Nothing in this package knows about Odoo. It takes files, a column mapping and the
answers so far, and returns clean records plus the questions that are left.
"""
from .plan import Plan, Question, analyse  # noqa: F401
from .reader import ReadError, Table, read  # noqa: F401
from .suggest import guess_entity, suggest_columns  # noqa: F401
from .targets import ENTITIES, FIELDS  # noqa: F401
