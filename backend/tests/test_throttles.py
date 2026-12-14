from types import SimpleNamespace

from django.core.cache import cache
from talent_scout_backend.runs.throttles import RunCreateThrottle, RunResumeThrottle


def request(session_key):
    return SimpleNamespace(
        session=SimpleNamespace(session_key=session_key, create=lambda: None)
    )


def test_run_create_throttle_limits_each_session():
    cache.clear()
    throttle = RunCreateThrottle()
    throttle.rate = "2/min"
    throttle.num_requests = 2
    throttle.duration = 60
    limited = request("session-a")
    assert throttle.allow_request(limited, None)
    assert throttle.allow_request(limited, None)
    assert not throttle.allow_request(limited, None)
    other = RunCreateThrottle()
    other.rate = "2/min"
    other.num_requests = 2
    other.duration = 60
    assert other.allow_request(request("session-b"), None)


def test_run_resume_throttle_uses_its_own_scope():
    cache.clear()
    create = RunCreateThrottle()
    create.rate = "1/min"
    create.num_requests = 1
    create.duration = 60
    resume = RunResumeThrottle()
    resume.rate = "1/min"
    resume.num_requests = 1
    resume.duration = 60
    limited = request("session-c")
    assert create.allow_request(limited, None)
    assert resume.allow_request(limited, None)
    assert not create.allow_request(limited, None)
    assert not resume.allow_request(limited, None)
