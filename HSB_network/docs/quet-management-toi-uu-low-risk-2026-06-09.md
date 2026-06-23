# Quet management va toi uu low-risk - 2026-06-09

## Pham vi

Da quet read-only tu cac nguon:

- Cisco core `10.0.9.1`: CDP, LLDP, ARP, DHCP binding, MAC table.
- FortiGate `192.168.1.1`: ARP, device list, routing table.
- MikroTik CCR2004 `192.168.100.1`: ARP, neighbor, interface.
- Audit batch sau khi cap nhat inventory: `docs/audits/20260609-071348/summary.md`.

## Cap nhat `.netdevices.env`

Da bo sung `DEV7`:

- Ten tam: `UniFi AP Unknown 172.16.0.46`
- IP: `172.16.0.46`
- MAC: `28:70:4E:3F:BF:6D`
- Loai: `linux`
- Ghi chu: likely UniFi AP, cung OUI/model family voi DEV12, can confirm hostname/model trong UniFi Controller.

Da sua tham chieu VLAN:

- `VLAN_T1_6` tu thong tin cu/sai thanh `Wifi_Staff|10.0.10.0/23|10.0.10.1|...`
- Ly do: Cisco live dang co SVI `Vlan6 10.0.10.1/23`, DHCP pool `10.0.10.1 - 10.0.11.254`.

## Ket qua audit sau cap nhat

Audit OK:

- `DEV1` FortiGate `192.168.1.1`
- `DEV2` MikroTik CCR2004 `192.168.100.1`
- `DEV3` Cisco core `10.0.9.1`

Da phat hien nhung chua audit duoc:

- `DEV4` CBS access 1 `10.0.9.3`: authentication failed hoac trusted-host chan.
- `DEV5` CBS access 2 `10.0.9.4`: authentication failed hoac trusted-host chan.
- `DEV6` CBS access 3 `10.0.9.5`: authentication failed hoac trusted-host chan.
- `DEV7` UniFi AP unknown `172.16.0.46`: authentication failed hoac SSH/credential chua dung.
- `DEV8` DrayTek PoE switch `10.0.9.6`: authentication failed hoac trusted-host chan.
- `DEV9` Ruijie core toa 2 `10.0.99.1`: Paramiko khong verify duoc legacy `ssh-rsa`.
- `DEV10` MikroTik CRS328 `192.168.88.1`: timeout khi connect truc tiep; van thay qua Cisco LLDP.
- `DEV11` UniFi PoE switch `172.16.0.11`: authentication failed.
- `DEV12` UniFi AP `172.16.0.49`: authentication failed.
- `DEV13` UniFi AP `172.16.0.45`: authentication failed.

## Thiet bi thay duoc nhung khong them vao DEV entry

- `10.0.9.64`, MAC `18:C0:4D:18:A4:03`: endpoint/admin desktop trong VLAN9, khong mo SSH/HTTP/HTTPS luc test.
- Cac neighbor tren WAN/FTTH/Leaseline cua MikroTik: thiet bi ISP/khach hang khac tren segment provider, khong phai inventory noi bo.
- Nhieu client/AP MAC trong VLAN7: can UniFi Controller de phan biet AP, client va hostname chuan truoc khi them hang loat.

## Toi uu low-risk da ap

Da tat HTTP management tren FortiGate `LAG_Switch01`.

Truoc:

```text
set allowaccess ping https ssh snmp http
```

Sau:

```text
set allowaccess ping https ssh snmp
```

Backup:

- Pre-change: `backups/fortinet/pre-disable-http-lag-switch01-20260609-0715.conf`
- Post-change: `backups/fortinet/post-disable-http-lag-switch01-20260609-0715.conf`

Verify live:

```text
show system interface LAG_Switch01
set allowaccess ping https ssh snmp
```

## Toi uu low-risk nen lam tiep, chua ap

Chua tu ap cac muc duoi vi co the anh huong production neu thieu port-map hoac rollback:

1. Cisco trunk pruning tren Gi1/0/1-5: hien dang allow `1-4094`; can chot VLAN can di tren tung uplink.
2. Shutdown/parking VLAN cho port unused: can xac nhan khong co port du phong dang can cam nhanh.
3. Bat PortFast/BPDU Guard access ports: can tach ro access port va uplink/trunk.
4. Bat lai STP cho VLAN9 neu VLAN9 tiep tuc di tren trunk: can kiem tra loop/root design truoc.
5. Sua ket noi Ruijie legacy SSH trong tooling hoac dung OpenSSH/console de audit core toa 2.
6. Lay danh sach day du tu UniFi Controller de bo sung hostname/model/IP cua AP thay vi them theo MAC/ARP.

## Ket luan

Inventory management da lien tuc tu DEV1 den DEV13, khong con thieu DEV7. Them duoc mot AP UniFi nghi thieu (`172.16.0.46`) va da lam mot toi uu production rat it rui ro tren FortiGate: tat HTTP management, giu HTTPS/SSH/SNMP.
