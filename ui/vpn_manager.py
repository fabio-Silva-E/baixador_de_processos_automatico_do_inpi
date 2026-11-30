import subprocess
import time
import os
import requests
import sys
import zipfile
import io
import random

OPENVPN_EXE = r"C:\Program Files\OpenVPN\bin\openvpn.exe"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VPN_DIR = os.path.join(BASE_DIR, "vpn")


class VPNManager:
    def __init__(self):
        self.process = None

    def current_ip(self):
        try:
            return requests.get("https://api.ipify.org", timeout=5).text
        except:
            return "Unavailable"

    def _wait_for_stable_network(self, timeout=40):
        self.log_new("⏳ Waiting for the network to stabilize...")
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                r = requests.get("https://www.google.com", timeout=5)
                if r.status_code == 200:
                    self.log_new("✅ Network stabilized")
                    return
            except:
                pass
            time.sleep(2)

        raise RuntimeError("❌ Network did not stabilize after VPN")
