import json
import os
import sys
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

try:
    from dotenv import load_dotenv
except ImportError:
    raise SystemExit(
        "Missing dependency: python-dotenv. Install with: pip install python-dotenv"
    )

load_dotenv()

EMAIL = os.getenv("METEOBOT_EMAIL")
PASSWORD = os.getenv("METEOBOT_PASSWORD")

if not EMAIL or not PASSWORD:
    raise SystemExit(
        "Missing credentials. Set METEOBOT_EMAIL and METEOBOT_PASSWORD in a .env file "
        "or environment variables."
    )

LOGIN_URL = "https://app.meteobot.com/Auth/Login"

session = requests.Session()

session.headers.update({
    "User-Agent": "Mozilla/5.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
})

resp = session.get(LOGIN_URL)

soup = BeautifulSoup(resp.text, "html.parser")
token_input = soup.find("input", {"name": "__RequestVerificationToken"})

if not token_input:
    raise Exception("CSRF token not found")

token = token_input["value"]

payload = {
    "__RequestVerificationToken": token,
    "Email": EMAIL,
    "Password": PASSWORD,
    "RememberMe": "false"
}

headers = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Origin": "https://app.meteobot.com",
    "Referer": LOGIN_URL,
}

login_resp = session.post(
    LOGIN_URL,
    data=payload,
    headers=headers,
    allow_redirects=True
)

print("Status:", login_resp.status_code)
print("Final URL:", login_resp.url)

if "Logout" in login_resp.text or login_resp.url != LOGIN_URL:
    print("Login success (likely)")
else:
    print("Login failed")

range_deltas = {
    "day": timedelta(hours=34),
    "week": timedelta(days=34),
    "month": timedelta(days=245),
    "year": timedelta(days=1033),
}

range_intervals = {
    "day": 1,
    "week": 2,
    "month": 3,
    "year": 4,
}

if len(sys.argv) != 4:
    raise SystemExit("Usage: python main.py <device_id> <data_type> <data_range>")

device_id = sys.argv[1].strip()
data_type = sys.argv[2].strip()
range_key = sys.argv[3].strip().lower()

if range_key not in range_deltas:
    allowed = ", ".join(sorted(range_deltas.keys()))
    raise SystemExit(f"Invalid range: {range_key}. Allowed: {allowed}")

end = datetime.now(timezone.utc)
start = end - range_deltas[range_key]

start_str = start.strftime("%Y%m%d%H%M%S")
end_str = end.strftime("%Y%m%d%H%M%S")

print(f"start: {start_str} ({start.strftime('%Y-%m-%d %H:%M:%S')})")
print(f"end:   {end_str} ({end.strftime('%Y-%m-%d %H:%M:%S')})")

chart_url = (
    f"https://app.meteobot.com/Monitor/Measurement/{device_id}/ChartRange"
)

chart_headers = {
    "Accept": "*/*",
    "Content-Type": "application/json; charset=utf-8",
    "Origin": "https://app.meteobot.com",
    "Referer": f"https://app.meteobot.com/Monitor/Measurement/{device_id}/Chart/{data_type}/Hour",
}

params = {
    "serial": "undefined",
    "start": start_str,
    "end": end_str,
    "interval": range_intervals[range_key],
    "sensors": data_type,
}

query = urlencode(params, safe="%")
chart_resp = session.post(f"{chart_url}?{query}", headers=chart_headers)
chart_resp.raise_for_status()

data = chart_resp.json()
values = data.get("Values", [])
print(json.dumps(values, indent=2))
