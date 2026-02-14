"""
Full-Cycle Client Simulation
Demonstrates a customer using the reCAPTCHA Solving API to solve captchas
and use the returned tokens to interact with the target site.
"""

import time
import json
import logging
import argparse

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

API_BASE_URL = "http://localhost:8000"
TARGET_URL = "https://cd.captchaaiplus.com/recaptcha-v3-2.php"


class APIClient:
    """Client wrapper for the reCAPTCHA Solving API."""

    def __init__(self, base_url: str = API_BASE_URL):
        self.base_url = base_url
        self.session = requests.Session()

    def submit_task(
        self,
        url: str = TARGET_URL,
        sitekey: str = None,
        action: str = "submit",
        proxy: str = None,
        headless: bool = True,
    ) -> str:
        """Submit a new solving task and return the taskId."""
        payload = {
            "url": url,
            "action": action,
            "headless": headless,
        }
        if sitekey:
            payload["sitekey"] = sitekey
        if proxy:
            payload["proxy"] = proxy

        response = self.session.post(f"{self.base_url}/recaptcha/in", json=payload)
        response.raise_for_status()
        data = response.json()
        logger.info(f"Task submitted: {data['taskId']}")
        return data["taskId"]

    def get_result(self, task_id: str) -> dict:
        """Poll for task result."""
        response = self.session.post(
            f"{self.base_url}/recaptcha/res",
            json={"taskId": task_id},
        )
        response.raise_for_status()
        return response.json()

    def wait_for_result(self, task_id: str, timeout: int = 120, poll_interval: int = 5) -> dict:
        """Poll until the task is complete or timeout."""
        start = time.time()
        while time.time() - start < timeout:
            result = self.get_result(task_id)
            status = result["status"]

            if status == "ready":
                logger.info(f"Task {task_id} completed successfully!")
                return result
            elif status == "error":
                logger.error(f"Task {task_id} failed: {result.get('error')}")
                return result

            logger.info(f"Task {task_id} status: {status}. Polling again in {poll_interval}s...")
            time.sleep(poll_interval)

        logger.error(f"Task {task_id} timed out after {timeout}s")
        return {"status": "timeout", "taskId": task_id}

    def health_check(self) -> dict:
        """Check API server health."""
        response = self.session.get(f"{self.base_url}/health")
        response.raise_for_status()
        return response.json()


def simulate_full_cycle(num_tasks: int = 3, headless: bool = True):
    """
    Simulate a customer's full workflow:
    1. Check API health
    2. Submit solving task(s)
    3. Poll for results
    4. Use the returned token to validate on the target site
    """
    client = APIClient()

    # Step 1: Health check
    print("=" * 60)
    print("reCAPTCHA Solving API — Full Cycle Simulation")
    print("=" * 60)

    try:
        health = client.health_check()
        print(f"\n[1] API Health: {json.dumps(health, indent=2)}")
    except requests.ConnectionError:
        print("\n[!] ERROR: API server is not running!")
        print("    Start it with: python task2_api/server.py")
        return

    results = []

    for i in range(1, num_tasks + 1):
        print(f"\n{'─'*40}")
        print(f"[2.{i}] Submitting Task {i}/{num_tasks}")
        print(f"{'─'*40}")

        # Step 2: Submit task
        task_id = client.submit_task(
            url=TARGET_URL,
            action="submit",
            headless=headless,
        )
        print(f"  TaskID: {task_id}")

        # Step 3: Wait for result
        print(f"\n[3.{i}] Waiting for result...")
        result = client.wait_for_result(task_id, timeout=120, poll_interval=5)

        if result["status"] == "ready":
            print(f"  ✓ Score:  {result.get('score')}")
            print(f"  ✓ Token:  {result.get('token', 'N/A')[:60]}...")
            print(f"  ✓ Text:   {result.get('success_text', 'N/A')[:80]}")

            # Step 4: Use the token (simulate submitting to the real site)
            print(f"\n[4.{i}] Using token for site validation...")
            if result.get("token"):
                try:
                    validation_response = requests.post(
                        TARGET_URL,
                        data={"g-recaptcha-response": result["token"]},
                        timeout=15,
                    )
                    print(f"  Validation response: {validation_response.status_code}")
                except Exception as e:
                    print(f"  Validation attempt: {e}")

        else:
            print(f"  ✗ Task failed: {result.get('error', 'Unknown error')}")

        results.append(result)
        time.sleep(2)

    # Summary
    print(f"\n{'='*60}")
    print("SIMULATION SUMMARY")
    print(f"{'='*60}")
    successful = [r for r in results if r.get("status") == "ready"]
    print(f"Tasks submitted: {num_tasks}")
    print(f"Successful:      {len(successful)}")
    print(f"Failed:          {num_tasks - len(successful)}")
    if successful:
        scores = [r["score"] for r in successful if r.get("score")]
        if scores:
            print(f"Average score:   {sum(scores)/len(scores):.3f}")
    print(f"{'='*60}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Full-cycle API client simulation")
    parser.add_argument("--tasks", type=int, default=3, help="Number of tasks to submit (default: 3)")
    parser.add_argument("--headless", action="store_true", default=True, help="Run solver in headless mode")
    parser.add_argument("--no-headless", action="store_true", help="Run solver with visible browser")
    args = parser.parse_args()

    headless = not args.no_headless
    simulate_full_cycle(num_tasks=args.tasks, headless=headless)
