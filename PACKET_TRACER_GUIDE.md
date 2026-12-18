# Cisco Packet Tracer Topology & Command Guide (`SmartBuilding-Topology.pkt`)

This guide explains how to open, test, and understand every Cisco IOS configuration command inside **`SmartBuilding-Topology.pkt`**, along with a **Cisco IOS vs. Linux (Ubuntu / FRRouting)** comparison for real-world network engineering interviews.

---

## 1. How to Open & Test `SmartBuilding-Topology.pkt`
1. Open **`SmartBuilding-Topology.pkt`** in **Cisco Packet Tracer** (v8.x recommended).
2. Click **Fast Forward Time (`Alt + D`)** twice so Spanning Tree (STP), OSPF, and BGP converge (all link triangles turn green).
3. Run the following verification tests from each zone:
   - **Floor 1 — DMZ Guest (`Guest-PC1` / `guest-Laptop1` via `Guest-WiFi`):**
     - `ipconfig` -> Verify DHCP lease in `10.10.10.11 – 10.10.11.254` (`/23`, GW `10.10.10.1`).
     - `ping 10.10.10.1` -> **PASS** (permitted by `DMZ_IN` ICMP rule).
     - `ping 8.8.8.8` -> **PASS** (NAT Overload out `G0/0` to `ISP-ROUTER`). *(Note: `8.8.8.8` is simulated via `Loopback0` on `ISP-ROUTER`; public DNS/domains like `google.com` are not simulated in Packet Tracer).*
     - `ping 10.10.30.11` -> **BLOCKED (`Destination host unreachable`)** by `DMZ_IN` ACL.
   - **Floor 2 — Office (`Office-PC1` / `Office-Laptop1` via `Corp-WiFi`):**
     - Desktop -> **Web Browser** -> `http://10.10.30.11` -> **PASS** (HTTP Port 80 allowed by `OFFICE_IN`).
     - Command Prompt -> `ping 8.8.8.8` -> **PASS**.
     - Command Prompt -> `ping 10.10.30.11` or `ping 10.10.99.10` -> **BLOCKED** by `OFFICE_IN` ACL (ICMP/SSH denied; only HTTP/HTTPS allowed to VLAN 30).
   - **Floor 4 — Admin (`Admin-PC1` `10.10.99.10/28`):**
     - `ping 10.10.20.50`, `ping 10.10.30.11`, `ping 8.8.8.8` -> **PASS (All Allowed)**.

---

## 2. Line-by-Line Cisco IOS Command Breakdown

### A. `Access-SW-Internal` (`2960-24TT` — Layer 2 Switch)
| Command | Explanation |
| :--- | :--- |
| `vlan 20` / `name OFFICE` | Creates VLAN 20 and labels it `OFFICE` (repeated for `30` & `99`). |
| `interface fa0/1` -> `switchport mode access` -> `switchport access vlan 20` | Assigns host ports as Access Ports belonging to a single VLAN (`Fa0/1–2` -> VLAN 20, `Fa0/3–4` -> VLAN 30, `Fa0/5` -> VLAN 99). |
| `interface g0/1` -> `switchport mode trunk` | Configures the uplink to `Core-L3Switch` as an 802.1Q Trunk carrying multiple VLANs over one link. |

### B. `Core-L3Switch` (`3650-24PS` — Multilayer Switch)
| Command | Explanation |
| :--- | :--- |
| `ip routing` | Enables Layer 3 routing between SVIs (`VLAN 20 <-> 30 <-> 99`). |
| `interface g1/0/1` -> `no switchport` -> `ip address 10.0.0.2 255.255.255.252` | Converts a switch port into a routed Layer 3 port for the `/30` Transit Link to `Edge-Firewall`. |
| `interface g1/0/2` -> `switchport trunk encapsulation dot1q` -> `switchport mode trunk` | Sets IEEE 802.1Q trunking down to `Access-SW-Internal`. |
| `interface vlan 20` (`30`, `99`) -> `ip address ...` | Creates Switch Virtual Interfaces (SVIs) acting as Default Gateways (`10.10.20.1`, `10.10.30.1`, `10.10.99.1`). |
| `router ospf 1` -> `router-id 10.0.0.2` | Starts OSPF process `1` with Router ID `10.0.0.2`. |
| `passive-interface default` + `no passive-interface g1/0/1` | Suppresses OSPF Hello packets on all user/server VLANs except the Transit uplink `g1/0/1`. |
| `network ... <wildcard> area 0` | Advertises Transit (`0.0.0.3`), VLAN 20 (`0.0.0.255`), VLAN 30 (`0.0.0.255`), and VLAN 99 (`0.0.0.15`) into OSPF Area 0. |
| `ip access-list extended OFFICE_IN` | Top-down ACL applied inbound on `Vlan20`: blocks `.99` (`0.0.0.15`), permits TCP `80/443` to `.30`, denies other `.30` traffic (ICMP/SSH), and ends with `permit ip any any` for Internet access. |

