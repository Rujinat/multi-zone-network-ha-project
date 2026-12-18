from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import subprocess
import urllib.request

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "<YOUR_TELEGRAM_BOT_TOKEN>")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "<YOUR_TELEGRAM_CHAT_ID>")


def send_tg(text: str) -> None:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = json.dumps({"chat_id": CHAT_ID, "text": text}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)
    except Exception as exc:
        print("Telegram notification error:", exc)


class HealHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length))
        if payload.get("status") == "firing":
            for alert in payload.get("alerts", []):
                if alert.get("labels", {}).get("alertname") == "NginxDown":
                    res = subprocess.run(
                        ["ansible-playbook", "/home/admin01/ansible/heal-nginx.yml"],
                        cwd="/home/admin01/ansible",
                        capture_output=True,
                        text=True,
                    )
                    if res.returncode == 0:
                        send_tg("🤖 [AUTO-HEALED] Ansible restarted Nginx on Cluster successfully!")
                    else:
                        send_tg("❌ [AUTO-HEAL FAILED] Check Admin-Control logs.")
        self.send_response(200)
        self.end_headers()


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 5001), HealHandler).serve_forever()
