"""
DOM Scraping Assessment
Target: BLS Spain CAPTCHA page with 100+ images (most hidden, 9 visible).

Scrapes:
- All images → base64 → allimages.json
- Visible-only images (9) → base64 → visible_images_only.json
- Visible text instructions → visible_text.json

Uses Playwright for full DOM rendering and visibility detection.
"""

import os
import sys
import json
import base64
import logging
import asyncio
import argparse
from typing import Optional
from urllib.parse import urljoin

from playwright.async_api import async_playwright, Page, ElementHandle

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except ImportError:
    pass

TARGET_URL = os.getenv(
    "TASK3_TARGET_URL",
    "https://egypt.blsspainglobal.com/Global/CaptchaPublic/GenerateCaptcha?data=4CDiA9odF2%2b%2bsWCkAU8htqZkgDyUa5SR6waINtJfg1ThGb6rPIIpxNjefP9UkAaSp%2fGsNNuJJi5Zt1nbVACkDRusgqfb418%2bScFkcoa1F0I%3d",
)

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


async def is_element_visible(page: Page, element: ElementHandle) -> bool:
    """
    Check if an element is truly visible to a human user.
    Evaluates CSS computed styles, bounding rect, and DOM hierarchy.
    This is the key differentiator for filtering the 9 visible images out of 100+.
    """
    try:
        is_visible = await element.evaluate("""
            (el) => {
                if (!el || !el.ownerDocument) return false;

                // Walk up the DOM tree checking visibility
                let current = el;
                while (current && current !== document.documentElement) {
                    const style = window.getComputedStyle(current);

                    // Check display
                    if (style.display === 'none') return false;

                    // Check visibility
                    if (style.visibility === 'hidden' || style.visibility === 'collapse') return false;

                    // Check opacity (fully transparent = hidden)
                    if (parseFloat(style.opacity) === 0) return false;

                    const rect = current.getBoundingClientRect();

                    // Zero-size elements are hidden
                    if (rect.width === 0 && rect.height === 0) return false;

                    // Check for clip/clip-path hiding
                    if (style.clip === 'rect(0px, 0px, 0px, 0px)') return false;
                    if (style.clipPath === 'inset(100%)') return false;

                    // Check for off-screen positioning (negative or beyond viewport)
                    if (rect.right < 0 || rect.bottom < 0) return false;
                    if (rect.left > window.innerWidth * 2 || rect.top > window.innerHeight * 5) return false;

                    // Check overflow hidden on parent clipping children
                    if (current !== el && (style.overflow === 'hidden' || style.overflow === 'clip')) {
                        const parentRect = current.getBoundingClientRect();
                        const childRect = el.getBoundingClientRect();
                        if (childRect.right <= parentRect.left ||
                            childRect.bottom <= parentRect.top ||
                            childRect.left >= parentRect.right ||
                            childRect.top >= parentRect.bottom) {
                            return false;
                        }
                    }

                    // Check max-height: 0 or max-width: 0
                    if (style.maxHeight === '0px' || style.maxWidth === '0px') return false;

                    // Check transform that might hide (scale(0), translateX(-9999px), etc.)
                    if (style.transform) {
                        if (style.transform.includes('scale(0') ||
                            style.transform.match(/translate[XY]?\(-\d{4,}/)) {
                            return false;
                        }
                    }

                    current = current.parentElement;
                }

                // Final check: element must have non-zero visible area
                const rect = el.getBoundingClientRect();
                if (rect.width <= 1 || rect.height <= 1) return false;

                // Must be at least partially in viewport vertically
                // (allow scrollable content but not completely off-screen)
                const docHeight = document.documentElement.scrollHeight;
                if (rect.top > docHeight) return false;

                return true;
            }
        """)
        return is_visible
    except Exception:
        return False


