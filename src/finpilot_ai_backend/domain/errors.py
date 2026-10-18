class DomainError(Exception):
    """A business invariant was violated."""


class TransactionNotFound(Exception):
    pass
