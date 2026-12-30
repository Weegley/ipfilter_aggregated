import unittest

from scripts.resolve_as import resolve


def response(asn):
    return {
        "status": "ok",
        "data": {
            "resource": asn[2:],
            "counts": {"v4": {"originating": 2}, "v6": {"originating": 1}},
            "prefixes": {
                "v4": {"originating": ["8.8.8.0/24", "1.1.1.0/24"], "transiting": ["9.9.9.0/24"]},
                "v6": {"originating": ["2600::/32"]},
            },
        },
    }


class ResolveTests(unittest.TestCase):
    def test_origin_only_and_stable_order(self):
        result = resolve(["# ignore", "", " as123  # Provider"], response)
        self.assertEqual(result.splitlines()[2:], ["# AS123 Provider", "1.1.1.0/24", "8.8.8.0/24", "2600::/32"])

    def test_no_ipv6_is_valid_when_count_is_zero(self):
        data = response("AS123")
        data["data"]["counts"]["v6"]["originating"] = 0
        data["data"]["prefixes"]["v6"]["originating"] = []
        self.assertIn("8.8.8.0/24", resolve(["AS123"], lambda _: data))

    def test_bad_config(self):
        for lines in ([], ["# empty"], ["AS0"], ["AS4294967296"], ["AS1", "as1"], ["bad"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                resolve(lines, response)

    def test_reject_partial_or_bad_response(self):
        for entries in ([], ["::/0"], ["8.8.8.0/24"], ["2600::/33", "2600:1::/32"]):
            data = response("AS123")
            data["data"]["prefixes"]["v6"]["originating"] = entries
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                resolve(["AS123"], lambda _: data)
        with self.assertRaises(ValueError):
            resolve(["AS123", "AS456"], lambda _: response("AS123"))

    def test_reject_empty_origin(self):
        data = response("AS123")
        for family in ("v4", "v6"):
            data["data"]["prefixes"][family]["originating"] = []
            data["data"]["counts"][family]["originating"] = 0
        with self.assertRaises(ValueError):
            resolve(["AS123"], lambda _: data)
