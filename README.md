[ภาษาไทย](README.md) | [English](README.en.md)

# Multi-Zone Network Segmentation & HA Infrastructure Project

โปรเจกต์จำลองระบบโครงสร้างพื้นฐานไอทีแบบ 4 โซน (จำลองอาคารสำนักงาน 4 ชั้น) ที่แยกเครือข่ายตามระดับความปลอดภัย มีระบบยืนยันตัวตนก่อนใช้งาน, การเชื่อมต่อรีโมทจากระยะไกลแบบเข้ารหัส, Nginx HA Cluster ที่สลับเครื่องทำงานแทนกันได้เมื่อตัวหลักล่ม และระบบเฝ้าระวังที่สั่งกู้คืน service อัตโนมัติผ่าน Alertmanager + Webhook พร้อมแจ้งเตือนผ่าน Telegram

ทั้งโปรเจกต์รันจริงบน Virtual Machine (Ubuntu Server 24.04 LTS และ pfSense) บนโน้ตบุ๊ก RAM 16 GB โดยคุมการใช้ RAM รวมของ VM ไว้ที่ประมาณ 4.6 GB และจำลองฝั่งฮาร์ดแวร์เครือข่าย Cisco ไว้ในไฟล์ Packet Tracer (`SmartBuilding-Topology.pkt`) ควบคู่กัน

---

## ผังสถาปัตยกรรมระบบ

### โครงสร้างตึก 4 ชั้นและเส้นทางข้อมูล
![Building Architecture](Diagram01-building.jpeg)

### ภาพรวมเทคโนโลยีที่ใช้
![Tech Stack Tree](Diagram01-tree.jpeg)

---

## การแบ่งวงเครือข่ายและ IP Plan (VLSM)

ออกแบบให้ตัวเลข IP ชุดที่ 3 สอดคล้องกับเลข VLAN เพื่อให้ไล่เช็กและอ่าน Log ได้ง่าย:

| โซน / ชั้น | VLAN / VMware | Subnet (VLSM) | Gateway | รายละเอียดและการควบคุมสิทธิ์ |
| :--- | :--- | :--- | :--- | :--- |
| **ขาออกอินเทอร์เน็ต (WAN)** | `VMnet8` (NAT) | รับจาก VMware NAT | VMware NAT | ขา WAN ของ `pfSense-GW` |
| **สะพานเชื่อม Router** | `VMnet5` | `10.0.0.0/30` | - | เชื่อม `pfSense-GW` (`.1`) กับ `Core-Router` (`.2`) |
| **ชั้น 1: แขก (DMZ)** | VLAN 10 (`VMnet6`) | `10.10.10.0/23` | `10.10.10.1` | รองรับ 500 เครื่อง (DHCP `.10.11–.11.254`), ล็อกอินผ่าน FreeRADIUS, ออกเน็ตได้อย่างเดียว (บล็อกเข้าวงในทั้งหมด) |
| **ชั้น 2: พนักงาน (Office)** | VLAN 20 (`VMnet7`) | `10.10.20.0/24` | `10.10.20.1` | เครื่องพนักงาน เข้าเว็บ Cluster (`80/443`) และออกเน็ตได้ แต่บล็อก SSH และห้ามเข้าห้อง Admin |
| **ชั้น 3: เซิร์ฟเวอร์ (Cluster)** | VLAN 30 (`VMnet9`) | `10.10.30.0/24` | `10.10.30.1` | **VIP `10.10.30.10`**, `Cluster-Node1` (`.11`), `Cluster-Node2` (`.12`) |
| **ชั้น 4: ห้องควบคุม (Admin)** | VLAN 99 (`VMnet10`) | `10.10.99.0/28` | `10.10.99.1` | จำกัดขนาดวงเหลือ 14 IP: `Admin-Control` (`.10`), เครื่องแอดมิน (`.14`) |
| **ท่อรีโมท (VPN)** | `WG_ADMIN` | `10.200.0.0/24` | `10.200.0.1` | ท่อ WireGuard VPN เข้ารหัส (`UDP 51820`) สำหรับแอดมินรีโมทจากภายนอก |

---

## ระบบรีโมทและการบริหารจัดการจากระยะไกล
- **จากภายนอกตึก (Remote Access):** เชื่อมต่อผ่านท่อ **WireGuard VPN (`10.200.0.0/24`)** บน `pfSense-GW` (พอร์ต `UDP 51820`) เพื่อมุดเข้าจัดการ `Admin-Control` และ `Cluster-Node1/2` โดยไม่ต้องเปิดพอร์ต SSH ออกสู่อินเทอร์เน็ต
- **เข้าหน้าตั้งค่า Firewall ผ่าน Jump Host:** ใช้ SSH Local Port Forwarding (`ssh -L 8443:10.0.0.1:443`) มุดผ่าน `Core-Router` เข้าจัดการหน้าเว็บ `pfSense-GW`
- **การคุมเครื่องภายในจากห้อง Admin (`VLAN 99`):** ใช้ SSH key-based authentication (`Ed25519`) จาก `Admin-Control` ไปยังทุกเครื่องโดยปิด `PermitRootLogin` และใช้ **Ansible** สั่งอัปเดต/แก้ไขค่าทุกเครื่องพร้อมกัน

