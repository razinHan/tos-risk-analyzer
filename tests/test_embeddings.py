from core.embeddings import GeminiEmbedder, TokenPacer, _retry_delay


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = 0.0

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        self.slept += seconds


def test_pacer_waits_when_budget_would_be_exceeded():
    fake = FakeClock()
    pacer = TokenPacer(10000, clock=fake.clock, sleep=fake.sleep)
    pacer.wait_for(6000)
    pacer.wait_for(3000)
    assert fake.slept == 0
    pacer.wait_for(6000)  # 15,000 > 10,000 in the same minute: must wait for the first request to age out
    assert 59 <= fake.slept <= 61


def test_pacer_slows_down_after_rate_limit():
    pacer = TokenPacer(30000)
    pacer.slow_down()
    assert pacer.budget == 21000


def test_retry_delay_is_read_from_api_message():
    assert _retry_delay(Exception("429 RESOURCE_EXHAUSTED ... 'retryDelay': '33s'")) == 33
    assert _retry_delay(Exception("Please retry in 12.5s.")) == 12.5
    assert _retry_delay(Exception("something else")) is None


class _ApiError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _embedder(responses):
    """GeminiEmbedder without a real client; `responses` are returned or raised in order."""
    embedder = GeminiEmbedder.__new__(GeminiEmbedder)
    embedder.name, embedder._batch_size, embedder.pacer = "fake", 2, TokenPacer(10**9)
    queue = list(responses)

    def call(batch, task_type):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return [[1.0, 0.0] for _ in batch]

    embedder._call = call
    return embedder


def test_bad_api_key_fails_fast_with_a_clear_message():
    import pytest

    embedder = _embedder([_ApiError(401, "API key not valid")])
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        embedder.embed_documents(["a"])


def test_rate_limit_waits_then_succeeds(monkeypatch):
    import core.embeddings as module

    waits = []
    monkeypatch.setattr(module.time, "sleep", waits.append)
    embedder = _embedder([_ApiError(429, "RESOURCE_EXHAUSTED retryDelay: '3s'"), "ok", "ok"])
    vectors = embedder.embed_documents(["a", "b", "c"])
    assert vectors.shape == (3, 2)
    assert waits == [5.0]
    assert embedder.pacer.budget < 10**9


def test_daily_quota_stops_instead_of_waiting_a_day():
    import pytest
    from core.embeddings import QuotaExhausted

    embedder = _embedder([_ApiError(429, "You exceeded your current quota. Please retry in 81882.5s.")])
    with pytest.raises(QuotaExhausted, match="saved"):
        embedder.embed_documents(["a"])


def test_texts_are_packed_into_few_requests():
    from core.embeddings import _batches

    texts = ["word " * 50] * 250  # about 66 tokens each
    sizes = [len(b) for b, _ in _batches(texts, max_texts=100, max_tokens=15000)]
    assert sizes == [100, 100, 50]
    big = ["word " * 2000] * 3  # about 2,600 tokens each
    assert [len(b) for b, _ in _batches(big, max_texts=100, max_tokens=6000)] == [2, 1]
