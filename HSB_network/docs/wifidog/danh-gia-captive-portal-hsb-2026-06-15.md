# Danh gia Wifidog va captive portal cho HSB - 2026-06-15

## Ket luan nhanh

Khong nen chon Wifidog lam nen tang production moi cho HSB. Wifidog van co gia tri de hoc mo hinh captive portal gateway/auth-server, nhung stack cu, auth server PHP khong co release cong khai, gateway release moi nhat rat cu va viec van hanh se thanh no ky thuat.

Huong nen uu tien:

1. Neu guest WiFi dang do UniFi quan ly: danh gia UniFi Guest/Hotspot Portal truoc.
2. Neu muon enforce tai firewall trung tam: danh gia FortiGate captive portal tren interface/VLAN khach.
3. Neu muon tach rieng gateway ma van dung open-source: uu tien openNDS hon Wifidog.
4. Neu chi can "bam chap nhan dieu khoan de vao Internet": Nodogsplash du nhe va don gian hon.
5. MikroTik HotSpot chi nen dung khi chap nhan dat captive portal tren DEV2 hoac mot RouterOS gateway rieng cho VLAN guest. Khong nen tron vao core multi-WAN hien tai neu chua co ly do ro.

## Wifidog la gi

Wifidog gom hai phan:

- `wifidog-gateway`: daemon C chay tren gateway Linux/OpenWrt, chen firewall rule, redirect client chua xac thuc sang portal.
- `wifidog-auth`: auth server PHP, luu user/session va tra quyet dinh access ve gateway.

Flow co ban:

1. Client vao SSID/VLAN guest.
2. Gateway chan Internet va bat HTTP redirect.
3. Portal hien trang dang nhap hoac chap nhan dieu khoan.
4. Auth server cap token/session.
5. Gateway mo Internet cho IP/MAC client trong thoi gian/session quota.

Kien truc nay dung de hieu captive portal, nhung khong phai lua chon tot nhat neu HSB can trien khai moi nam 2026.

## Ly do khong uu tien Wifidog

### 1. Tinh duy tri kem

`wifidog-gateway` tren GitHub hien van la repo public, nhung release moi nhat duoc GitHub hien thi la WiFiDog 1.3.0 ngay 2015-10-25. `wifidog-auth` la PHP auth server va GitHub hien "No releases published". Day la tin hieu xau cho production moi: kho tim package hien dai, kho danh gia security patch, va kho tuyen nguoi van hanh.

### 2. Tach gateway/auth lam tang chi phi van hanh

HSB hien da co FortiGate, MikroTik, Cisco core, UniFi AP va nhieu VLAN. Neu them Wifidog, phai van hanh them:

- Linux/OpenWrt gateway dung duong traffic guest.
- PHP web app + database.
- TLS certificate, backup, monitoring, log retention.
- Firewall exception cho captive portal detection.
- Quy trinh reset session, bypass device, guest support.

Neu requirement chi la guest portal co dieu khoan su dung, day la qua nang.

### 3. HTTPS va captive portal detection hien dai phuc tap hon thoi Wifidog

Captive portal khong con don gian nhu bat HTTP redirect. Thiet bi hien dai dung captive portal detection rieng, HTTPS mac dinh, HSTS, DoH/DoT va nhieu app khong mo browser. Neu tu lap Wifidog, can test thuc te voi iOS, Android, Windows, macOS va cac browser chinh.

openNDS dang noi ro hon ve CPD/CPI va RFC 8910/RFC 8908, nen phu hop hon neu HSB muon open-source gateway co kha nang hien dai.

## So sanh phuong an