### C. `Edge-Firewall` (`2911` — Perimeter Router)
| Command | Explanation |
| :--- | :--- |
| `ip dhcp excluded-address 10.10.10.1 10.10.10.10` | Reserves `.10.1–.10.10` from DHCP so the Gateway and network devices do not collide. |
| `ip dhcp pool DMZ-GUEST` -> `network 10.10.10.0 255.255.254.0` | Distributes `/23` IPs (up to 500 guests), Gateway (`10.10.10.1`), and DNS (`8.8.8.8`). |
| `ip nat outside` (`g0/0`) / `ip nat inside` (`g0/1`, `g0/2`) | Marks WAN as Outside and internal/DMZ interfaces as Inside for NAT translation. |
| `access-list 10 permit 10.0.0.0 0.255.255.255` + `ip nat inside source list 10 interface g0/0 overload` | Enables PAT (NAT Overload) so all `10.x.x.x` hosts share `203.0.113.2` to reach the Internet. |
| `router ospf 1` -> `default-information originate` | Peers OSPF Area 0 with `Core-L3Switch` and injects the default route (`0.0.0.0/0`). |
| `router bgp 65001` -> `neighbor 203.0.113.1 remote-as 65000` | Establishes eBGP peering with `ISP-ROUTER` (`AS 65000`). |
| `ip route 0.0.0.0 0.0.0.0 203.0.113.1` | Static default route pointing to `ISP-ROUTER`. |
| `ip access-list extended DMZ_IN` (on `g0/2 in`) | `1 permit udp any any eq 67` allows DHCP Discover (`0.0.0.0`); `5 permit icmp ... host 10.10.10.1` allows Gateway ping; `deny ip ... 10.0.0.0/8` blocks all internal building VLANs; `permit ip ... any` allows Internet. |

### D. `ISP-ROUTER` (`2911` — Simulated ISP)
| Command | Explanation |
| :--- | :--- |
| `interface Loopback0` -> `ip address 8.8.8.8 255.255.255.255` | Simulates a reachable public Internet IP (`8.8.8.8`). |
| `router bgp 65000` -> `neighbor 203.0.113.2 remote-as 65001` -> `network 8.8.8.8 mask 255.255.255.255` | Peers eBGP with `Edge-Firewall` and advertises `8.8.8.8/32`. |

---

## 3. Cisco IOS vs. Linux (Ubuntu / FRRouting) Command Comparison

| Task | Cisco IOS (Packet Tracer / Hardware) | Linux VM Lab (Ubuntu 24.04 + FRRouting) |
| :--- | :--- | :--- |
| **Assign Interface IP** | `interface g0/1` -> `ip address 10.0.0.1 255.255.255.252` | `/etc/netplan/*.yaml` (`addresses: [10.0.0.2/30]`) -> `netplan apply` |
| **Enable L3 Routing** | `ip routing` | `sysctl -w net.ipv4.ip_forward=1` |
| **OSPF Area 0** | `router ospf 1` -> `network 10.0.0.0 0.0.0.3 area 0` (Wildcard) | `vtysh`: `router ospf` -> `network 10.0.0.0/30 area 0` (CIDR) |
| **Passive Interface** | `passive-interface default` / `no passive-interface g1/0/1` | `interface ens34` -> `ip ospf passive` |
| **eBGP Peering** | `router bgp 65001` -> `neighbor ... remote-as 65000` | `vtysh`: `router bgp 65002` -> `no bgp ebgp-requires-policy` |
| **East-West Firewall** | `ip access-list extended OFFICE_IN` -> `ip access-group ... in` | `iptables -A FORWARD ... -j ACCEPT / DROP` |
| **Verify Neighbor / Route** | `show ip ospf neighbor`, `show ip bgp summary`, `show ip route` | `vtysh -c "show ip ospf neighbor"`, `ip route` |