async def get_image_as_base64(page: Page, element: ElementHandle, base_url: str) -> Optional[dict]:
    """
    Extract image source and convert to base64.
    Supports <img> tags with src, srcset, data-src, and CSS background-image.
    """
    try:
        img_info = await element.evaluate("""
            (el) => {
                let src = el.src || el.getAttribute('data-src') || el.getAttribute('data-lazy-src') || '';

                // Handle srcset (take the first URL)
                if (!src && el.srcset) {
                    src = el.srcset.split(',')[0].trim().split(' ')[0];
                }

                // Handle CSS background image on the element itself
                if (!src) {
                    const bg = window.getComputedStyle(el).backgroundImage;
                    if (bg && bg !== 'none') {
                        const match = bg.match(/url\\(['\"]?([^'\"\\)]+)['\"]?\\)/);
                        if (match) src = match[1];
                    }
                }

                const rect = el.getBoundingClientRect();
                return {
                    src: src,
                    alt: el.alt || '',
                    naturalWidth: el.naturalWidth || 0,
                    naturalHeight: el.naturalHeight || 0,
                    displayWidth: Math.round(rect.width),
                    displayHeight: Math.round(rect.height),
                    tagName: el.tagName,
                    id: el.id || '',
                    className: (typeof el.className === 'string') ? el.className : '',
                };
            }
        """)

        if not img_info.get("src"):
            return None

        src = img_info["src"]

        # Resolve relative URLs
        if src.startswith("//"):
            src = "https:" + src
        elif src.startswith("/"):
            src = urljoin(base_url, src)
        elif not src.startswith(("http://", "https://", "data:")):
            src = urljoin(base_url, src)

        # If already a data URI, extract the base64 part
        if src.startswith("data:"):
            parts = src.split(",", 1)
            base64_data = parts[1] if len(parts) > 1 else ""
            mime = parts[0].split(";")[0].replace("data:", "") if parts else "image/png"
            return {
                "src": src[:80] + "..." if len(src) > 80 else src,
                "alt": img_info.get("alt", ""),
                "naturalWidth": img_info.get("naturalWidth", 0),
                "naturalHeight": img_info.get("naturalHeight", 0),
                "displayWidth": img_info.get("displayWidth", 0),
                "displayHeight": img_info.get("displayHeight", 0),
                "base64": f"data:{mime};base64,{base64_data}",
            }

        # Download and convert to base64
        try:
            response = await page.context.request.get(src, timeout=15000)
            if response.ok:
                body = await response.body()
                b64 = base64.b64encode(body).decode("utf-8")
                content_type = response.headers.get("content-type", "image/png")
                data_uri = f"data:{content_type};base64,{b64}"

                return {
                    "src": src,
                    "alt": img_info.get("alt", ""),
                    "naturalWidth": img_info.get("naturalWidth", 0),
                    "naturalHeight": img_info.get("naturalHeight", 0),
                    "displayWidth": img_info.get("displayWidth", 0),
                    "displayHeight": img_info.get("displayHeight", 0),
                    "base64": data_uri,
                }
        except Exception as e:
            logger.debug(f"Failed to download image {src[:80]}: {e}")

        return None

    except Exception as e:
        logger.debug(f"Failed to extract image info: {e}")
        return None


async def get_all_background_images(page: Page, base_url: str) -> list[dict]:
    """
    Find all elements with CSS background-image and extract as base64.
    """
    bg_data = await page.evaluate("""
        () => {
            const results = [];
            const all = document.querySelectorAll('*');
            for (const el of all) {
                const bg = window.getComputedStyle(el).backgroundImage;
                if (bg && bg !== 'none' && bg.includes('url(')) {
                    const match = bg.match(/url\\(['\"]?([^'\"\\)]+)['\"]?\\)/);
                    if (match) {
                        const rect = el.getBoundingClientRect();
                        results.push({
                            src: match[1],
                            tagName: el.tagName,
                            id: el.id || '',
                            className: (typeof el.className === 'string') ? el.className : '',
                            width: Math.round(rect.width),
                            height: Math.round(rect.height),
                        });
                    }
                }
            }
            return results;
        }
    """)
    return bg_data


