"""Pure email backend selection from an environment-like mapping."""


def build_email_settings(env):
    brevo_key = (env.get("BREVO_API_KEY") or "").strip()
    brevo_sender = (env.get("BREVO_SENDER_EMAIL") or "").strip()
    gmail_user = (env.get("EMAIL_HOST_USER") or "").strip()
    gmail_password = (env.get("EMAIL_HOST_PASSWORD") or "").strip()
    default_from = (env.get("DEFAULT_FROM_EMAIL") or "").strip()

    if brevo_key and not (brevo_sender or default_from):
        raise ValueError(
            "BREVO_SENDER_EMAIL or DEFAULT_FROM_EMAIL must be set when using Brevo."
        )

    if brevo_key:
        selected = {
            "EMAIL_BACKEND": "anymail.backends.brevo.EmailBackend",
            "ANYMAIL": {"BREVO_API_KEY": brevo_key, "REQUESTS_TIMEOUT": 10},
        }
    elif gmail_user and gmail_password:
        selected = {
            "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "EMAIL_HOST": "smtp.gmail.com",
            "EMAIL_PORT": 587,
            "EMAIL_USE_TLS": True,
            "EMAIL_HOST_USER": gmail_user,
            "EMAIL_HOST_PASSWORD": gmail_password,
            "EMAIL_TIMEOUT": 10,
        }
    else:
        selected = {"EMAIL_BACKEND": "django.core.mail.backends.console.EmailBackend"}

    if default_from:
        selected["DEFAULT_FROM_EMAIL"] = default_from
    elif brevo_key:
        selected["DEFAULT_FROM_EMAIL"] = f"KT Travel <{brevo_sender}>"
    elif gmail_user:
        selected["DEFAULT_FROM_EMAIL"] = f"KT Travel <{gmail_user}>"
    else:
        selected["DEFAULT_FROM_EMAIL"] = "KT Travel <noreply@localhost>"

    return selected
