from signalbus import create_signal


def test_register_as_decorator(sig):
    calls = []

    @sig.register
    def cb(source: str, number: int):
        calls.append(source)

    sig("user", number=42)
    assert calls == ["user"]


def test_register_as_call(sig):
    calls = []

    def cb(source: str, number: int):
        calls.append(source)

    assert sig.register(cb) is cb

    sig("user", number=42)
    assert calls == ["user"]


def test_register_with_filter(sig):
    calls = []

    @sig.register("cart")
    def cb(source: str, number: int):
        calls.append(source)

    sig("cart", number=42)
    sig("user", number=42)
    assert calls == ["cart"]


def test_unregister_drops_the_callback(sig):
    @sig.register
    def cb1(source: str, number: int): ...

    calls = []

    @sig.register
    def cb2(source: str, number: int):
        calls.append(source)

    sig.unregister(cb1)
    sig("user", number=42)

    assert calls == ["user"]


def test_unregister_keeps_filters_of_other_callbacks(sig):
    calls = []

    def cb1(source: str, number: int):
        calls.append("cb1")

    @sig.register("cart")
    def cb2(source: str, number: int):
        calls.append("cb2")

    sig.register(cb1)
    sig.unregister(cb1)

    sig("cart", number=42)
    assert calls == ["cb2"]


def test_unregister_removes_every_registration_of_the_callback(sig):
    calls = []

    def cb(source: str, *, number: int):
        calls.append(source)

    sig.register(cb)
    sig.register("cart")(cb)

    sig.unregister(cb)
    sig("cart", number=42)

    assert calls == []


def test_filter_does_not_match_keyword_args():
    """The filter sees the args the signal passes to `emit`, positionally."""

    @create_signal
    def signal(source: str):
        emit = yield
        return emit(source=source)

    calls = []
    signal.register("cart")(lambda source: calls.append(source))

    signal("cart")
    assert calls == []
