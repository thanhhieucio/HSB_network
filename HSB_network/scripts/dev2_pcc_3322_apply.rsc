# PCC 3:3:1:3 for DEV2 MikroTik CCR2004 - 2026-06-10

:if ([:len [/routing table find name=to_leaseline]] = 0) do={/routing table add fib name=to_leaseline}
:if ([:len [/routing table find name=to_viettel]] = 0) do={/routing table add fib name=to_viettel}
:if ([:len [/routing table find name=to_ftth]] = 0) do={/routing table add fib name=to_ftth}
:if ([:len [/routing table find name=to_fpt]] = 0) do={/routing table add fib name=to_fpt}

/ip route add dst-address=0.0.0.0/0 gateway=119.17.206.185 routing-table=to_leaseline check-gateway=ping distance=1 comment="PCC-3322 route to_leaseline primary"
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out2 routing-table=to_leaseline distance=10 comment="PCC-3322 route to_leaseline backup viettel"
/ip route add dst-address=0.0.0.0/0 gateway=101.96.122.129 routing-table=to_leaseline check-gateway=ping distance=11 comment="PCC-3322 route to_leaseline backup ftth"
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out3 routing-table=to_leaseline distance=12 comment="PCC-3322 route to_leaseline backup fpt"

/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out2 routing-table=to_viettel distance=1 comment="PCC-3322 route to_viettel primary"
/ip route add dst-address=0.0.0.0/0 gateway=119.17.206.185 routing-table=to_viettel check-gateway=ping distance=10 comment="PCC-3322 route to_viettel backup leaseline"
/ip route add dst-address=0.0.0.0/0 gateway=101.96.122.129 routing-table=to_viettel check-gateway=ping distance=11 comment="PCC-3322 route to_viettel backup ftth"
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out3 routing-table=to_viettel distance=12 comment="PCC-3322 route to_viettel backup fpt"

/ip route add dst-address=0.0.0.0/0 gateway=101.96.122.129 routing-table=to_ftth check-gateway=ping distance=1 comment="PCC-3322 route to_ftth primary"
/ip route add dst-address=0.0.0.0/0 gateway=119.17.206.185 routing-table=to_ftth check-gateway=ping distance=10 comment="PCC-3322 route to_ftth backup leaseline"
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out2 routing-table=to_ftth distance=11 comment="PCC-3322 route to_ftth backup viettel"
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out3 routing-table=to_ftth distance=12 comment="PCC-3322 route to_ftth backup fpt"

/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out3 routing-table=to_fpt distance=1 comment="PCC-3322 route to_fpt primary"
/ip route add dst-address=0.0.0.0/0 gateway=119.17.206.185 routing-table=to_fpt check-gateway=ping distance=10 comment="PCC-3322 route to_fpt backup leaseline"
/ip route add dst-address=0.0.0.0/0 gateway=pppoe-out2 routing-table=to_fpt distance=11 comment="PCC-3322 route to_fpt backup viettel"
/ip route add dst-address=0.0.0.0/0 gateway=101.96.122.129 routing-table=to_fpt check-gateway=ping distance=12 comment="PCC-3322 route to_fpt backup ftth"

/ip firewall mangle add chain=prerouting action=accept dst-address-type=local comment="PCC-3322 bypass local"
/ip firewall mangle add chain=prerouting action=accept dst-address=10.0.0.0/8 comment="PCC-3322 bypass RFC1918 10/8"
/ip firewall mangle add chain=prerouting action=accept dst-address=172.16.0.0/12 comment="PCC-3322 bypass RFC1918 172.16/12"
/ip firewall mangle add chain=prerouting action=accept dst-address=192.168.0.0/16 comment="PCC-3322 bypass RFC1918 192.168/16"

/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_leaseline_conn per-connection-classifier=both-addresses:10/0 passthrough=yes comment="PCC-3322 conn leaseline 0"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_leaseline_conn per-connection-classifier=both-addresses:10/1 passthrough=yes comment="PCC-3322 conn leaseline 1"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_leaseline_conn per-connection-classifier=both-addresses:10/2 passthrough=yes comment="PCC-3322 conn leaseline 2"

/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_viettel_conn per-connection-classifier=both-addresses:10/3 passthrough=yes comment="PCC-3322 conn viettel 3"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_viettel_conn per-connection-classifier=both-addresses:10/4 passthrough=yes comment="PCC-3322 conn viettel 4"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_viettel_conn per-connection-classifier=both-addresses:10/5 passthrough=yes comment="PCC-3322 conn viettel 5"

/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_ftth_conn per-connection-classifier=both-addresses:10/6 passthrough=yes comment="PCC-3322 conn ftth 6"

/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_fpt_conn per-connection-classifier=both-addresses:10/7 passthrough=yes comment="PCC-3322 conn fpt 7"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_fpt_conn per-connection-classifier=both-addresses:10/8 passthrough=yes comment="PCC-3322 conn fpt 8"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-state=new connection-mark=no-mark action=mark-connection new-connection-mark=wan_fpt_conn per-connection-classifier=both-addresses:10/9 passthrough=yes comment="PCC-3322 conn fpt 9"

/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-mark=wan_leaseline_conn action=mark-routing new-routing-mark=to_leaseline passthrough=no comment="PCC-3322 route leaseline"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-mark=wan_viettel_conn action=mark-routing new-routing-mark=to_viettel passthrough=no comment="PCC-3322 route viettel"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-mark=wan_ftth_conn action=mark-routing new-routing-mark=to_ftth passthrough=no comment="PCC-3322 route ftth"
/ip firewall mangle add chain=prerouting in-interface=bond-to-fw connection-mark=wan_fpt_conn action=mark-routing new-routing-mark=to_fpt passthrough=no comment="PCC-3322 route fpt"

/ip firewall mangle add chain=forward action=change-mss new-mss=1452 protocol=tcp tcp-flags=syn out-interface=pppoe-out2 tcp-mss=!0-1452 comment="PCC-3322 MSS clamp Viettel"
/ip firewall mangle add chain=forward action=change-mss new-mss=1452 protocol=tcp tcp-flags=syn out-interface=pppoe-out3 tcp-mss=!0-1452 comment="PCC-3322 MSS clamp FPT"
