class Temporary(Exception):
    """The other system is down or busy. Worth trying again."""

    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


class Rejected(Exception):
    """The other system understood the request and refused it. Retrying won't help."""


class NeedsData(Exception):
    """A person has to fill something in first."""


class NeedsReview(Exception):
    """A person has to choose between two records."""
