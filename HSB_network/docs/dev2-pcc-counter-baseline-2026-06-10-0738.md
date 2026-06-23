# DEV2 PCC counter baseline - 2026-06-10 07:38

Device: DEV2 MikroTik CCR2004 Edge Router `192.168.100.1`

Purpose: preserve the pre-reset WAN/PCC counters before starting a clean measurement window for the `PCC-3322` policy.

## Timestamp

- Router date/time: `2026-06-10 07:38:24`
- Time zone: `Asia/Ho_Chi_Minh`
- Uptime: `3w4d15h40m14s`
- RouterOS: `7.15.2 (stable)`

## WAN Interface Counters Before Reset

| WAN | Interface | RX byte | TX byte | RX packet |
|---|---|---:|---:|---:|
| Leaseline NetNam | `ether4_Leaseline_NetNam` | 2,443,023,163,135 | 389,655,882,657 | 2,193,198,888 |
| FTTH NetNam | `ether5_FTTH_NetNam` | 2,314,333,911,746 | 447,797,812,661 | 2,130,520,295 |
| Viettel PPPoE | `pppoe-out2` | 2,076,403,471,251 | 361,396,933,590 | 1,915,855,652 |
| FPT PPPoE | `pppoe-out3` | 2,132,925,081,216 | 332,013,278,490 | 1,945,986,686 |

These interface counters are cumulative since the last reset/router-interface lifecycle and are not limited to the post-PCC period.

## PCC Mangle Counters Before Reset

| Rule | Bytes | Packets |
|---|---:|---:|
| `PCC-3322 bypass local` | 269,863,971,215 | 255,771,946 |
| `PCC-3322 bypass RFC1918 10/8` | 262,941 | 4,465 |
| `PCC-3322 bypass RFC1918 172.16/12` | 632,798 | 9,896 |
| `PCC-3322 bypass RFC1918 192.168/16` | 294,221 | 4,046 |
| `PCC-3322 conn leaseline 0` | 138,428,209 | 529,470 |
| `PCC-3322 conn leaseline 1` | 125,702,491 | 492,399 |
| `PCC-3322 conn leaseline 2` | 114,480,389 | 382,826 |
| `PCC-3322 conn viettel 3` | 135,026,031 | 442,515 |
| `PCC-3322 conn viettel 4` | 128,346,117 | 365,715 |
| `PCC-3322 conn viettel 5` | 138,165,396 | 442,478 |
| `PCC-3322 conn ftth 6` | 125,626,294 | 416,966 |
| `PCC-3322 conn ftth 7` | 123,051,383 | 460,210 |
| `PCC-3322 conn fpt 8` | 131,564,816 | 397,716 |
| `PCC-3322 conn fpt 9` | 135,570,562 | 584,594 |
| `PCC-3322 route leaseline` | 45,422,285,968 | 61,087,668 |
| `PCC-3322 route viettel` | 11,532,413,311 | 34,688,696 |
| `PCC-3322 route ftth` | 55,002,795,604 | 59,195,668 |
| `PCC-3322 route fpt` | 9,537,698,766 | 24,782,084 |
| `PCC-3322 MSS clamp Viettel` | 31,741,139 | 535,035 |
| `PCC-3322 MSS clamp FPT` | 28,950,851 | 486,503 |

## Active PCC Connection Counts Before Reset

| PCC mark | Connections |
|---|---:|
| `wan_leaseline_conn` | 794 |
| `wan_viettel_conn` | 841 |
| `wan_ftth_conn` | 454 |
| `wan_fpt_conn` | 444 |

## Current Traffic Samples Before Reset

| WAN | RX rate | TX rate | Notes |
|---|---:|---:|---|
| Leaseline NetNam | 910.7 kbps | 525.3 kbps | clear CLI output |
| FTTH NetNam | 113.0 kbps | 255.5 kbps | clear CLI output |
| Viettel PPPoE | approx. 1.789 Mbps | approx. 1.078 Mbps | CLI output truncated as `1788.8...` / `1078.3...`, interpreted as kbps-scale |
| FPT PPPoE | approx. 1.369 Mbps | 293.3 kbps | CLI output truncated as `1369.1...`, interpreted as kbps-scale |

## Next Step

Reset only these counters to start a clean measurement window:

- Interface counters: `ether4_Leaseline_NetNam`, `ether5_FTTH_NetNam`, `pppoe-out2`, `pppoe-out3`
- Mangle counters: all current `PCC-3322` mangle rules

## Reset Applied

- Reset time recorded from router clock: `2026-06-10 07:40:40 Asia/Ho_Chi_Minh`
- Commands applied:
  - `/interface reset-counters [find where name=ether4_Leaseline_NetNam]`
  - `/interface reset-counters [find where name=ether5_FTTH_NetNam]`
  - `/interface reset-counters [find where name=pppoe-out2]`
  - `/interface reset-counters [find where name=pppoe-out3]`
  - `/ip firewall mangle reset-counters [find]`

## Post-Reset Verification

WAN counters after reset had small non-zero values because traffic resumed immediately:

| WAN | Interface | RX byte | TX byte | RX packet | TX packet |
|---|---|---:|---:|---:|---:|
| Leaseline NetNam | `ether4_Leaseline_NetNam` | 12,263,602 | 2,015,548 | 13,417 | 8,196 |
| FTTH NetNam | `ether5_FTTH_NetNam` | 7,996,617 | 705,939 | 7,757 | 2,299 |
| Viettel PPPoE | `pppoe-out2` | 2,552,543 | 649,193 | 3,063 | 2,311 |
| FPT PPPoE | `pppoe-out3` | 827,151 | 770,457 | 1,639 | 1,573 |

Mangle counters after reset were also small and increasing, confirming PCC rules are still matching traffic:

| Route mark rule | Bytes | Packets |
|---|---:|---:|
| `PCC-3322 route leaseline` | 14,972,057 | 27,370 |
| `PCC-3322 route viettel` | 8,679,098 | 25,290 |
| `PCC-3322 route ftth` | 4,756,256 | 11,297 |
| `PCC-3322 route fpt` | 4,033,125 | 13,355 |

Connectivity check after reset:

```text
/ping 8.8.8.8 count=5
sent=5 received=5 packet-loss=0% min-rtt=19ms160us avg-rtt=19ms170us max-rtt=19ms177us
```