| Phuong an | Hop khi nao | Diem manh | Diem yeu | Verdict cho HSB |
| --- | --- | --- | --- | --- |
| UniFi Guest/Hotspot Portal | Guest SSID nam tren UniFi AP/controller | Gan voi WiFi layer, it dung den core routing | Phu thuoc UniFi controller va tinh nang ban dang co | Uu tien neu guest WiFi nam tren UniFi |
| FortiGate Captive Portal | Muon enforce bang policy firewall | Co san tren FortiGate, co local/external portal, group auth, exemption | Can thiet ke VLAN/interface va policy ro; co the anh huong flow firewall | Uu tien neu muon quan tri tap trung tai firewall |
| MikroTik HotSpot | Guest gateway la RouterOS | Manh ve hotspot/RADIUS/quota, khong can server PHP rieng | DEV2 dang la edge multi-WAN production; them HotSpot vao day lam tang blast radius | Chi nen dung tren RouterOS gateway rieng hoac VLAN guest da tach |
| openNDS | Can open-source gateway Linux/OpenWrt | Nho, hien dai hon Wifidog, co FAS API, quota va CPD/CPI | Van can gateway rieng va van hanh Linux/OpenWrt | Lua chon open-source dang gia nhat |
| Nodogsplash | Chi can splash/continue page | Don gian, nhe, it phu thuoc | It tinh nang auth nang cao, khong co traffic control noi tai | Tot cho demo/guest terms don gian |
| Wifidog | Hoc mo hinh gateway/auth server cu | Kien truc ro, tai lieu lich su nhieu | Cu, release/maintenance yeu, PHP auth server | Khong khuyen nghi production moi |

## Kien truc HSB nen xem xet

### Option A - UniFi Guest Portal

Dung khi guest SSID dang terminate tren UniFi AP/controller va muc tieu la:

- Khach vao WiFi, xem trang dieu khoan.
- Tach VLAN guest khoi VLAN noi bo.
- Gioi han bandwidth o WiFi/controller hoac firewall.

Can kiem tra them:

- UniFi controller hien dang chay o dau.
- Guest VLAN nao dang/du kien dung.
- Controller co online lien tuc khong.
- Co can voucher, password, phone/email capture hay chi disclaimer.

### Option B - FortiGate Captive Portal

Dung khi HSB muon FortiGate la diem enforcement chinh:

- FortiGate ap captive portal tren interface/VLAN guest.
- Policy sau auth moi cho ra Internet.
- Co exemption cho DNS, DHCP, captive portal detection, update endpoint neu can.

Day la huong sach neu guest traffic di qua FortiGate va BGH muon quan tri/security theo firewall.

### Option C - Open-source gateway rieng

Dung khi muon thu nghiem hoac can portal tuy bien sau:

- Tao VLAN guest rieng.
- Dat mini PC/OpenWrt gateway lam default gateway cua VLAN guest.
- Cai openNDS, tich hop FAS neu can auth rieng.
- FortiGate/MikroTik chi route/NAT theo thiet ke da kiem soat.

Khong nen dua gateway thu nghiem vao DEV2 production multi-WAN ngay tu dau.

## Checklist truoc khi chon giai phap

- Xac dinh guest SSID/VLAN hien co hay se tao moi.
- Xac dinh luu luong guest co di qua FortiGate hay route truc tiep ra MikroTik.
- Chot muc tieu: disclaimer, voucher, username/password, SMS, email capture, hay RADIUS/AD.
- Chot log can gi: MAC, IP, thoi gian, user, dung luong, URL khong nen log neu khong co policy phap ly.
- Chot ai van hanh portal: network team hay app/dev team.
- Test toi thieu iOS, Android, Windows, macOS.
- Test tinh huong thiet bi khong hien captive popup.
- Test logout/session timeout/quota.
- Test bypass cho may in, POS, camera, IoT neu co.
- Viet rollback: tat captive portal va cho guest VLAN ra Internet theo policy tam thoi.

## De xuat buoc tiep theo

Neu tiep tuc theo huong tai lieu/POC, nen lam theo thu tu:

1. Ve so do guest WiFi hien tai: SSID, AP/controller, VLAN, gateway, firewall path.
2. Chon hai ung vien de POC: FortiGate captive portal va openNDS.
3. Tao bang test case client device.
4. Moi sau do moi lap cau hinh thu nghiem. Khong apply tren DEV1/DEV2 production truoc khi co backup va cua so rollback.

## Nguon tham khao

- Wifidog gateway: https://github.com/wifidog/wifidog-gateway
- Wifidog auth server: https://github.com/wifidog/wifidog-auth
- FortiGate captive portal: https://docs.fortinet.com/document/fortigate/7.4.0/administration-guide/934626/captive-portals
- openNDS: https://github.com/openNDS/openNDS
- Nodogsplash: https://github.com/nodogsplash/nodogsplash
