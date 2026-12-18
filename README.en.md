[ภาษาไทย](README.md) | [English](README.en.md)

# Multi-Zone Network Segmentation & HA Infrastructure Project

A simulated 4-zone office network project featuring segmented security zones, Captive Portal-based network access control (NAC), encrypted remote management, an Active-Standby Nginx HA cluster, centralized logging, and alert-driven automated service recovery with Telegram notifications.

Built on **Ubuntu Server 24.04 LTS** and **pfSense** (tuned to run within ~4.6 GB total VM RAM on a 16 GB Windows 11 laptop), paired with a **Cisco Packet Tracer** hardware simulation (`SmartBuilding-Topology.pkt`).

---

## Architecture Diagrams

### 4-Floor Building Topology & Traffic Flow
![Building Architecture](Diagram01-building.jpeg)

### Technology Stack Overview
![Tech Stack Tree](Diagram01-tree.jpeg)

---

## Network & VLSM IP Plan

| Floor / Zone | VLAN / VMnet | Subnet (VLSM) | Gateway | Purpose & Policy |
| :--- | :--- | :--- | :--- | :--- |
| **WAN (Edge)** | `VMnet8` (NAT) | VMware NAT | VMware NAT | Internet uplink on `pfSense-GW` |
| **Transit Link** | `VMnet5` | `10.0.0.0/30` | - | Point-to-point link (`pfSense-GW` `.1` <-> `Core-Router` `.2`) |
| **Floor 1: DMZ** | VLAN 10 (`VMnet6`) | `10.10.10.0/23` | `10.10.10.1` | 500-host Guest DHCP (`.10.11–.11.254`), FreeRADIUS NAC, Internet-only (`INTERNAL_NETS` blocked) |
| **Floor 2: Office** | VLAN 20 (`VMnet7`) | `10.10.20.0/24` | `10.10.20.1` | Staff workstations; HTTP/HTTPS (`80/443`) to Server Cluster only, SSH/Admin blocked |
| **Floor 3: Cluster** | VLAN 30 (`VMnet9`) | `10.10.30.0/24` | `10.10.30.1` | HA Web Cluster: **VIP `10.10.30.10`**, `Cluster-Node1` (`.11`), `Cluster-Node2` (`.12`) |
| **Floor 4: Admin** | VLAN 99 (`VMnet10`) | `10.10.99.0/28` | `10.10.99.1` | `Admin-Control` (`.10`), Admin Host (`.14`); full management access |
| **VPN Tunnel** | `WG_ADMIN` | `10.200.0.0/24` | `10.200.0.1` | Encrypted WireGuard remote admin access (`UDP 51820`) |

---

## Remote Access & Management
- **External Remote Access:** Admins connect via **WireGuard VPN (`10.200.0.0/24`, `UDP 51820`)** on `pfSense-GW` without exposing SSH directly to the WAN.
- **Firewall WebGUI Access:** Accessed via SSH Local Port Forwarding (`ssh -L 8443:10.0.0.1:443`) through `Core-Router` as a Jump Host.
- **Internal Control Plane (`VLAN 99`):** `Admin-Control` manages all nodes via SSH key-based authentication (`Ed25519`, `PermitRootLogin no`) and **Ansible**.

---

