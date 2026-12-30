from telemetry import estimate_cost
from usage import add_usage, capture_usage, last_usage, reset_usage


def test_luna_cost_uses_official_rates():
    # 1000 uncached input + 1000 output = 0.00010 + 0.00050
    assert estimate_cost(1000, 1000, 0, "gpt-6-luna") == 0.0006


def test_cached_input_is_cheaper_than_uncached():
    full = estimate_cost(1000, 0, 0, "gpt-6-luna")
    cached = estimate_cost(1000, 0, 1000, "gpt-6-luna")
    assert cached < full
    assert cached == 0.00001


def test_usage_capture_reads_chat_and_responses_shapes():
    reset_usage()

    class ChatUsage:
        prompt_tokens = 11
        completion_tokens = 7
        prompt_tokens_details = type("D", (), {"cached_tokens": 3})()

    class RespUsage:
        input_tokens = 5
        output_tokens = 2
        input_tokens_details = {"cached_tokens": 1}

    with capture_usage():
        add_usage(ChatUsage())
        add_usage(RespUsage())
    got = last_usage()
    assert got["calls"] == 2
    assert got["prompt_tokens"] == 16
    assert got["completion_tokens"] == 9
    assert got["cached_tokens"] == 4
