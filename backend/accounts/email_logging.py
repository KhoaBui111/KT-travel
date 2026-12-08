"""Safe logging helpers for email provider failures."""

import json
import re

from anymail.exceptions import AnymailError
from django.conf import settings


_URL_PATTERN = re.compile(r"https?://\S+", re.IGNORECASE)


def log_email_failure(logger, message, error, context="", sensitive_values=()):
    """Log provider response details without exposing credentials or links."""
    if not isinstance(error, AnymailError):
        logger.exception("%s%s", message, context)
        return

    response = getattr(error, "response", None)
    body = getattr(response, "text", "") if response is not None else ""
    if not body and response is not None:
        try:
            body = json.dumps(response.json(), ensure_ascii=False)
        except (AttributeError, TypeError, ValueError):
            body = ""
    body = str(body)
    api_key = getattr(settings, "ANYMAIL", {}).get("BREVO_API_KEY", "")
    for secret in (api_key, *sensitive_values):
        if secret:
            body = body.replace(str(secret), "[REDACTED]")
    body = _URL_PATTERN.sub("[URL REDACTED]", body)[:500]
    logger.error(
        "%s%s (%s, status_code=%s, response=%s)",
        message,
        context,
        type(error).__name__,
        getattr(error, "status_code", None),
        body,
    )