## What Was Built (Phases 1–6)
1. **Perimeter & NAC (`pfSense-GW`):** Top-down firewall rules isolating DMZ from `INTERNAL_NETS`, plus `freeradius3` + Captive Portal (`guest01`).
2. **Dynamic Routing & VPN (`FRRouting` + `WireGuard`):** OSPF Area 0 (`ip ospf passive` on LANs) + Hybrid Outbound NAT for building-wide Internet, eBGP peering (`AS 65001 <-> AS 65002`), and WireGuard VPN.
3. **HA Web Cluster (`Nginx` + `Keepalived`):** Active/Standby VRRP (`VRID 51`, `pgrep -x nginx`, `weight 20`) managing VIP `10.10.30.10/24` with automatic failover and failback.
4. **Automation & Centralized Logging (`Ansible` + `rsyslog`):** `heal-nginx.yml` recovery playbook and central `rsyslog` server (TCP/UDP `514`) storing per-host logs under `/var/log/remote/`.
5. **Monitoring & Automated Service Recovery (`Prometheus` + `Grafana` + `Alertmanager`):** `node_exporter` + `blackbox_exporter` (`http_2xx`), Grafana Dashboard (`ID 1860`), Telegram alerts, and a Python webhook listener (`self-healer.service`) running `ansible-playbook heal-nginx.yml` automatically on `NginxDown`.
6. **Inter-Zone Traffic Filtering, Chaos Test & Packet Tracer:** `iptables FORWARD` rules on `Core-Router`, full-node shutdown chaos testing, and a matching Cisco Packet Tracer topology (`SmartBuilding-Topology.pkt` — see [PACKET_TRACER_GUIDE.md](PACKET_TRACER_GUIDE.md)).

---

## Lab vs. Production Mapping

| Layer | Lab Setup | Enterprise Production Equivalent |
| :--- | :--- | :--- |
| **Firewall & NAC** | `pfSense` + `freeradius3` | **Next-Gen Firewall** (FortiGate, Palo Alto) + **Cisco ISE / Aruba ClearPass** |
| **Core Routing** | Ubuntu + `FRRouting` + `iptables` | **Core Layer 3 Switch** (Cisco Catalyst) + **Dual-ISP BGP** |
| **Switching & VLANs** | VMware `VMnet` + Packet Tracer (`.pkt`) | **Managed Switches** (802.1Q VLANs, Trunking, LACP) |
| **HA Cluster** | `Nginx` + `Keepalived` (Active-Standby) | **ESXi / Proxmox Cluster** + **F5 / HAProxy** (Active-Active) |
| **Automation & Logs** | `Ansible` CLI + `rsyslog` | **Ansible Automation Platform (AWX)** + **Grafana Loki / ELK / SIEM** |
| **Observability & Auto-Recovery** | Prometheus + Alertmanager + Python Webhook | **Prometheus HA / Thanos** + **Event-Driven Ansible (EDA)** |

---

## Key Troubleshooting Notes
- **VMware `VMnet5` `/30` Limit (`0xfffffff8`):** Set `/29` in VMware Virtual Network Editor and `/30` inside the VMs.
- **Ubuntu 24.04 512 MB Install & LVM:** Temporarily used 1024 MB during Live ISO install (`snapd.seeded.service`), expanded `ubuntu-lv` to 100%, then scaled runtime RAM back to 512 MB (~239 MB used).
- **`VMnet10` IP Conflict (`10.10.99.1`):** Moved Windows Host Adapter to `10.10.99.14/28` (no gateway) to avoid colliding with `Core-Router`.
- **FRRouting 10.5.1 Defaults:** Moved `passive-interface` to per-interface `ip ospf passive` and unlocked RFC 8212 eBGP `(Policy)` with `no bgp ebgp-requires-policy`.
- **pfSense WireGuard Assignment:** Assigning `tun_wg0` to `WG_ADMIN` requires `Static IPv4` inside `Interfaces -> WG_ADMIN` and a `Pass` rule on the `WireGuard` tab.
- **Ansible `NOPASSWD` & Alertmanager Routing:** Set `NOPASSWD: ALL` for the automation user (`become: yes` wraps commands in `sudo /bin/sh`), enabled `send_resolved: true` in `telegram_configs`, and added a sibling `telegram-admin` route after `continue: true`.
- **Cisco DMZ ACL DHCP Fix:** Added `permit udp any any eq 67` and `permit icmp ... host 10.10.10.1` at the top of `DMZ_IN` so `0.0.0.0` DHCP Discover packets pass.

---

## Verification Gallery
- All 29 step-by-step screenshots are available in [`screenshots/`](screenshots/) and sanitized configs in [`configs/`](configs/).
