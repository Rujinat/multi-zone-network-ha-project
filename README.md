# Smart Enterprise Building Infrastructure & Self-Healing Cluster

An end-to-end **Enterprise IT Infrastructure, Network Security, Automation, and Self-Healing Cluster** project built on **Ubuntu Server 24.04 LTS**, **pfSense**, **FRRouting**, **Keepalived**, **Ansible**, **Prometheus/Grafana/Alertmanager**, and **Cisco Packet Tracer**.

> **Portfolio Highlight:** Designed to run efficiently on a **16 GB RAM Windows 11 laptop** (~4.6 GB total VM RAM footprint) while implementing real-world production protocols (802.1Q/VLSM, NAC, OSPF/BGP, WireGuard VPN, VRRP HA, Centralized Syslog, and Closed-Loop Self-Healing with Telegram Alerts).

---

## Architecture Diagrams

### 4-Floor Smart Building Architecture & Traffic Flow
![Building Architecture](Diagram01-building.jpeg)

### Technology Stack Hierarchy
![Tech Stack Tree](Diagram01-tree.jpeg)

---

## Network & VLSM IP Plan

| Floor / Zone | Network / VLAN | Subnet (VLSM) | Gateway | Purpose & Security Policy |
| :--- | :--- | :--- | :--- | :--- |
| **WAN (Edge)** | `VMnet8` (NAT) | VMware NAT | VMware NAT | Internet uplink on `pfSense-GW` |
| **Transit Link** | `VMnet5` | `10.0.0.0/30` | - | Point-to-point link (`pfSense-GW` `.1` <-> `Core-Router` `.2`) |
| **Floor 1: DMZ** | VLAN 10 (`VMnet6`) | `10.10.10.0/23` | `10.10.10.1` | 500-host Guest DHCP (`.10.11–.11.254`), FreeRADIUS NAC, Internet-only (`INTERNAL_NETS` blocked) |
| **Floor 2: Office** | VLAN 20 (`VMnet7`) | `10.10.20.0/24` | `10.10.20.1` | Staff workstations; HTTP/HTTPS (`80/443`) to Server Cluster only, SSH/Admin blocked |
| **Floor 3: Cluster** | VLAN 30 (`VMnet9`) | `10.10.30.0/24` | `10.10.30.1` | HA Web Cluster: **VIP `10.10.30.10`**, `Node1` (`.11`), `Node2` (`.12`) |
| **Floor 4: Admin** | VLAN 99 (`VMnet10`) | `10.10.99.0/28` | `10.10.99.1` | `Admin-Control` (`.10`), Admin Host (`.14`); full SSH/Ansible/Monitoring access |
| **VPN Tunnel** | `WG_ADMIN` | `10.200.0.0/24` | `10.200.0.1` | Encrypted WireGuard remote admin access (`UDP 51820`) |

---

## Lab vs. Production Mapping (Interview Reference)

| Layer | Lab Implementation (Lightweight VMs) | Enterprise Production Equivalent |
| :--- | :--- | :--- |
| **Perimeter Firewall & NAC** | `pfSense-GW` + `freeradius3` + Captive Portal | **Next-Gen Firewall** (FortiGate / Palo Alto) + **Cisco ISE / Aruba ClearPass** (802.1X) |
| **Core Routing** | `Core-Router` (Ubuntu 24.04 + FRRouting + `iptables`) | **Core Layer 3 Switch** (Cisco Catalyst 9300/9500) + **Dual-ISP Edge BGP** |
| **Network Segmentation** | VMware `VMnet5–10` + Cisco Packet Tracer (`.pkt`) | **Managed Switches** with 802.1Q VLANs, Trunking, & LACP Redundancy |
| **HA Server Cluster** | `Cluster-Node1/2` (Nginx + Keepalived VRRP VIP) | **Bare-Metal / ESXi / Proxmox Cluster** + **F5 BIG-IP / HAProxy** (Active-Active) |
| **Automation & Logging** | `Admin-Control` (Ansible + `rsyslog` TCP `514`) | **Red Hat Ansible Automation Platform (AWX)** + **Grafana Loki / ELK / SIEM** |
| **Observability & Self-Heal** | Prometheus + Blackbox + Grafana (`1860`) + Alertmanager + Python Webhook -> Ansible + Telegram | **Prometheus HA / Thanos** + **Event-Driven Ansible (EDA)** + **Slack / PagerDuty** |

---

## Key Features Implemented
1. **Perimeter Security & NAC (Phase 1):** `pfSense-GW` isolates Floor 1 DMZ (`INTERNAL_NETS` blocked top-down) and enforces Captive Portal authentication via `freeradius3`.
2. **Dynamic Routing & Encrypted VPN (Phase 2):** OSPF Area 0 (`RFC 2328`) with `ip ospf passive` on LANs, Hybrid Outbound NAT, eBGP Peering (`AS 65001 <-> AS 65002`), and WireGuard VPN (`10.200.0.1/24`).
3. **High Availability Web Cluster (Phase 3):** Keepalived VRRP (`VRID 51`, `pgrep -x nginx`, `weight 20`) manages VIP `10.10.30.10/24` with automatic sub-2s Failover & Failback.
4. **Centralized Control Room (Phase 4):** `Ed25519` passwordless SSH + `PermitRootLogin no`, Ansible Inventory & `heal-nginx.yml` Playbook, and `rsyslog` central log aggregation (`/var/log/remote/%HOSTNAME%/`).
5. **Observability & Closed-Loop Self-Healing (Phase 5):** Prometheus + Node Exporter + Blackbox Exporter (`http_2xx`) + Grafana Dashboard (`ID 1860`) + Alertmanager -> Telegram Bot & Python Webhook (`self-healer.service`) triggering `ansible-playbook heal-nginx.yml` automatically.
6. **East-West Isolation, Chaos Testing & Cisco Lab (Phase 6):** `iptables FORWARD` isolates VLAN 99 and restricts VLAN 20->30 to `80/443`; Chaos Test (`Node1` full shutdown) proves VIP failover + Telegram escalation; mirrored in **Cisco Packet Tracer** (`SmartBuilding-Topology.pkt` — see [PACKET_TRACER_GUIDE.md](PACKET_TRACER_GUIDE.md)).

