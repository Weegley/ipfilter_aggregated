import io
import unittest
from ipaddress import ip_address, ip_network
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import combine


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.exceptions = list(combine.networks(Path("exceptions")))
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "btn.txt"

    def test_local_and_shared_networks(self):
        for cidr in (
            "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10",
            "127.0.0.0/8", "169.254.0.0/16", "224.0.0.0/4", "::1/128",
            "fc00::/7", "fe80::/10", "ff00::/8", "64:ff9b::/96",
        ):
            net = ip_network(cidr)
            self.assertTrue(any(net.version == n.version and net.subnet_of(n)
                                for n in self.exceptions), cidr)

    def test_boundaries(self):
        for net in self.exceptions:
            with self.subTest(network=net):
                low, high = int(net.network_address), int(net.broadcast_address)
                self.assertEqual(list(combine.exclude([(low, high)], [net])), [])
                if low and high < 2 ** net.max_prefixlen - 1:
                    actual = combine.exclude([(low - 1, high + 1)], [net])
                    self.assertEqual(list(actual), [(low - 1, low - 1), (high + 1, high + 1)])

    def test_exclusion_spans_several_ranges(self):
        ranges = [(1, 3), (5, 7), (10, 13), (16, 24), (31, 40)]
        networks = [ip_network("0.0.0.0/28"), ip_network("0.0.0.4/30"), ip_network("0.0.0.20/30")]
        self.assertEqual(list(combine.exclude(ranges, networks)), [(16, 19), (24, 24), (31, 40)])

    def test_local_discovery(self):
        for address in ("239.192.152.143", "ff15::efc0:988f", "224.0.0.251", "ff02::fb",
                        "239.255.255.250", "ff02::c", "255.255.255.255"):
            ip = ip_address(address)
            self.assertTrue(any(ip in net for net in self.exceptions), address)

    def test_all_btn_prefix_lengths(self):
        self.source.write_text("240e:978::/30\n240e:978:f09::/56\n2600::/24\n")
        self.assertEqual(list(combine.merge(combine.btn_ranges(self.source))), [
            (int(ip_address("240e:978::")), int(ip_address("240e:97b:ffff:ffff:ffff:ffff:ffff:ffff"))),
            (int(ip_address("2600::")), int(ip_address("2600:ff:ffff:ffff:ffff:ffff:ffff:ffff")))
        ])

    def test_drop_metadata_and_ranges(self):
        data = '{"cidr":"2600::/32"}\n'
        metadata = ('{"type":"metadata","records":1,"timestamp":1767225600,'
                    '"copyright":"(c) 2026 The Spamhaus Project SLU"}')
        self.source.write_text(data + metadata)
        header, ranges = combine.drop_ranges(self.source)
        self.assertEqual(header, "# Spamhaus DROPv6 | (c) 2026 The Spamhaus Project SLU | 2026-01-01 00:00:00 UTC")
        self.assertEqual(ranges, [(int(ip_address("2600::")), int(ip_address("2600::ffff:ffff:ffff:ffff:ffff:ffff")))])
        for bad in ("", metadata, data, data + data + metadata, '{"cidr":"8.8.8.8"}\n' + metadata):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                self.source.write_text(bad)
                combine.drop_ranges(self.source)

    def test_mixed_dat(self):
        self.source.write_text(
            "# mixed list\n8.8.8.8\n5f00::/16\nfe80::1\n2001:db8::/48\n"
            "2600::2/127\n2600::1 # single host\n2600::2\n", encoding="utf-8"
        )
        low, high = map(ip_address, ("100.63.255.255", "100.128.0.0"))
        output = io.StringIO()
        combine.write_family(output, [(int(low), int(high))], self.exceptions, 4)
        combine.write_family(output, combine.btn_ranges(self.source), self.exceptions, 6)
        self.assertEqual(output.getvalue(), (
            "100.063.255.255-100.063.255.255,000,\n"
            "100.128.000.000-100.128.000.000,000,\n"
            "2600::1-2600::3,000,\n"
        ))

    def test_reject_invalid_or_empty_ipv6(self):
        for content in ("", "1.1.1.1", "2001:db8::/48", "2600::1\nbad input", "2600::/129"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.source.write_text(content, encoding="utf-8")
                combine.write_family(io.StringIO(), combine.btn_ranges(self.source), self.exceptions, 6)
