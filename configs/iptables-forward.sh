#!/bin/bash
# East-West Firewall on Core-Router (FORWARD chain only)
sudo iptables -F FORWARD
sudo iptables -A FORWARD -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
sudo iptables -A FORWARD -s 10.10.99.0/28 -j ACCEPT
sudo iptables -A FORWARD -s 10.200.0.0/24 -j ACCEPT
sudo iptables -A FORWARD -s 10.10.20.0/24 -d 10.10.30.0/24 -p tcp -m multiport --dports 80,443 -j ACCEPT
sudo iptables -A FORWARD -s 10.10.30.0/24 -d 10.10.99.10 -p tcp --dport 514 -j ACCEPT
sudo iptables -A FORWARD -s 10.10.20.0/24 -o ens33 -j ACCEPT
sudo iptables -A FORWARD -s 10.10.30.0/24 -o ens33 -j ACCEPT
sudo iptables -A FORWARD -j DROP