async def get_visible_text_instructions(page: Page) -> list[str]:
    """
    Extract visible text instructions from the page.
    Only retrieves text that is visually rendered and visible to a human.
    Filters out hidden text scattered across 100+ elements.
    """
    visible_texts = await page.evaluate("""
        () => {
            const results = [];
            // Check common text-bearing tags
            const textTags = ['p', 'span', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
                              'label', 'td', 'th', 'a', 'strong', 'em', 'b', 'i', 'blockquote',
                              'button', 'legend', 'figcaption', 'caption'];

            for (const tag of textTags) {
                const elements = document.querySelectorAll(tag);
                for (const el of elements) {
                    // Get direct text content only (not from nested children)
                    let text = '';
                    for (const node of el.childNodes) {
                        if (node.nodeType === Node.TEXT_NODE) {
                            text += node.textContent.trim() + ' ';
                        }
                    }
                    text = text.trim();

                    if (!text || text.length < 2) continue;

                    // Check visibility walking up the DOM tree
                    let current = el;
                    let visible = true;
                    while (current && current !== document.documentElement) {
                        const style = window.getComputedStyle(current);

                        if (style.display === 'none' ||
                            style.visibility === 'hidden' ||
                            style.visibility === 'collapse' ||
                            parseFloat(style.opacity) === 0) {
                            visible = false;
                            break;
                        }

                        const rect = current.getBoundingClientRect();
                        if (rect.width === 0 && rect.height === 0) {
                            visible = false;
                            break;
                        }

                        // Check clip hiding
                        if (style.clip === 'rect(0px, 0px, 0px, 0px)' ||
                            style.clipPath === 'inset(100%)') {
                            visible = false;
                            break;
                        }

                        // Check max-height/max-width = 0
                        if (style.maxHeight === '0px' || style.maxWidth === '0px') {
                            visible = false;
                            break;
                        }

                        // Off-screen check
                        if (rect.right < 0 || rect.bottom < 0 ||
                            rect.left > window.innerWidth * 2 ||
                            rect.top > document.documentElement.scrollHeight) {
                            visible = false;
                            break;
                        }

                        current = current.parentElement;
                    }

                    if (visible) {
                        results.push(text);
                    }
                }
            }

            // Deduplicate while preserving order
            return [...new Set(results)];
        }
    """)

    return visible_texts


