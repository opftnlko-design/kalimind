import os
import json
import subprocess
import socket
from pathlib import Path
from typing import Dict, List, Optional

from backend.app.core.logsys import logsys

logger = logsys.get_logger("kalimind.networking")


class NetworkDiagnostics:
    def ping(self, host: str = "8.8.8.8", count: int = 4) -> dict:
        try:
            result = subprocess.run(["ping", "-c", str(count), host],
                                  capture_output=True, text=True, timeout=15)
            return {"success": result.returncode == 0, "output": result.stdout + result.stderr}
        except Exception as e:
            return {"error": str(e)}

    def dns_lookup(self, domain: str) -> dict:
        try:
            result = subprocess.run(["nslookup", domain], capture_output=True, text=True, timeout=10)
            return {"output": result.stdout + result.stderr}
        except Exception as e:
            try:
                result = subprocess.run(["dig", domain, "+short"], capture_output=True, text=True, timeout=10)
                return {"output": result.stdout + result.stderr}
            except:
                return {"error": str(e)}

    def traceroute(self, host: str = "8.8.8.8") -> dict:
        try:
            result = subprocess.run(["traceroute", "-m", "15", host],
                                  capture_output=True, text=True, timeout=30)
            return {"output": result.stdout + result.stderr}
        except Exception as e:
            return {"error": str(e)}

    def ssl_cert_info(self, host: str, port: int = 443) -> dict:
        try:
            result = subprocess.run(
                ["openssl", "s_client", "-connect", f"{host}:{port}", "-servername", host],
                input="\n", capture_output=True, text=True, timeout=10
            )
            return {"output": result.stdout + result.stderr}
        except Exception as e:
            return {"error": str(e)}

    def whois(self, domain: str) -> dict:
        try:
            result = subprocess.run(["whois", domain], capture_output=True, text=True, timeout=15)
            return {"output": result.stdout + result.stderr}
        except Exception as e:
            return {"error": str(e)}

    def port_scan(self, host: str, ports: List[int] = None) -> dict:
        if ports is None:
            ports = [22, 80, 443, 8080, 8443, 3306, 5432, 6379, 27017]
        open_ports = []
        for port in ports:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                result = sock.connect_ex((host, port))
                if result == 0:
                    try:
                        service = socket.getservbyport(port)
                    except:
                        service = "unknown"
                    open_ports.append({"port": port, "service": service, "state": "open"})
                sock.close()
            except:
                continue
        return {"host": host, "open_ports": open_ports, "total_scanned": len(ports)}

    def bandwidth_test(self) -> dict:
        try:
            result = subprocess.run(["speedtest-cli", "--json"], capture_output=True, text=True, timeout=60)
            if result.returncode == 0:
                return json.loads(result.stdout)
            result2 = subprocess.run(["curl", "-s", "https://speedtest.net"], capture_output=True, text=True, timeout=10)
            return {"download_speed": "N/A", "upload_speed": "N/A", "note": "speedtest-cli not available"}
        except Exception as e:
            return {"error": str(e)}

    def firewall_status(self) -> dict:
        try:
            ufw = subprocess.run(["ufw", "status"], capture_output=True, text=True, timeout=5)
            iptables = subprocess.run(["iptables", "-L", "-n"], capture_output=True, text=True, timeout=5)
            return {
                "ufw": ufw.stdout + ufw.stderr,
                "iptables": iptables.stdout + iptables.stderr,
            }
        except Exception as e:
            return {"error": str(e)}

    def network_interfaces(self) -> List[dict]:
        try:
            import psutil
            interfaces = []
            for name, addrs in psutil.net_if_addrs().items():
                iface = {"name": name, "addresses": []}
                for addr in addrs:
                    iface["addresses"].append({
                        "family": str(addr.family),
                        "address": addr.address,
                        "netmask": addr.netmask,
                        "broadcast": addr.broadcast,
                    })
                interfaces.append(iface)
            return interfaces
        except Exception as e:
            return [{"error": str(e)}]

    def active_connections(self) -> List[dict]:
        try:
            result = subprocess.run(["ss", "-tuln"], capture_output=True, text=True, timeout=5)
            lines = result.stdout.strip().split("\n")
            connections = []
            for line in lines[1:]:
                parts = line.split()
                if len(parts) >= 5:
                    connections.append({
                        "protocol": parts[0],
                        "state": parts[1] if len(parts) > 1 else "",
                        "address": parts[4] if len(parts) > 4 else "",
                    })
            return connections
        except Exception as e:
            return [{"error": str(e)}]


network = NetworkDiagnostics()
