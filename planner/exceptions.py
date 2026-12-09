class PlannerError(Exception):
    """Base exception for all project planner domain and validation errors."""


class ValidationError(PlannerError, ValueError):
    """Raised when input JSON or field constraints are violated."""


class NotFoundError(PlannerError, LookupError):
    """Raised when a requested entity ID does not exist."""


class ConflictError(PlannerError, ValueError):
    """Raised when uniqueness or state-transition constraints fail."""