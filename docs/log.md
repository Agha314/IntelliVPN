# IntelliVPN Log
14-10-2026: Server VM (vm-server) were created. Ubunto Server 26.04 LTS,1 CPU, 1 GB RAM, 10 GB disk, bridged adapter, OpenSSH installed, system updated
Client VM: Ubunto 24.04.5 LTS,2 CPU, 2 GB RAM, 25 GB disk, bridged adapter
Client VM: Ubunto 24.04.5 LTS,2 CPU, 2 GB RAM, 25 GB disk, bridged adapter
2026-10-18: OpenVPN(UDP 1194, angristan script, Ubuntu 26.04) working. Lab network: both VMs on NAT + Internal Network 'vpnlab' (server 10.10.10.1, client 10.10.10.2) because Wi-Fi bridging lost DHCP. Need client-side fix: pull-filter ignore redirect-gateway + redirect-gateway local def1
