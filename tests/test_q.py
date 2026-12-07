import q


def test_q_module_imports() -> None:
    """Проверяет, что исходный модуль импортируется без ошибок."""

    assert q is not None
