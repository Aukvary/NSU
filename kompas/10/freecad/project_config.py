"""Common title-block data for the engineering drawing assignments."""

import datetime
import os

STUDENT = "Долгих Алексей Александрович"
AUTHOR = "Долгих А. А."
REVIEWER = "Гавриченко"
ORGANIZATION = "НГУ, 25945"

# Set a date here or use KOMPAS_DEVELOPMENT_DATE=YYYY-MM-DD for a single run.
DEVELOPMENT_DATE_OVERRIDE = None


def drawing_date(override=None):
    if override is not None:
        return override.strftime("%d.%m.%y")
    configured = os.environ.get("KOMPAS_DEVELOPMENT_DATE")
    if configured:
        return datetime.date.fromisoformat(configured).strftime("%d.%m.%y")
    if DEVELOPMENT_DATE_OVERRIDE is not None:
        return DEVELOPMENT_DATE_OVERRIDE.strftime("%d.%m.%y")
    return datetime.date.today().strftime("%d.%m.%y")
