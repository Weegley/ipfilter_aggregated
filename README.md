# ipfilter_aggregated

A combined IPv4 blocklist from [ipfilter.app](https://www.ipfilter.app/) and [eMule Security](https://www.emule-security.org/). The filter merges overlapping and adjacent ranges and excludes private networks.

## Downloads

| File | Use |
| --- | --- |
| [ipfilter_aggregated.dat](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/refs/heads/main/ipfilter_aggregated.dat) | Plain text for clients that read DAT files directly |
| [ipfilter_aggregated.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/refs/heads/main/ipfilter_aggregated.zip) | The same DAT file in a ZIP archive |

For automatic updates, copy the link that matches your client's supported format.

## Updates and exclusions

[GitHub Actions](https://github.com/Weegley/ipfilter_aggregated/actions/workflows/Download%20And%20Combine.yml) is scheduled to check both sources daily at 06:00 UTC. If a download or validation fails, the previous files remain available.

The [exceptions](exceptions) file excludes these networks from the combined filter:

- `10.0.0.0/8`
- `172.16.0.0/12`
- `192.168.0.0/16`

## Original archives

The source archives are mirrored unchanged. The exclusions above apply only to the combined filter.

- [ipfilter.app.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/main/ipfilter.app.zip) from [DavidMoore/ipfilter](https://github.com/DavidMoore/ipfilter)
- [emule-security.zip](https://raw.githubusercontent.com/Weegley/ipfilter_aggregated/main/emule-security.zip) from [eMule Security](https://www.emule-security.org/)

The lists are provided as is. See the original sources for licensing and attribution.
