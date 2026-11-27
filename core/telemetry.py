"""PII-safe spans exported to Phoenix via OTLP when configured."""

import os
import hashlib
import inspect
from functools import wraps
from opentelemetry import trace
from opentelemetry.trace import SpanContext, NonRecordingSpan, TraceFlags
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from core.security import mask

provider = TracerProvider(resource=Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "gigbid")}))
if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"]))
    )
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("gigbid")


def span(name, trace_id, **attrs):
    try:
        identifier = int(trace_id, 16) if len(trace_id) == 32 else 0
    except ValueError:
        identifier = 0
    identifier = identifier or int(hashlib.sha256(trace_id.encode()).hexdigest()[:32], 16)
    current = trace.get_current_span().get_span_context()
    context = None
    if not current.is_valid or current.trace_id != identifier:
        # MCP transports carry the application trace id explicitly. Reconstruct a
        # remote parent so spans from separate processes join the same OTel trace.
        parent = SpanContext(trace_id=identifier, span_id=1, is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))
        context = trace.set_span_in_context(NonRecordingSpan(parent))
    return tracer.start_as_current_span(
        name, context=context, attributes={"gigbid.trace_id": trace_id, **{k: str(v) for k, v in mask(attrs).items()}}
    )


def traced_node(name, fn):
    """Trace every graph node, including pure decisions and approval pauses."""
    from langgraph.errors import GraphInterrupt

    @wraps(fn)
    async def wrapped(state):
        paused = None
        result = None
        with span("graph." + name, state["trace_id"]) as current:
            try:
                result = await fn(state) if inspect.iscoroutinefunction(fn) else fn(state)
                usage = [e.get("usage", {}) for e in (result or {}).get("events", [])]
                current.set_attribute("gigbid.api_cost_usd", sum(float(u.get("usd", 0) or 0) for u in usage))
                current.set_attribute("gen_ai.usage.input_tokens", sum(int(u.get("prompt_tokens", 0)) for u in usage))
                current.set_attribute(
                    "gen_ai.usage.output_tokens", sum(int(u.get("completion_tokens", 0)) for u in usage)
                )
            except GraphInterrupt as exc:
                paused = exc
                current.add_event("human_approval_pause")
        if paused:
            raise paused
        return result

    return wrapped
