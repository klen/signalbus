async def test_emit_awaits_receivers_in_registration_order(asig):
    signals = []

    @asig.register
    async def cb1(source: str, number: int):
        signals.append(("cb1", source, number))

    @asig.register("cart")
    async def cb2(source: str, number: int):
        signals.append(("cb2", source, number))

    await asig("user", number=24)
    await asig("cart", number=42)

    assert signals == [
        ("cb1", "user", 24),
        ("cb1", "cart", 42),
        ("cb2", "cart", 42),
    ]


async def test_emit_returns_none(asig):
    """Unlike `Signal`, calling an async signal gives no result list."""

    @asig.register
    async def cb(source: str, number: int):
        return f"{source}:{number}"

    assert await asig("user", number=42) is None


async def test_emit_without_receivers(asig):
    assert await asig("user", number=42) is None
