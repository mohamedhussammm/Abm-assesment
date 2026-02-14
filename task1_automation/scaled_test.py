"""
Scaled Test Runner for reCAPTCHA v3 Stealth Solving
Runs N iterations, collects scores/tokens, and generates statistics.
Supports both direct and proxied connections (IPv4/IPv6).
"""

import os
import sys
import json
import csv
import time
import argparse
import logging
from datetime import datetime
from typing import Optional
from collections import Counter

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from task1_automation.stealth_solver import StealthSolver
from task1_automation.proxy_config import ProxyManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


class ScaledTestRunner:
    """Runs scaled reCAPTCHA v3 tests with reporting and statistics."""

    def __init__(
        self,
        count: int = 250,
        proxy_mode: str = "none",
        headless: bool = True,
        delay_between: float = 5.0,
    ):
        """
        Args:
            count: Number of test iterations to run.
            proxy_mode: 'none', 'ipv4', 'ipv6', or 'mixed'.
            headless: Run browser in headless mode.
            delay_between: Seconds to wait between iterations.
        """
        self.count = count
        self.proxy_mode = proxy_mode
        self.headless = headless
        self.delay_between = delay_between
        self.results: list[dict] = []
        self.proxy_manager = ProxyManager()

        os.makedirs(RESULTS_DIR, exist_ok=True)

    def _get_proxy_for_iteration(self, iteration: int) -> Optional[str]:
        """Get the appropriate proxy for a given iteration."""
        if self.proxy_mode == "none" or not self.proxy_manager.has_proxies:
            return None
        elif self.proxy_mode == "ipv4":
            return self.proxy_manager.get_ipv4_proxy()
        elif self.proxy_mode == "ipv6":
            return self.proxy_manager.get_ipv6_proxy()
        elif self.proxy_mode == "mixed":
            # Alternate between IPv4 and IPv6
            if iteration % 2 == 0:
                return self.proxy_manager.get_ipv4_proxy() or self.proxy_manager.get_ipv6_proxy()
            else:
                return self.proxy_manager.get_ipv6_proxy() or self.proxy_manager.get_ipv4_proxy()
        return None

    def run(self) -> dict:
        """Execute the scaled test and return summary statistics."""
        logger.info(f"{'='*60}")
        logger.info(f"Starting Scaled Test: {self.count} iterations")
        logger.info(f"Proxy mode: {self.proxy_mode}")
        logger.info(f"Headless: {self.headless}")
        logger.info(f"{'='*60}")

        # Load proxies if needed
        if self.proxy_mode != "none":
            # First try loading manual proxy from .env
            self.proxy_manager.load_from_env()
            # Then try Webshare API if no manual proxy loaded
            if not self.proxy_manager.has_proxies:
                self.proxy_manager.fetch_proxies()
            if not self.proxy_manager.has_proxies:
                logger.warning("No proxies available. Running without proxies.")

        start_time = time.time()

        for i in range(1, self.count + 1):
            logger.info(f"\n--- Iteration {i}/{self.count} ---")

            proxy = self._get_proxy_for_iteration(i)
            if proxy:
                logger.info(f"Using proxy: {proxy[:30]}...")

            solver = StealthSolver(proxy=proxy, headless=self.headless)

            try:
                result = solver.solve()
                result["iteration"] = i
                result["proxy_used"] = proxy is not None
                result["proxy_type"] = self.proxy_mode if proxy else "direct"
                result["timestamp"] = datetime.now().isoformat()
                self.results.append(result)

                score_str = f"{result['score']:.1f}" if result["score"] else "N/A"
                logger.info(f"Result: Score={score_str}, Success={result['success']}")

            except Exception as e:
                logger.error(f"Iteration {i} failed: {e}")
                self.results.append({
                    "iteration": i,
                    "score": None,
                    "token": None,
                    "success_text": None,
                    "success": False,
                    "error": str(e),
                    "proxy_used": proxy is not None,
                    "proxy_type": self.proxy_mode if proxy else "direct",
                    "timestamp": datetime.now().isoformat(),
                })

            # Delay between iterations (randomized)
            if i < self.count:
                delay = self.delay_between + (time.time() % 3)
                logger.info(f"Waiting {delay:.1f}s before next iteration...")
                time.sleep(delay)

        elapsed = time.time() - start_time
        summary = self._generate_summary(elapsed)

        # Save results
        self._save_results(summary)

        return summary

    def _generate_summary(self, elapsed: float) -> dict:
        """Generate statistics from the test run."""
        scores = [r["score"] for r in self.results if r["score"] is not None]
        total = len(self.results)
        successful = len([r for r in self.results if r["success"]])
        failed = len([r for r in self.results if r.get("error")])

        # Score distribution
        score_counts = Counter()
        for s in scores:
            bucket = round(s, 1)
            score_counts[bucket] += 1

        # Key metrics
        high_scores = len([s for s in scores if s >= 0.9])
        good_scores = len([s for s in scores if 0.7 <= s <= 0.9])
        pct_09 = (high_scores / total * 100) if total > 0 else 0

        summary = {
            "total_iterations": total,
            "successful_solves": successful,
            "failed_solves": failed,
            "scores_collected": len(scores),
            "avg_score": sum(scores) / len(scores) if scores else 0,
            "min_score": min(scores) if scores else 0,
            "max_score": max(scores) if scores else 0,
            "score_distribution": dict(sorted(score_counts.items())),
            "scores_at_09": high_scores,
            "pct_scores_09": round(pct_09, 2),
            "scores_07_to_09": good_scores,
            "meets_15pct_target": pct_09 >= 15.0,
            "elapsed_seconds": round(elapsed, 2),
            "proxy_mode": self.proxy_mode,
        }

        logger.info(f"\n{'='*60}")
        logger.info("TEST SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Total iterations:     {total}")
        logger.info(f"Successful:           {successful}")
        logger.info(f"Failed:               {failed}")
        logger.info(f"Average score:        {summary['avg_score']:.3f}")
        logger.info(f"Scores at 0.9:        {high_scores} ({pct_09:.1f}%)")
        logger.info(f"Target (≥15% at 0.9): {'✓ MET' if summary['meets_15pct_target'] else '✗ NOT MET'}")
        logger.info(f"Elapsed time:         {elapsed:.0f}s")
        logger.info(f"Score distribution:   {dict(sorted(score_counts.items()))}")
        logger.info(f"{'='*60}")

        return summary

    def _save_results(self, summary: dict):
        """Save results as JSON and CSV."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Save detailed results as JSON
        json_path = os.path.join(RESULTS_DIR, f"test_results_{timestamp}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({
                "summary": summary,
                "results": self.results,
            }, f, indent=2, default=str)
        logger.info(f"Results saved to {json_path}")

        # Save as CSV
        csv_path = os.path.join(RESULTS_DIR, f"test_results_{timestamp}.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "iteration", "score", "success", "token", "success_text",
                "proxy_used", "proxy_type", "error", "timestamp",
            ])
            writer.writeheader()
            for r in self.results:
                # Truncate token for CSV readability
                row = {**r}
                if row.get("token"):
                    row["token"] = row["token"][:50] + "..."
                writer.writerow(row)
        logger.info(f"CSV saved to {csv_path}")

        # Save summary report
        report_path = os.path.join(RESULTS_DIR, f"summary_{timestamp}.txt")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("reCAPTCHA v3 Stealth Test — Summary Report\n")
            f.write(f"{'='*50}\n")
            f.write(f"Date: {datetime.now().isoformat()}\n\n")
            for key, value in summary.items():
                f.write(f"{key}: {value}\n")
        logger.info(f"Summary report saved to {report_path}")


def main():
    parser = argparse.ArgumentParser(description="Scaled reCAPTCHA v3 Stealth Test")
    parser.add_argument("--count", type=int, default=250, help="Number of test iterations (default: 250)")
    parser.add_argument("--proxy", choices=["none", "ipv4", "ipv6", "mixed"], default="none",
                        help="Proxy mode (default: none)")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    parser.add_argument("--delay", type=float, default=5.0, help="Delay between iterations in seconds (default: 5)")
    args = parser.parse_args()

    runner = ScaledTestRunner(
        count=args.count,
        proxy_mode=args.proxy,
        headless=args.headless,
        delay_between=args.delay,
    )
    summary = runner.run()

    if summary["meets_15pct_target"]:
        print("\n✓ SUCCESS: Target met — ≥15% of scores are 0.9")
    else:
        print(f"\n✗ Target not met — only {summary['pct_scores_09']}% of scores are 0.9")
        print("  Consider: adjusting timing, using different proxies, or reducing headless mode")


if __name__ == "__main__":
    main()
