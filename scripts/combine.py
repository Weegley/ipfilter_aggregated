"""Combine IPv4 archives and BTN IPv6 rules, excluding the networks in exceptions."""

import re
from ipaddress import IPv6Address, IPv6Network, ip_network
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SOURCES = {"ipfilter.app.zip": "ipfilter.dat", "emule-security.zip": "guarding.p2p"}
ROW = re.compile(rb"([0-9.]+)\s*-\s*([0-9.]+)\s*,\s*000\s*,")


def address(raw):
    # Source octets are zero-padded decimal, never octal.
    octets = bytes(map(int, raw.split(b".")))
    if len(octets) != 4:
        raise ValueError(f"Invalid IPv4 address: {raw!r}")
    return int.from_bytes(octets, "big")


def read_ranges(archive, member):
    with ZipFile(archive) as source, source.open(member) as lines:
        if source.getinfo(member).file_size > 256 * 1024 * 1024:
            raise ValueError(f"Oversized list in {archive}")
        count = 0
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            match = ROW.match(line)
            if not match:
                raise ValueError(f"Invalid row in {archive} at line {number}")
            start, end = map(address, match.groups())
            if start > end:
                raise ValueError(f"Reversed range in {archive} at line {number}")
            yield start, end
            count += 1
        if not count:
            raise ValueError(f"Empty list in {archive}")


def networks(path):
    with path.open(encoding="utf-8-sig") as lines:
        for number, line in enumerate(lines, 1):
            value = line.partition("#")[0].strip()
            if value:
                try:
                    yield ip_network(value)
                except ValueError as error:
                    raise ValueError(f"Invalid network in {path} at line {number}") from error


# Reviewed BTN rule for the Jiangsu IDC range. Only apply it while BTN lists it.
BTN_WIDE_RULE = IPv6Network("240e:978::/30")


def btn_ranges(path):
    unicast = IPv6Network("2000::/3")
    for net in networks(path):
        if net.version != 6 or not net.subnet_of(unicast):
            continue
        if net.prefixlen >= 48 or net == BTN_WIDE_RULE:
            yield int(net.network_address), int(net.broadcast_address)


def merge(ranges):
    current = None
    for start, end in sorted(ranges):
        if current is None or start > current[1] + 1:
            if current:
                yield current
            current = start, end
        else:
            current = current[0], max(current[1], end)
    if current:
        yield current


def exclude(ranges, networks):
    excluded = sorted((int(net.network_address), int(net.broadcast_address)) for net in networks)
    for start, end in ranges:
        for low, high in excluded:
            if low > end:
                break
            if high < start:
                continue
            if start < low:
                yield start, low - 1
            start = high + 1
            if start > end:
                break
        if start <= end:
            yield start, end


def padded(value):
    return ".".join(f"{octet:03d}" for octet in value.to_bytes(4, "big"))


def write_family(target, ranges, exceptions, version):
    excluded = [net for net in exceptions if net.version == version]
    if not excluded:
        raise ValueError(f"Missing IPv{version} exceptions")
    format_ip = padded if version == 4 else IPv6Address
    count = 0
    for start, end in exclude(merge(ranges), excluded):
        target.write(f"{format_ip(start)}-{format_ip(end)},000,\n")
        count += 1
    if not count:
        raise ValueError(f"Empty IPv{version} filter")
    print(f"IPv{version}: {count} ranges")


def main():
    exceptions = list(networks(Path("exceptions")))
    ipv4 = (pair for archive, member in SOURCES.items() for pair in read_ranges(archive, member))
    output = Path("ipfilter_aggregated.dat")
    with output.open("w", encoding="ascii", newline="\n") as target:
        write_family(target, ipv4, exceptions, 4)
        write_family(target, btn_ranges(Path("btn.txt")), exceptions, 6)
    with ZipFile(output.with_suffix(".zip"), "w", ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(output)


if __name__ == "__main__":
    main()
