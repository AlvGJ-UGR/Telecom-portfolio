"""Tests del puente rotctld (sin hardware). Ejecutar: python3 -m unittest discover -s tests"""
import os, socket, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import rotctld_bridge as rb


class FakeSerial:
    """Sustituye al puerto serie: registra lo escrito y devuelve respuestas guionizadas."""
    def __init__(self, replies):
        self.replies, self.written = list(replies), []
    def write(self, b): self.written.append(b)
    def readline(self): return (self.replies.pop(0) if self.replies else "").encode() + b"\n"


def make_link(replies):
    link = rb.RotorLink("x", 0, demo=True)
    link.demo, link.ser = False, FakeSerial(replies)
    return link


class ParseTests(unittest.TestCase):
    def test_ok(self): self.assertEqual(rb.RotorLink._parse_ok("OK AZ:123.45 EL:67.89"), (123.45, 67.89))
    def test_warn_unhomed(self): self.assertEqual(rb.RotorLink._parse_ok("WARN UNHOMED AZ:10.00 EL:5.00"), (10.0, 5.0))
    def test_garbage(self): self.assertEqual(rb.RotorLink._parse_ok("ERR"), (0.0, 0.0))


class SerialCommandTests(unittest.TestCase):
    def test_set_pos_format(self):
        link = make_link(["OK AZ:120.00 EL:35.00"])
        self.assertEqual(link.set_pos(120.0, 35.0), (120.0, 35.0))
        self.assertEqual(link.ser.written, [b"AZ:120.00 EL:35.00\n"])
    def test_get_pos_command(self):
        link = make_link(["AZ:1.00 EL:2.00"])
        self.assertEqual(link.get_pos(), (1.0, 2.0))
        self.assertEqual(link.ser.written, [b"POS?\n"])
    def test_homing_ok_and_timeout(self):
        link = make_link(["HOMING", "HOMED AZ:0.00 EL:0.00"]); link._home_blocking()
        self.assertTrue(link.homed)
        link = make_link(["HOMING", "ERR HOMING_TIMEOUT AZ"]); link._home_blocking()
        self.assertFalse(link.homed)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = rb.RotctldServer(("127.0.0.1", 0), rb.RotctldHandler, rb.RotorLink("x", 0, demo=True))
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()

    def ask(self, payload, nlines):
        with socket.create_connection(("127.0.0.1", self.port), timeout=3) as s:
            s.sendall(payload.encode()); f = s.makefile("r")
            return [f.readline().strip() for _ in range(nlines)]

    def test_set_then_get(self):
        self.assertEqual(self.ask("P 120.5 35.25\np\n", 3), ["RPRT 0", "120.500000", "35.250000"])
    def test_bad_args(self): self.assertEqual(self.ask("P abc\n", 1), ["RPRT -1"])
    def test_unknown(self): self.assertEqual(self.ask("zzz\n", 1), ["RPRT -1"])
    def test_stop(self): self.assertEqual(self.ask("S\n", 1), ["RPRT 0"])
    def test_quit_closes(self): self.assertEqual(self.ask("q\n", 1), [""])


if __name__ == "__main__":
    unittest.main()
