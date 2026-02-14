"""
Proxy Configuration for Webshare IPv4/IPv6 Proxies
Handles proxy rotation and health-checking for scaled reCAPTCHA testing.
"""

import os
import random
import requests
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

WEBSHARE_API_KEY = os.getenv("WEBSHARE_API_KEY", "")
WEBSHARE_API_URL = "https://proxy.webshare.io/api/v2/proxy/list/"


class ProxyManager:
    """Manages proxy rotation for IPv4 and IPv6 proxies via Webshare."""

    def __init__(self, api_key: str = WEBSHARE_API_KEY):
        self.api_key = api_key
        self.ipv4_proxies: list[dict] = []
        self.ipv6_proxies: list[dict] = []
        self._current_index_v4 = 0
        self._current_index_v6 = 0

    def fetch_proxies(self) -> None:
        """Fetch proxy list from Webshare API."""
        if not self.api_key:
            print("[!] No Webshare API key set. Using direct connection.")
            return

        headers = {"Authorization": f"Token {self.api_key}"}
        try:
            response = requests.get(
                WEBSHARE_API_URL,
                headers=headers,
                params={"mode": "direct", "page": 1, "page_size": 100},
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()

            for proxy in data.get("results", []):
                proxy_entry = {
                    "host": proxy["proxy_address"],
                    "port": proxy["port"],
                    "username": proxy.get("username", ""),
                    "password": proxy.get("password", ""),
                }
                # Classify by IP version
                if ":" in proxy["proxy_address"]:
                    self.ipv6_proxies.append(proxy_entry)
                else:
                    self.ipv4_proxies.append(proxy_entry)

            print(f"[+] Loaded {len(self.ipv4_proxies)} IPv4 and {len(self.ipv6_proxies)} IPv6 proxies")

        except requests.RequestException as e:
            print(f"[!] Failed to fetch proxies: {e}")

    def _format_proxy_url(self, proxy: dict) -> str:
        """Format proxy dict to URL string for Selenium."""
        if proxy["username"] and proxy["password"]:
            return f"http://{proxy['username']}:{proxy['password']}@{proxy['host']}:{proxy['port']}"
        return f"http://{proxy['host']}:{proxy['port']}"

    def get_ipv4_proxy(self) -> Optional[str]:
        """Get next IPv4 proxy in rotation."""
        if not self.ipv4_proxies:
            return None
        proxy = self.ipv4_proxies[self._current_index_v4 % len(self.ipv4_proxies)]
        self._current_index_v4 += 1
        return self._format_proxy_url(proxy)

    def get_ipv6_proxy(self) -> Optional[str]:
        """Get next IPv6 proxy in rotation."""
        if not self.ipv6_proxies:
            return None
        proxy = self.ipv6_proxies[self._current_index_v6 % len(self.ipv6_proxies)]
        self._current_index_v6 += 1
        return self._format_proxy_url(proxy)

    def get_random_proxy(self, ip_version: str = "any") -> Optional[str]:
        """Get a random proxy. ip_version: 'ipv4', 'ipv6', or 'any'."""
        pool = []
        if ip_version in ("ipv4", "any"):
            pool.extend(self.ipv4_proxies)
        if ip_version in ("ipv6", "any"):
            pool.extend(self.ipv6_proxies)
        if not pool:
            return None
        return self._format_proxy_url(random.choice(pool))

    def add_manual_proxy(self, host: str, port: int, username: str = "", password: str = "", ip_version: str = "ipv4"):
        """Manually add a proxy without using the API."""
        proxy_entry = {
            "host": host,
            "port": port,
            "username": username,
            "password": password,
        }
        if ip_version == "ipv6":
            self.ipv6_proxies.append(proxy_entry)
        else:
            self.ipv4_proxies.append(proxy_entry)

    def load_from_env(self) -> None:
        """Load proxy from .env environment variables (PROXY_HOST, PROXY_PORT, PROXY_USER, PROXY_PASS)."""
        host = os.getenv("PROXY_HOST", "")
        port = os.getenv("PROXY_PORT", "")
        user = os.getenv("PROXY_USER", "")
        passwd = os.getenv("PROXY_PASS", "")

        if host and port:
            self.add_manual_proxy(
                host=host,
                port=int(port),
                username=user,
                password=passwd,
                ip_version="ipv6" if ":" in host else "ipv4",
            )
            print(f"[+] Loaded proxy from .env: {host}:{port}")
        else:
            print("[!] No manual proxy found in .env (PROXY_HOST/PROXY_PORT not set)")

    @property
    def total_proxies(self) -> int:
        return len(self.ipv4_proxies) + len(self.ipv6_proxies)

    @property
    def has_proxies(self) -> bool:
        return self.total_proxies > 0

    def get_default_proxy(self) -> Optional[str]:
        """Get any available proxy (prefer IPv4, fallback to IPv6)."""
        return self.get_ipv4_proxy() or self.get_ipv6_proxy()


if __name__ == "__main__":
    manager = ProxyManager()

    # First try loading from .env
    manager.load_from_env()

    # Then try Webshare API
    if not manager.has_proxies:
        manager.fetch_proxies()

    print(f"Total proxies available: {manager.total_proxies}")
    if manager.has_proxies:
        print(f"Sample proxy: {manager.get_default_proxy()}")