---

## สิ่งที่ทำในโปรเจกต์ (Phase 1 – Phase 6)
1. **Perimeter Security & NAC (`pfSense-GW`):** แยกโซน DMZ ชั้น 1 กั้นไม่ให้เข้า `INTERNAL_NETS` และติดตั้ง `freeradius3` + Captive Portal บังคับแขกล็อกอิน (`guest01`) ก่อนออกเน็ต
2. **Dynamic Routing & VPN (`FRRouting` + `WireGuard`):** เปิด OSPF Area 0 ระหว่าง `pfSense-GW` กับ `Core-Router` (`ip ospf passive` บนขา LAN) พร้อม Hybrid Outbound NAT เพื่อให้ทุกชั้นออกเน็ตได้ และทดสอบ eBGP Peering (`AS 65001 <-> AS 65002`)
3. **High Availability Cluster (`Nginx` + `Keepalived`):** ทำ Active/Standby บน `Cluster-Node1` และ `Node2` ใช้ Virtual IP `10.10.30.10` โดยเช็ก Process `nginx` ทุก 2 วินาที หาก `nginx` ดับหรือปิดเครื่อง `Node1` ตัว VIP จะย้ายไป `Node2` ทันที
4. **Automation & Centralized Logging (`Ansible` + `rsyslog`):** เขียน Playbook `heal-nginx.yml` สำหรับปลุก Web Server และตั้ง `rsyslog` พอร์ต `514` บน `Admin-Control` เพื่อรวม Log จากทุกเครื่องมาเก็บไว้ที่ `/var/log/remote/`
5. **Monitoring & Automated Service Recovery (`Prometheus` + `Grafana` + `Alertmanager`):** เก็บค่าเครื่องด้วย `node_exporter`, เช็กหน้าเว็บด้วย `blackbox_exporter`, แสดงกราฟบน Grafana (Dashboard `1860`), ส่งแจ้งเตือนเข้า Telegram และยิง Webhook (`self-healer.service`) สั่ง Ansible กู้คืน `nginx` อัตโนมัติเมื่อเว็บล่ม
6. **Inter-Zone Firewall, Chaos Test & Packet Tracer:** วาง `iptables FORWARD` บน `Core-Router` กั้นการเข้าถึงข้ามชั้น, ทดสอบปิดเครื่อง `Node1` จริงเพื่อเช็กการสลับตัวและแจ้งเตือน Telegram และจำลองโครงข่ายทั้งหมดบน Cisco Packet Tracer (`SmartBuilding-Topology.pkt`)

---

## เทียบ Lab จำลอง vs ระบบจริงในองค์กร

| ส่วนประกอบ | สิ่งที่ใช้ใน Lab | สิ่งที่ใช้ในองค์กรจริง (Production) |
| :--- | :--- | :--- |
| **Firewall & NAC** | `pfSense` + `freeradius3` | **Next-Gen Firewall** (FortiGate, Palo Alto) + **Cisco ISE / Aruba ClearPass** |
| **Core Routing** | Ubuntu + `FRRouting` + `iptables` | **Core Layer 3 Switch** (Cisco Catalyst) + **Dual-ISP BGP** |
| **Switch & VLAN** | VMware `VMnet` + Packet Tracer (`.pkt`) | **Managed Switch** (802.1Q VLANs, Trunk, LACP Redundancy) |
| **Server Cluster** | `Nginx` + `Keepalived` (Active-Standby) | **VMware ESXi / Proxmox Cluster** + **F5 / HAProxy** (Active-Active) |
| **Automation & Log** | `Ansible` CLI + `rsyslog` | **Ansible Automation Platform (AWX)** + **Grafana Loki / ELK / SIEM** |
| **Monitor & Auto-Heal** | Prometheus + Alertmanager + Python Webhook | **Prometheus HA / Thanos** + **Event-Driven Ansible (EDA)** |

---