---

## Real Troubleshooting & Engineering Lessons Learned
- **VMware `VMnet5` Mask Limit (`0xfffffff8`):** VMware Virtual Network Editor rejects masks smaller than `/29`; configured `/29` at the virtual L2 switch layer and `/30` inside `pfSense-GW`/`Core-Router`.
- **Ubuntu 24.04 Installer RAM & LVM:** Live ISO stalled at `snapd.seeded.service` with 512 MB RAM -> installed at 1024 MB, expanded `ubuntu-lv` to 100%, then scaled runtime RAM to 512 MB (~239 MB used).
- **`VMnet10` Host IP Conflict (`10.10.99.1`):** Windows Host Adapter claimed `.1`, colliding with `Core-Router`; moved Windows host to `10.10.99.14/28` (no default gateway).
- **FRRouting 10.5.1 OSPF & eBGP Defaults:** Replaced deprecated `passive-interface` with per-interface `ip ospf passive`; unlocked RFC 8212 eBGP `(Policy)` state with `no bgp ebgp-requires-policy`; added `INTERNAL_NETS` to pfSense Hybrid Outbound NAT.
- **pfSense WireGuard Interface Assignment:** Assigning `tun_wg0` to `WG_ADMIN` transfers IP ownership to `Interfaces -> WG_ADMIN` (`Static IPv4`) and requires a `Pass` rule on the `WireGuard` tab.
- **Ansible Automation & Sudoers:** `become: yes` wraps commands in `sudo /bin/sh -c 'python3 ...'`, requiring `NOPASSWD: ALL` for the dedicated automation account (`visudo -cf` validated).
- **Alertmanager Routing & Telegram `send_resolved`:** Enabled `send_resolved: true` in `telegram_configs` and added a sibling `- receiver: 'telegram-admin'` after `continue: true` so both Webhook self-healing and Telegram notifications fire.
- **Cisco ACL DHCP & Gateway Reachability:** Added `permit udp any any eq 67` (for `0.0.0.0` DHCP Discover) and `permit icmp ... host 10.10.10.1` above `deny` rules in `DMZ_IN`.

---

## Repository Structure
```text
.
├── README.md
├── PACKET_TRACER_GUIDE.md          # Cisco Packet Tracer setup, IOS breakdown & Linux comparison
├── SmartBuilding-Topology.pkt      # Cisco Packet Tracer simulation file (add after saving)
├── Diagram01-building.jpeg         # 4-Floor Smart Building architecture diagram
├── Diagram01-tree.jpeg             # Tech stack hierarchy diagram
├── configs/                        # Sanitized production-style configs (no secrets)
│   ├── core-router-netplan.yaml
│   ├── frr-ospf-bgp.conf
│   ├── keepalived-master.conf
│   ├── ansible-inventory.ini
│   ├── heal-nginx.yml
│   ├── rsyslog-central.conf
│   ├── prometheus.yml
│   ├── alertmanager.yml
│   ├── webhook_healer.py
│   └── iptables-forward.sh
└── screenshots/                    # 28+ step-by-step verification screenshots
```

---

## Verification Gallery Highlights
| Milestone | Screenshot |
| :--- | :--- |
| OSPF Neighbor `Full` & Internet | [08-ospf-neighbor-and-internet.png](screenshots/08-ospf-neighbor-and-internet.png) |
| WireGuard VPN Tunnel Active | [10-wireguard-vpn-connected.png](screenshots/10-wireguard-vpn-connected.png) |
| HA Cluster Failover (`Node1` -> `Node2`) | [13-cluster-vip-failover-node2.png](screenshots/13-cluster-vip-failover-node2.png) |
| DMZ Blocked vs Office VIP Pass | [15-client-vlan10-dmz-nac-blocked.png](screenshots/15-client-vlan10-dmz-nac-blocked.png) / [16-client-vlan20-office-vip-pass.png](screenshots/16-client-vlan20-office-vip-pass.png) |
| Ansible Self-Heal Playbook (`changed=1`) | [20-ansible-playbook-self-heal-changed.png](screenshots/20-ansible-playbook-self-heal-changed.png) |
| Centralized Logging (`rsyslog`) | [21-centralized-logging-rsyslog.png](screenshots/21-centralized-logging-rsyslog.png) |
| Grafana Monitoring Dashboard | [23-grafana-monitoring-dashboard.png](screenshots/23-grafana-monitoring-dashboard.png) |
| Closed-Loop Self-Healing Telegram | [25-self-healing-auto-recovery-telegram.png](screenshots/25-self-healing-auto-recovery-telegram.png) |
| Chaos Test (Node Shutdown & Alert) | [26-chaos-test-node1-shutdown-failover.png](screenshots/26-chaos-test-node1-shutdown-failover.png) / [27-chaos-test-telegram-firing-and-resolved.png](screenshots/27-chaos-test-telegram-firing-and-resolved.png) |
