"""Combine the two mirrored IP filters, excluding the networks in exceptions."""

import re
from ipaddress import IPv4Network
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


def main():
    networks = [IPv4Network(line.strip()) for line in Path("exceptions").read_text().splitlines()
                if line.strip()]
    if not networks:
        raise ValueError("Empty exceptions file")
    ranges = (pair for archive, member in SOURCES.items() for pair in read_ranges(archive, member))
    output = Path("ipfilter_aggregated.dat")
    with output.open("w", encoding="ascii", newline="\n") as target:
        for start, end in exclude(merge(ranges), networks):
            target.write(f"{padded(start)}-{padded(end)},000,\n")
    if not output.stat().st_size:
        raise ValueError("Empty aggregate")
    with ZipFile(output.with_suffix(".zip"), "w", ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(output)


if __name__ == "__main__":
    main()