## ปัญหาที่เจอระหว่างทำจริงและวิธีแก้ไข
- **VMware `VMnet5` ไม่รับ Subnet `/30` (`0xfffffff8`):** Virtual Network Editor ของ VMware จำกัดมาสก์เล็กสุดที่ `/29` เลยตั้ง `/29` ที่ตัวสวิตช์ VMware แล้วไปตั้ง `/30` ข้างใน `pfSense` และ `Core-Router` แทน
- **Ubuntu 24.04 ค้างตอนบูตติดตั้งที่ `snapd.seeded.service`:** ตัว Live ISO ใช้ RAM เยอะตอนแตกไฟล์ติดตั้ง เลยปรับ RAM ชั่วคราวเป็น 1024 MB ตอนลง แล้วค่อยลดกลับมา 512 MB ตอนใช้งานจริง (กิน RAM จริง ~239 MB) และขยาย `ubuntu-lv` ให้เต็ม 100% ของดิสก์
- **IP ชนกันบน `VMnet10` (`10.10.99.1`):** VMware แจก `.1` ให้การ์ดแลนบน Windows ชนกับ `Core-Router` จึงย้าย IP ฝั่ง Windows ไปที่ `10.10.99.14/28` (ไม่ใส่ Gateway เพื่อไม่ให้แย่งเน็ตหลัก)
- **FRRouting 10.5.1 เตือน `deprecated` และ eBGP ติดสถานะ `(Policy)`:** ย้ายคำสั่ง `passive-interface` ไปใส่ที่ระดับ `interface` (`ip ospf passive`), ปลดล็อก RFC 8212 ด้วย `no bgp ebgp-requires-policy`, และเปลี่ยน Outbound NAT ของ pfSense เป็นโหมด Hybrid
- **WireGuard Handshake ติดแต่ Ping Timeout:** เมื่อ Assign `tun_wg0` เป็น `WG_ADMIN` ใน pfSense แล้ว ต้องตั้ง IP แบบ `Static IPv4` ในหน้า `Interfaces -> WG_ADMIN` และเปิดกฎ `Pass` ในแท็บ `WireGuard` ด้วย
- **Ansible `become: yes` ติดถามรหัส `sudo`:** เพราะ Ansible ห่อคำสั่งด้วย `sudo /bin/sh -c 'python3 ...'` จึงตั้งค่า `NOPASSWD: ALL` ให้บัญชี automation ใน `/etc/sudoers.d/` (ตรวจด้วย `visudo -cf`)
- **Alertmanager ไม่ส่ง `[RESOLVED]` และยิง Webhook ซ้ำ:** เพิ่ม `send_resolved: true` ใน `telegram_configs` และวาง `- receiver: 'telegram-admin'` ต่อท้าย `continue: true`
- **Cisco ACL บล็อก DHCP ของแขก:** ตอนขอ IP ต้นทางยังเป็น `0.0.0.0` จึงเพิ่ม `permit udp any any eq 67` และ `permit icmp ... host 10.10.10.1` ไว้บนสุดของ `DMZ_IN`

---

## โครงสร้างไฟล์ใน Repository และคู่มือ Packet Tracer
- **`SmartBuilding-Topology.pkt`** — ไฟล์จำลองโครงข่าย 4 ชั้น + Wi-Fi AP + OSPF + eBGP + Extended ACL (ดูวิธีเปิดใช้งาน ทดสอบ และคำอธิบายคำสั่ง Cisco IOS เทียบกับ Linux ได้ใน [PACKET_TRACER_GUIDE.md](PACKET_TRACER_GUIDE.md))
- **`configs/`** — รวมไฟล์ Config ที่ใช้จริง (ล้างรหัสผ่านและ Token ลับออกหมดแล้ว)
- **`screenshots/`** — ภาพผลการทดสอบครบทุกขั้นตอนตั้งแต่ `01` ถึง `29`

| ขั้นตอนสำคัญ | หลักฐานการทดสอบ |
| :--- | :--- |
| OSPF `Full` & ออกเน็ตได้ทุกชั้น | [08-ospf-neighbor-and-internet.png](screenshots/08-ospf-neighbor-and-internet.png) |
| ท่อ WireGuard VPN เชื่อมติด | [10-wireguard-vpn-connected.png](screenshots/10-wireguard-vpn-connected.png) |
| Cluster Failover (`Node1` -> `Node2`) | [13-cluster-vip-failover-node2.png](screenshots/13-cluster-vip-failover-node2.png) |
| DMZ โดนบล็อก / Office เข้า VIP ได้ | [15-client-vlan10-dmz-nac-blocked.png](screenshots/15-client-vlan10-dmz-nac-blocked.png) / [16-client-vlan20-office-vip-pass.png](screenshots/16-client-vlan20-office-vip-pass.png) |
| Ansible Playbook ซ่อมเว็บอัตโนมัติ | [20-ansible-playbook-self-heal-changed.png](screenshots/20-ansible-playbook-self-heal-changed.png) |
| รวม Log กลาง (`rsyslog`) | [21-centralized-logging-rsyslog.png](screenshots/21-centralized-logging-rsyslog.png) |
| กราฟ Grafana Dashboard | [23-grafana-monitoring-dashboard.png](screenshots/23-grafana-monitoring-dashboard.png) |
| Automated Recovery + แจ้งเตือน Telegram | [25-self-healing-auto-recovery-telegram.png](screenshots/25-self-healing-auto-recovery-telegram.png) |
| Chaos Test ปิดเครื่อง `Node1` จริง | [26-chaos-test-node1-shutdown-failover.png](screenshots/26-chaos-test-node1-shutdown-failover.png) / [27-chaos-test-telegram-firing-and-resolved.png](screenshots/27-chaos-test-telegram-firing-and-resolved.png) |
| ผัง Packet Tracer | [29-packet-tracer-topology.png](screenshots/29-packet-tracer-topology.png) |
