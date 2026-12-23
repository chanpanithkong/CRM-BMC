"""Facts about the HTTP request in progress, readable from any service."""
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    ip: str


SYSTEM = RequestContext(request_id="system", ip="")
request_context: ContextVar[RequestContext] = ContextVar("request_context", default=SYSTEM)


def correlation_id() -> str:
    return request_context.get().request_id


def client_ip() -> str:
    return request_context.get().ip
