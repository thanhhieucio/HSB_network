# Wifidog

This folder keeps all notes and future artifacts related to Wifidog captive portal research for the HSB network.

## Documents

- `danh-gia-captive-portal-hsb-2026-06-15.md` - practical Wifidog and captive portal evaluation for HSB.

## Purpose

- Learn how Wifidog works as a captive portal.
- Compare Wifidog with current practical options for HSB, such as UniFi Guest Portal, MikroTik Hotspot, FortiGate Captive Portal, Nodogsplash, and openNDS.
- Keep any future test configs, diagrams, risk notes, and deployment plans in one place.

## Current understanding

Wifidog has two main parts:

- `wifidog-gateway`: runs on a Linux/OpenWrt-style gateway and controls client Internet access with firewall rules.
- `wifidog-auth`: a PHP-based authentication portal/server that validates users and returns access decisions to the gateway.

Basic flow:

1. Client joins the guest WiFi or guest VLAN.
2. Gateway blocks general Internet access.
3. Client is redirected to the portal/auth server.
4. User accepts terms or authenticates.
5. Auth server returns a token/decision.
6. Gateway opens Internet access for that client for the allowed session.

## Initial verdict

Wifidog is useful for learning captive portal architecture, but it is old for new production deployment. For HSB, prefer evaluating built-in platform options first:

- UniFi Guest Portal if the guest SSID is controlled by UniFi.
- MikroTik Hotspot if the captive portal should live on RouterOS.
- FortiGate Captive Portal if access control should be enforced at FortiGate policy level.
- openNDS or Nodogsplash if an OpenWrt/Linux gateway is required.

## Source links

- Wifidog gateway: https://github.com/wifidog/wifidog-gateway
- Wifidog auth server: https://github.com/wifidog/wifidog-auth
- OpenWrt Wifidog package: https://github.com/openwrt/packages/tree/master/net/wifidog
- openNDS: https://github.com/openNDS/openNDS
- Nodogsplash: https://github.com/nodogsplash/nodogsplash
