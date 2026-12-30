# ipfilter_aggregated

One IP filter for both IPv4 and IPv6. Existing download URLs now serve both address families.

## Downloads

| File | Use |
| --- | --- |
| [ipfilter_aggregated.dat](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/refs/heads/main/ipfilter_aggregated.dat) | Plain text for clients that read DAT files directly |
| [ipfilter_aggregated.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/refs/heads/main/ipfilter_aggregated.zip) | The same DAT file in a ZIP archive |

For automatic updates, copy the link that matches your client's supported format.
After a source credit beginning with `#`, the DAT lists zero-padded IPv4 ranges first,
then IPv6 ranges in compressed notation. Each range uses the format `start-end,000,`.

**Tested with qBittorrent 5.3.0.** It successfully loaded the mixed IPv4/IPv6 DAT
and applied all 1,027,053 rules in the tested file. Older clients may skip IPv6
entries or reject the file.

## Sources

The following IPv4 archives are mirrored unchanged:

- [ipfilter.app.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/main/ipfilter.app.zip) from [DavidMoore/ipfilter](https://github.com/DavidMoore/ipfilter)
- [emule-security.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/main/emule-security.zip) from [eMule Security](https://www.emule-security.org/)

IPv6 peer rules come from [PBH-BTN/BTN-Collected-Rules](https://github.com/PBH-BTN/BTN-Collected-Rules)
([combined list](https://raw.githubusercontent.com/PBH-BTN/BTN-Collected-Rules/main/combine/all.txt),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). These rules target suspicious
BitTorrent peer activity. All BTN IPv6 entries
are included regardless of prefix length, subject to the [network exclusions](#network-exclusions).
Broad rules can block legitimate peers. BTN's IPv4 entries are ignored.

The filter also includes all [Spamhaus Project DROPv6](https://www.spamhaus.org/blocklists/do-not-route-or-peer/)
prefixes subject to the same exclusions. These cover network abuse beyond BitTorrent.
The DAT header preserves the [source feed](https://www.spamhaus.org/drop/drop_v6.json)
timestamp and copyright. See the [DROP terms](https://www.spamhaus.org/drop/terms/).

## Network exclusions

The generator merges overlapping and adjacent ranges separately for each address
family, then subtracts both manual and AS-based exceptions. If a rule crosses an
excluded network, the filter keeps only the parts outside it.

| Purpose | IPv4 | IPv6 |
| --- | --- | --- |
| Private and shared networks | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, CGNAT `100.64.0.0/10` | Unique local `fc00::/7` |
| Loopback and link-local | `127.0.0.0/8`, `169.254.0.0/16` | `::1`, `fe80::/10` |
| Multicast | `224.0.0.0/4` | `ff00::/8` |

Both [BitTorrent local peer discovery](https://www.bittorrent.org/beps/bep_0014.html)
groups (`239.192.152.143` and `ff15::efc0:988f`) are excluded by the multicast rules.
The file also excludes addresses outside the current IPv6 global unicast allocation
(`2000::/3`), documentation, benchmarking, 6to4 and other special-use ranges.

### Provider networks

Each build reads [exceptions-as](exceptions-as) and requests IPv4 and IPv6 origin
prefixes from the [RIPEstat RIS Prefixes API](https://stat.ripe.net/docs/data-api/api-endpoints/ris-prefixes.html).
The current list covers Sevstar / Lancom (AS35816) and Miranda-Media (AS201776,
AS47203 and AS21445). Transit-only routes are ignored.

- Edit [exceptions](exceptions) for individual hosts and networks, one IP or CIDR per line.
- Edit [exceptions-as](exceptions-as) for providers, one ASN per line (for example, `AS35816`).
  Both files support comments starting with `#`.
- See [exceptions-as-resolved](exceptions-as-resolved) for the prefixes used by the
  last successful build. This file is generated automatically.

The build checks each AS number and both prefix counts before combining the two
sets of exceptions. If a lookup fails or an AS returns no routes, publication stops.
All exceptions apply to every download, even if a source lists a peer in those networks.

A LAN can use a public IPv6 prefix. If yours overlaps a blocked range, add your
prefix to a local copy of `exceptions` and rebuild the filter.

## Updates

[GitHub Actions](https://github.com/Weegley/ipfilter_aggregated/actions/workflows/Download%20And%20Combine.yml)
checks all sources daily at 06:00 UTC. If a download fails, an input is malformed
or either address family has no usable ranges, the previous files remain available.

The lists are provided as is. See each source for its licensing terms.
