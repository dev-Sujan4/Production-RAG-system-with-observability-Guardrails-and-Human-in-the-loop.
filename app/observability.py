import logging
from functools import lru_cache
from app.config import settings

log = logging.getLogger(__name__)


@lru_cache
def initialize():
    s = settings()

    if not s.rius_apikey or s.rius_disabled:
        log.info("Rius observability disabled")
        return None

    try:
        import rius

        rius.init(
            api_key=s.rius_apikey.get_secret_value(),
            service_name=s.rius_service_name,
            capture_content=False
        )

        log.info("Rius observability enabled")
        return rius

    except Exception:
        log.exception("Rius initialization failed")
        return None


def trace(name):
    def decorate(fn):
        rius = initialize()

        if rius is None:
            return fn

        return rius.observe(
            name=name,
            capture_input=False,
            capture_output=False
        )(fn)

    return decorate