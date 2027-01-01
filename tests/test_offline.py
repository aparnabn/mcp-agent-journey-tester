import unittest

from mcp_journey.redact import Redactor
from mcp_journey.toolcall import pick, render


class T(unittest.TestCase):
    def test_render_keeps_types(self):
        out = render({"ttl": "{ttl}", "name": "x-{n}", "port": 8080}, {"ttl": 900, "n": "a"})
        self.assertEqual(out, {"ttl": 900, "name": "x-a", "port": 8080})

    def test_pick(self):
        self.assertEqual(pick({"a": {"resource_id": "z"}}, ["id", "resource_id"]), "z")

    def test_redact(self):
        r = Redactor()
        r.add_secret("topsecret-value")
        self.assertNotIn("topsecret-value", r("x topsecret-value y"))


if __name__ == "__main__":
    unittest.main()
