"""Tests for start-up TCP port preflight detection."""

from __future__ import annotations

import socket
import unittest

from esp32_ai_studio.entrypoints.http.port_check import busy_port_message, port_is_free


class PortCheckTest(unittest.TestCase):
    """Verify `port_is_free` and `busy_port_message` without long-lived servers."""

    def test_unbound_and_bound_ports(self) -> None:
        """A listening socket reports busy while live, and free ports report available."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            port = srv.getsockname()[1]
            self.assertFalse(port_is_free("127.0.0.1", port))
            msg = busy_port_message("127.0.0.1", port, "esp32_ai_studio")
            self.assertIn(str(port), msg)
            self.assertIn("PORTS.md", msg)
        self.assertTrue(port_is_free("127.0.0.1", port))


if __name__ == "__main__":
    unittest.main()
