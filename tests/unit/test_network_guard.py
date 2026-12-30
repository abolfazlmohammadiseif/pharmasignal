import socket

import pytest


def test_network_is_blocked() -> None:
    with pytest.raises(RuntimeError, match="not allowed"):
        socket.create_connection(("example.invalid", 80), timeout=1)
