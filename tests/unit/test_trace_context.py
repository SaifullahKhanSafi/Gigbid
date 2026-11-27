from opentelemetry import trace
from core.telemetry import span


def test_application_trace_id_is_actual_otel_trace_id():
    identifier = "a" * 32
    with span("first-process", identifier):
        first = trace.get_current_span().get_span_context()
        with span("child-tool", identifier):
            assert trace.get_current_span().get_span_context().trace_id == int(identifier, 16)
    with span("remote-process", identifier):
        remote = trace.get_current_span().get_span_context()
    assert first.trace_id == remote.trace_id == int(identifier, 16)
    assert first.span_id != remote.span_id
