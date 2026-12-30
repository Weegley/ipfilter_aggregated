"""Resolve origin prefixes for the configured autonomous systems via RIPEstat."""

import json
import re
import subprocess
from ipaddress import ip_network
from pathlib import Path


def fetch(asn):
    url = ("https://stat.ripe.net/data/ris-prefixes/data.json"
           f"?resource={asn}&list_prefixes=true&types=o&noise=filter")
    response = subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--retry", "3",
        "--connect-timeout", "15", "--max-time", "60", "--max-filesize", "10485760", url,
    ])
    return json.loads(response)


def origin_networks(asn, response):
    data = response["data"]
    if response["status"] != "ok" or str(data["resource"]) != asn[2:]:
        raise ValueError(f"Unexpected RIPEstat response for {asn}")
    result = []
    for version in (4, 6):
        family = f"v{version}"
        entries = data["prefixes"][family]["originating"]
        if not isinstance(entries, list) or len(entries) != data["counts"][family]["originating"]:
            raise ValueError(f"Incomplete {family} response for {asn}")
        nets = {ip_network(entry) for entry in entries}
        if len(nets) != len(entries) or any(
            net.version != version or net.prefixlen == 0 for net in nets
        ):
            raise ValueError(f"Invalid {family} prefixes for {asn}")
        result.extend(sorted(nets))
    if not result:
        raise ValueError(f"No origin prefixes for {asn}")
    return result


def resolve(lines, lookup=fetch):
    output = ["# Generated from exceptions-as via RIPEstat RIS Prefixes (origin only)."]
    seen = set()
    for line in lines:
        name, _, comment = line.partition("#")
        asn = name.strip().upper()
        if not asn:
            continue
        if not re.fullmatch(r"AS[1-9][0-9]{0,9}", asn) or int(asn[2:]) >= 2**32 - 1:
            raise ValueError(f"Invalid ASN: {asn}")
        if asn in seen:
            raise ValueError(f"Duplicate ASN: {asn}")
        seen.add(asn)
        nets = origin_networks(asn, lookup(asn))
        output.append(f"\n# {asn} {comment.strip()}".rstrip())
        output.extend(str(net) for net in nets)
        print(f"{asn}: {len(nets)} origin prefixes")
    if not seen:
        raise ValueError("Empty exceptions-as")
    return "\n".join(output) + "\n"


if __name__ == "__main__":
    config = Path("exceptions-as").read_text(encoding="utf-8-sig")
    Path("exceptions-as-resolved").write_text(resolve(config.splitlines()), encoding="utf-8", newline="\n")
