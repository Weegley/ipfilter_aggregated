# ipfilter_aggregated

One IP filter for both IPv4 and IPv6. Existing download URLs now serve both address families.

## Downloads

| File | Use |
| --- | --- |
| [ipfilter_aggregated.dat](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/refs/heads/main/ipfilter_aggregated.dat) | Plain text for clients that read DAT files directly |
| [ipfilter_aggregated.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/refs/heads/main/ipfilter_aggregated.zip) | The same DAT file in a ZIP archive |

For qBittorrent on Windows, see the [Windows updater](#windows-updater).
If your client supports URL subscriptions, copy the link for the format it accepts.

After a source credit beginning with `#`, the DAT lists zero-padded IPv4 ranges first,
then IPv6 ranges in compressed notation. Each range uses the format `start-end,000,`.

**Tested with qBittorrent 5.3.0.** It successfully loaded the mixed IPv4/IPv6 DAT
and applied all 1,027,053 rules in the tested file. Older clients may skip IPv6
entries or reject the file.

## Windows updater

[Download updater_new.cmd](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/main/scripts/updater_new.cmd)
 · [Review the script](scripts/updater_new.cmd)

The standalone script uses Windows PowerShell 5.1 and the standard qBittorrent
profile in `%APPDATA%\qBittorrent`. It updates the filter, not qBittorrent itself.
Portable installations and custom profile locations are not supported.

### First run

1. Start qBittorrent at least once to create its settings, then exit it completely,
   including the system tray. This lets you install the filter without enabling the Web UI.
2. Save the script as `updater_new.cmd` in a permanent folder such as
   `C:\Tools\ipfilter`. If the browser shows the source, use **Save As** and
   make sure the filename does not end in `.txt`.
3. Open Command Prompt as the same Windows user who runs qBittorrent and run
   `"C:\Tools\ipfilter\updater_new.cmd"`. Substitute your actual path.
4. Start qBittorrent. In **Tools → Options → Connection → IP Filtering**, enable
   IP filtering and check that the filter points to `%APPDATA%\qBittorrent\ipfilter.dat`.
   Apply the settings and check the execution log for the number of rules applied.

The updater sets the file path but leaves the IP filtering and tracker filtering
switches unchanged. It replaces any existing `ipfilter.dat` at that location without
creating a backup.

### Updating while qBittorrent is running

Hot reload was tested with **qBittorrent 5.3.0**. It requires a local Web UI at
`http://127.0.0.1:8080` that accepts requests from the updater without a login.
The script does not store credentials. If you use another local port, edit
`$api` in the script and keep the `/api/v2/app` suffix.

If your Web UI requires authentication, exit qBittorrent before updating.
There is no need to expose the Web UI to the network. Hot reload uses a temporary
hard link to the verified DAT and requires a file system that supports hard links,
such as NTFS.

### Daily updates

In Windows Task Scheduler, create a daily task under the same Windows account.
Choose **Start a program** and use the following values, adjusting the script path.

| Field | Value |
| --- | --- |
| Program/script | `cmd.exe` |
| Add arguments | `/d /c ""C:\Tools\ipfilter\updater_new.cmd""` |

The repository build is scheduled for 06:00 UTC. Allow time for it to finish.
If you don't use the Web UI, schedule the task for a time when qBittorrent is closed.

### Results and troubleshooting

- **Exit code 0** means the update succeeded or the installed DAT was already current.
  The updater skips the ZIP download when the local DAT matches GitHub.
- **Exit code 1** means the update failed. Run the command in an open Command Prompt
  to see the error. A GitHub API error, failed download or integrity mismatch leaves
  the installed filter untouched. The updater checks both file sizes and Git blob
  hashes, the ZIP contents and the presence of IPv4 and IPv6 rules.
- If the Web API disconnects after installation, the verified DAT may already be
  in place. Run the updater again to restore the normal filter path. Leave
  `ipfilter.updater-reload.dat` in place until recovery finishes.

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