async def scrape_page(url: str):
    """
    Main scraping function.
    1. All images (100+) → base64 → allimages.json
    2. Visible-only images (9) → base64 → visible_images_only.json
    3. Visible text instructions → visible_text.json
    """
    logger.info(f"Starting DOM scraping of: {url}")

    # Determine base URL for resolving relative paths
    from urllib.parse import urlparse
    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()

        # Navigate and wait for full load
        logger.info("Loading page...")
        await page.goto(url, wait_until="networkidle", timeout=60000)
        # Extra wait for lazy-loaded / dynamically injected content
        await page.wait_for_timeout(5000)

        # Scroll the page to trigger any lazy loaders
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(2000)
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(1000)

        # ─────────────────────────────────────
        # STEP 1: Scrape ALL images (100+)
        # ─────────────────────────────────────
        logger.info("Step 1: Scraping ALL images...")
        all_img_elements = await page.query_selector_all("img")
        logger.info(f"Found {len(all_img_elements)} <img> tags in DOM")

        all_images = []

        for idx, el in enumerate(all_img_elements):
            img_data = await get_image_as_base64(page, el, base_url)
            if img_data:
                img_data["index"] = idx
                img_data["source_type"] = "img_tag"
                all_images.append(img_data)
                if (idx + 1) % 20 == 0:
                    logger.info(f"  Processed {idx + 1}/{len(all_img_elements)} images...")

        # Also find elements with CSS background-image
        bg_images = await get_all_background_images(page, base_url)
        logger.info(f"Found {len(bg_images)} elements with CSS background-image")

        for idx, bg in enumerate(bg_images):
            src = bg["src"]
            if src.startswith("//"):
                src = "https:" + src
            elif src.startswith("/"):
                src = urljoin(base_url, src)
            elif not src.startswith(("http://", "https://", "data:")):
                src = urljoin(base_url, src)

            try:
                if src.startswith("data:"):
                    parts = src.split(",", 1)
                    b64 = parts[1] if len(parts) > 1 else ""
                    mime = parts[0].split(";")[0].replace("data:", "")
                    all_images.append({
                        "index": len(all_img_elements) + idx,
                        "source_type": "background_image",
                        "src": src[:80] + "...",
                        "base64": f"data:{mime};base64,{b64}",
                        "displayWidth": bg.get("width", 0),
                        "displayHeight": bg.get("height", 0),
                    })
                else:
                    response = await page.context.request.get(src, timeout=15000)
                    if response.ok:
                        body = await response.body()
                        b64 = base64.b64encode(body).decode("utf-8")
                        ct = response.headers.get("content-type", "image/png")
                        all_images.append({
                            "index": len(all_img_elements) + idx,
                            "source_type": "background_image",
                            "src": src,
                            "base64": f"data:{ct};base64,{b64}",
                            "displayWidth": bg.get("width", 0),
                            "displayHeight": bg.get("height", 0),
                        })
            except Exception as e:
                logger.debug(f"Failed to process background image: {e}")

        logger.info(f"Total images collected: {len(all_images)}")

        # Save all images
        all_images_path = os.path.join(OUTPUT_DIR, "allimages.json")
        with open(all_images_path, "w", encoding="utf-8") as f:
            json.dump(all_images, f, indent=2, ensure_ascii=False)
        logger.info(f"✓ Saved all images to {all_images_path}")

        # ─────────────────────────────────────
        # STEP 2: Scrape VISIBLE images only (9)
        # ─────────────────────────────────────
        logger.info("Step 2: Filtering visible-only images...")
        visible_images = []

        for idx, el in enumerate(all_img_elements):
            if await is_element_visible(page, el):
                img_data = await get_image_as_base64(page, el, base_url)
                if img_data:
                    img_data["index"] = idx
                    img_data["source_type"] = "visible_img"
                    visible_images.append(img_data)

        logger.info(f"Found {len(visible_images)} visible images (target: 9)")

        # Save visible images
        visible_images_path = os.path.join(OUTPUT_DIR, "visible_images_only.json")
        with open(visible_images_path, "w", encoding="utf-8") as f:
            json.dump(visible_images, f, indent=2, ensure_ascii=False)
        logger.info(f"✓ Saved visible images to {visible_images_path}")

        # ─────────────────────────────────────
        # STEP 3: Scrape visible text instructions
        # ─────────────────────────────────────
        logger.info("Step 3: Scraping visible text instructions...")
        visible_texts = await get_visible_text_instructions(page)
        logger.info(f"Found {len(visible_texts)} visible text entries")

        visible_text_path = os.path.join(OUTPUT_DIR, "visible_text.json")
        with open(visible_text_path, "w", encoding="utf-8") as f:
            json.dump({
                "url": url,
                "total_visible_texts": len(visible_texts),
                "texts": visible_texts,
            }, f, indent=2, ensure_ascii=False)
        logger.info(f"✓ Saved visible text to {visible_text_path}")

        # ─────────────────────────────────────
        # Summary
        # ─────────────────────────────────────
        print(f"\n{'='*60}")
        print("DOM SCRAPING COMPLETE")
        print(f"{'='*60}")
        print(f"All images (base64):    {len(all_images):>4} → allimages.json")
        print(f"Visible images (base64):{len(visible_images):>4} → visible_images_only.json")
        print(f"Visible texts:          {len(visible_texts):>4} → visible_text.json")
        print(f"{'='*60}")

        await browser.close()


def main():
    parser = argparse.ArgumentParser(description="DOM Scraping Assessment — BLS Spain CAPTCHA Page")
    parser.add_argument("--url", type=str, default=TARGET_URL,
                        help="Target URL to scrape")
    args = parser.parse_args()

    asyncio.run(scrape_page(args.url))


if __name__ == "__main__":
    main()
