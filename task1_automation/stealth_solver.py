"""
Stealth reCAPTCHA v3 Solver
Uses undetected-chromedriver with human-like behavior simulation
to achieve high scores (0.7-0.9) on reCAPTCHA v3 challenges.
"""

import os
import time
import random
import json
import re
import logging
from typing import Optional

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

TARGET_URL = "https://cd.captchaaiplus.com/recaptcha-v3-2.php"

# -------------------------------------------------------------------
# User-Agent pool — realistic desktop Chrome UAs
# -------------------------------------------------------------------
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
]

# -------------------------------------------------------------------
# Viewport configurations
# -------------------------------------------------------------------
VIEWPORTS = [
    (1920, 1080),
    (1366, 768),
    (1536, 864),
    (1440, 900),
    (1280, 720),
    (1600, 900),
]


class StealthSolver:
    """
    Stealth reCAPTCHA v3 solver that mimics human browsing behavior
    to achieve high confidence scores.
    """

    def __init__(self, proxy: Optional[str] = None, headless: bool = False):
        self.proxy = proxy
        self.headless = headless
        self.driver: Optional[uc.Chrome] = None

    @staticmethod
    def _detect_chrome_version() -> int:
        """Auto-detect installed Chrome version to prevent ChromeDriver mismatch."""
        import subprocess
        import re as _re

        # Try common Chrome locations on Windows
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]

        for path in chrome_paths:
            if os.path.exists(path):
                try:
                    result = subprocess.run(
                        [path, "--version"],
                        capture_output=True, text=True, timeout=5,
                    )
                    match = _re.search(r'(\d+)\.', result.stdout)
                    if match:
                        version = int(match.group(1))
                        logger.info(f"Detected Chrome version: {version}")
                        return version
                except Exception:
                    pass

        # Try registry on Windows
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Google\Chrome\BLBeacon")
            value, _ = winreg.QueryValueEx(key, "version")
            match = _re.search(r'(\d+)\.', value)
            if match:
                version = int(match.group(1))
                logger.info(f"Detected Chrome version from registry: {version}")
                return version
        except Exception:
            pass

        # Fallback — use 143 based on user's known version
        logger.warning("Could not detect Chrome version, defaulting to 143")
        return 143

    def _create_driver(self) -> uc.Chrome:
        """Create an undetected Chrome instance with stealth configurations."""
        options = uc.ChromeOptions()

        # Random viewport
        width, height = random.choice(VIEWPORTS)

        # Core stealth arguments
        options.add_argument(f"--window-size={width},{height}")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-infobars")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--lang=en-US,en;q=0.9")

        # Randomize timezone
        timezones = [
            "America/New_York", "America/Chicago", "America/Los_Angeles",
            "Europe/London", "Europe/Berlin", "Asia/Tokyo",
        ]
        options.add_argument(f"--timezone={random.choice(timezones)}")

        if self.headless:
            options.add_argument("--headless=new")

        # Proxy support
        if self.proxy:
            # For authenticated proxies, we use a Chrome extension approach
            if "@" in self.proxy:
                self._setup_proxy_auth(options)
            else:
                options.add_argument(f"--proxy-server={self.proxy}")

        # Detect Chrome version — pin to installed version to avoid mismatch
        chrome_version = self._detect_chrome_version()
        driver = uc.Chrome(options=options, version_main=chrome_version)

        # Apply additional stealth patches via JavaScript
        self._apply_stealth_patches(driver)

        return driver

    def _setup_proxy_auth(self, options: uc.ChromeOptions):
        """Set up authenticated proxy via Chrome extension."""
        import zipfile
        import tempfile
        import os

        # Parse proxy URL: http://user:pass@host:port
        proxy_str = self.proxy.replace("http://", "").replace("https://", "")
        if "@" in proxy_str:
            creds, host_port = proxy_str.rsplit("@", 1)
            username, password = creds.split(":", 1)
            host, port = host_port.rsplit(":", 1)
        else:
            return

        manifest_json = json.dumps({
            "version": "1.0.0",
            "manifest_version": 2,
            "name": "Chrome Proxy",
            "permissions": ["proxy", "tabs", "unlimitedStorage", "storage",
                            "<all_urls>", "webRequest", "webRequestBlocking"],
            "background": {"scripts": ["background.js"]},
        })

        background_js = f"""
        var config = {{
            mode: "fixed_servers",
            rules: {{
                singleProxy: {{
                    scheme: "http",
                    host: "{host}",
                    port: parseInt({port})
                }},
                bypassList: ["localhost"]
            }}
        }};
        chrome.proxy.settings.set({{value: config, scope: "regular"}}, function(){{}});
        function callbackFn(details) {{
            return {{
                authCredentials: {{
                    username: "{username}",
                    password: "{password}"
                }}
            }};
        }}
        chrome.webRequest.onAuthRequired.addListener(
            callbackFn,
            {{urls: ["<all_urls>"]}},
            ['blocking']
        );
        """

        tmpdir = tempfile.mkdtemp()
        ext_path = os.path.join(tmpdir, "proxy_auth.zip")
        with zipfile.ZipFile(ext_path, "w") as zp:
            zp.writestr("manifest.json", manifest_json)
            zp.writestr("background.js", background_js)

        options.add_extension(ext_path)

    def _apply_stealth_patches(self, driver: uc.Chrome):
        """Apply JS-level stealth patches to avoid bot detection."""
        stealth_js = """
        // Override navigator.webdriver
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});

        // Override chrome runtime
        window.chrome = { runtime: {} };

        // Override permissions query
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) =>
            parameters.name === 'notifications'
                ? Promise.resolve({state: Notification.permission})
                : originalQuery(parameters);

        // Override plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5],
        });

        // Override languages
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en'],
        });

        // Override platform
        Object.defineProperty(navigator, 'platform', {
            get: () => 'Win32',
        });

        // Override hardware concurrency  
        Object.defineProperty(navigator, 'hardwareConcurrency', {
            get: () => Math.floor(Math.random() * 4) + 4,
        });

        // Override device memory
        Object.defineProperty(navigator, 'deviceMemory', {
            get: () => [4, 8, 16][Math.floor(Math.random() * 3)],
        });

        // Override WebGL vendor and renderer
        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {
            if (parameter === 37445) return 'Intel Inc.';
            if (parameter === 37446) return 'Intel Iris OpenGL Engine';
            return getParameter.call(this, parameter);
        };
        """
        try:
            driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": stealth_js})
        except Exception:
            # Fallback: execute directly
            driver.execute_script(stealth_js)

    def _simulate_human_mouse(self, driver: uc.Chrome):
        """Simulate natural mouse movements across the page."""
        actions = ActionChains(driver)
        viewport_w = driver.execute_script("return window.innerWidth")
        viewport_h = driver.execute_script("return window.innerHeight")

        # Random number of mouse movements (3-7)
        num_moves = random.randint(3, 7)
        for _ in range(num_moves):
            x = random.randint(50, max(viewport_w - 50, 100))
            y = random.randint(50, max(viewport_h - 50, 100))
            # Move with slight randomness in speed
            actions.move_by_offset(
                random.randint(-30, 30),
                random.randint(-30, 30)
            )
            time.sleep(random.uniform(0.05, 0.15))

        try:
            actions.perform()
        except Exception:
            pass  # Ignore if element goes out of bounds

    def _simulate_human_scroll(self, driver: uc.Chrome):
        """Simulate natural scrolling behavior."""
        scroll_actions = random.randint(2, 5)
        for _ in range(scroll_actions):
            scroll_amount = random.randint(100, 400)
            direction = random.choice([1, -1])
            driver.execute_script(f"window.scrollBy(0, {scroll_amount * direction})")
            time.sleep(random.uniform(0.3, 0.8))

        # Scroll back to top
        driver.execute_script("window.scrollTo(0, 0)")
        time.sleep(random.uniform(0.2, 0.5))

    def _simulate_human_behavior(self, driver: uc.Chrome):
        """Full human behavior simulation on the page."""
        # Initial page load pause (humans don't act instantly)
        time.sleep(random.uniform(1.5, 3.5))

        # Mouse movements
        self._simulate_human_mouse(driver)
        time.sleep(random.uniform(0.5, 1.5))

        # Scrolling
        self._simulate_human_scroll(driver)
        time.sleep(random.uniform(0.5, 1.0))

        # Additional random mouse movement
        self._simulate_human_mouse(driver)
        time.sleep(random.uniform(0.3, 0.8))

        # Simulate focus/blur (tab switching)
        if random.random() > 0.7:
            driver.execute_script("document.dispatchEvent(new Event('visibilitychange'))")
            time.sleep(random.uniform(0.5, 1.5))

    def _interact_with_form(self, driver: uc.Chrome):
        """Interact with form fields naturally before submission."""
        try:
            # Find input fields and interact with them
            inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='text'], input[type='email'], textarea")
            for inp in inputs:
                if inp.is_displayed():
                    # Click on the field
                    inp.click()
                    time.sleep(random.uniform(0.2, 0.5))

                    # Type some text character by character
                    test_text = random.choice(["test", "hello", "John Doe", "user@email.com"])
                    for char in test_text:
                        inp.send_keys(char)
                        time.sleep(random.uniform(0.03, 0.12))

                    time.sleep(random.uniform(0.3, 0.7))
        except Exception as e:
            logger.debug(f"Form interaction skipped: {e}")

    def solve(self) -> dict:
        """
        Execute one full solve cycle:
        1. Open page with stealth browser
        2. Simulate human behavior
        3. Submit form / trigger reCAPTCHA
        4. Extract score and token

        Returns:
            dict with keys: score, token, success_text, success (bool), error
        """
        result = {
            "score": None,
            "token": None,
            "success_text": None,
            "success": False,
            "error": None,
        }

        try:
            self.driver = self._create_driver()
            driver = self.driver

            # Navigate to the target page
            logger.info(f"Navigating to {TARGET_URL}")
            driver.get(TARGET_URL)

            # Wait for page to fully load
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            time.sleep(random.uniform(1.0, 2.0))

            # Simulate human behavior
            logger.info("Simulating human behavior...")
            self._simulate_human_behavior(driver)

            # Interact with form fields
            self._interact_with_form(driver)

            # Wait a bit more before triggering reCAPTCHA
            time.sleep(random.uniform(1.0, 2.5))

            # Try to find and click the submit button
            submit_btn = None
            selectors = [
                "button[type='submit']",
                "input[type='submit']",
                "#submit",
                ".submit-btn",
                "button",
            ]
            for sel in selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, sel)
                    for el in elements:
                        if el.is_displayed():
                            submit_btn = el
                            break
                    if submit_btn:
                        break
                except Exception:
                    continue

            if submit_btn:
                # Move to button with human-like motion
                actions = ActionChains(driver)
                actions.move_to_element(submit_btn).pause(random.uniform(0.2, 0.5)).click().perform()
                logger.info("Clicked submit button")
            else:
                # Execute reCAPTCHA via JavaScript as fallback
                logger.info("No submit button found, executing reCAPTCHA via JS")
                driver.execute_script("""
                    if (typeof grecaptcha !== 'undefined') {
                        grecaptcha.ready(function() {
                            grecaptcha.execute().then(function(token) {
                                document.title = 'TOKEN:' + token;
                            });
                        });
                    }
                """)

            # Wait for response / page transition
            time.sleep(random.uniform(3.0, 6.0))

            # Extract results from the page
            page_source = driver.page_source
            page_text = driver.find_element(By.TAG_NAME, "body").text

            # Try multiple extraction patterns
            # Pattern 1: Score from page text
            score_match = re.search(r'(?:score|Score)[:\s]*([0-9.]+)', page_text)
            if score_match:
                result["score"] = float(score_match.group(1))

            # Pattern 2: Score from page source (hidden elements, JSON, etc.)
            if result["score"] is None:
                score_match = re.search(r'"score"\s*[:\s]*\s*([0-9.]+)', page_source)
                if score_match:
                    result["score"] = float(score_match.group(1))

            # Extract token
            # Pattern 1: From hidden input
            try:
                token_el = driver.find_element(By.CSS_SELECTOR, "[name='g-recaptcha-response'], #g-recaptcha-response, [name='token']")
                if token_el:
                    result["token"] = token_el.get_attribute("value") or token_el.text
            except Exception:
                pass

            # Pattern 2: From page text
            if not result["token"]:
                token_match = re.search(r'(?:token|Token)[:\s]*([A-Za-z0-9_-]{20,})', page_text)
                if token_match:
                    result["token"] = token_match.group(1)

            # Pattern 3: From page title (our fallback injection)
            if not result["token"]:
                title = driver.title
                if title.startswith("TOKEN:"):
                    result["token"] = title[6:]

            # Pattern 4: From page source
            if not result["token"]:
                token_match = re.search(r'g-recaptcha-response["\s>]*value=["\']?([A-Za-z0-9_-]{20,})', page_source)
                if token_match:
                    result["token"] = token_match.group(1)

            # Extract success text
            success_patterns = [
                r'(?:success|Success|Verification)[:\s!]*([^\n<]{5,100})',
                r'(?:passed|Passed|verified|Verified)[:\s!]*([^\n<]{5,100})',
            ]
            for pattern in success_patterns:
                match = re.search(pattern, page_text)
                if match:
                    result["success_text"] = match.group(0).strip()
                    break

            # If no specific success text found, grab relevant page text
            if not result["success_text"]:
                # Look for any meaningful response text
                result["success_text"] = page_text[:500].strip() if page_text else "No response text"

            result["success"] = result["score"] is not None and result["score"] >= 0.7

            logger.info(f"Score: {result['score']} | Token length: {len(result['token']) if result['token'] else 0}")

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Solve failed: {e}")

        finally:
            self._cleanup()

        return result

    def _cleanup(self):
        """Clean up the browser instance."""
        try:
            if self.driver:
                self.driver.quit()
                self.driver = None
        except Exception:
            pass


def solve_once(proxy: Optional[str] = None, headless: bool = False) -> dict:
    """Convenience function: execute a single solve and return results."""
    solver = StealthSolver(proxy=proxy, headless=headless)
    return solver.solve()


if __name__ == "__main__":
    print("=" * 60)
    print("Stealth reCAPTCHA v3 Solver — Single Test")
    print("=" * 60)
    result = solve_once(headless=False)
    print(json.dumps(result, indent=2, default=str))
