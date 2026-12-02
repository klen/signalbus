def test_emit_calls_receivers_in_registration_order(sig):
    signals = []

    @sig.register
    def cb1(source: str, number: int):
        signals.append(("cb1", source, number))

    @sig.register("cart")
    def cb2(source: str, number: int):
        signals.append(("cb2", source, number))

    sig("user", number=24)
    sig("cart", number=42)

    assert signals == [
        ("cb1", "user", 24),
        ("cb1", "cart", 42),
        ("cb2", "cart", 42),
    ]


def test_emit_returns_receiver_results(sig):
    @sig.register
    def cb(source: str, number: int):
        return f"{source}:{number}"

    assert sig("user", number=42) == ["user:42"]


def test_emit_without_receivers(sig):
    assert sig("user", number=42) == []
