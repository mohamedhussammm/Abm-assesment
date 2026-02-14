# Python Developer Assessment — Automation & Crawling

A professional assessment project demonstrating Python automation, API development, DOM scraping, and system architecture design skills.

---

## 📁 Project Structure

```
├── task1_automation/            # Task 1: Stealth reCAPTCHA v3 Automation
│   ├── stealth_solver.py        # Core solver with undetected-chromedriver
│   ├── scaled_test.py           # 250-iteration test runner with reporting
│   ├── proxy_config.py          # Webshare IPv4/IPv6 proxy manager
│   └── results/                 # Test output (JSON, CSV, reports)
│
├── task1_qa/                    # Task 1: Q&A Answers
│   └── Task1QA.md               # Score parameters, v3 types, token injection
│
├── task2_api/                   # Task 2: FastAPI Solving Service
│   ├── server.py                # API with /recaptcha/in, /recaptcha/res
│   └── client_simulation.py     # Full-cycle client demonstration
│
├── task3_scraping/              # Task 3: DOM Scraping
│   ├── dom_scraper.py           # Playwright scraper with visibility detection
│   ├── allimages.json           # Output: all images (base64)
│   ├── visible_images_only.json # Output: 9 visible images (base64)
│   └── visible_text.json        # Output: visible text instructions
│
├── task4_architecture/          # Task 4: System Design
│   ├── architecture.md          # Full architecture documentation
│   └── diagrams/
│       └── system_architecture.py  # Diagram generator
│
├── requirements.txt
├── .env.example
├── prompts_used.md
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Google Chrome (for undetected-chromedriver)
- Node.js (for Playwright browser install)

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd abm-assessment

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers (for Task 3)
playwright install chromium
```

### Environment Setup

```bash
# Copy the example env file
copy .env.example .env

# Edit .env and add your Webshare API key (for Task 1 proxy testing)
```

---

## 📋 Task Details

### Task 1: Stealth reCAPTCHA v3 Automation

**Approach:**
- Uses `undetected-chromedriver` to bypass bot detection
- Simulates human behavior: mouse movements, scrolling, typing delays, viewport variance
- Applies JS-level stealth patches (navigator.webdriver, WebGL, plugins, permissions)
- Supports proxy rotation for IPv4/IPv6 via Webshare

**Run a single test:**
```bash
python task1_automation/stealth_solver.py
```

**Run the scaled test (250 iterations):**
```bash
# Direct connection
python task1_automation/scaled_test.py --count 250

# With IPv4 proxies
python task1_automation/scaled_test.py --count 250 --proxy ipv4

# With IPv6 proxies
python task1_automation/scaled_test.py --count 250 --proxy ipv6

# Headless mode with custom delay
python task1_automation/scaled_test.py --count 250 --headless --delay 8
```

Results are saved to `task1_automation/results/` as JSON, CSV, and summary reports.

### Task 2: FastAPI Solving Service

**Run the API server:**
```bash
python task2_api/server.py
```

The API runs on `http://localhost:8000`. Endpoints:
- `POST /recaptcha/in` — Submit a solving task → returns `{taskId}`
- `POST /recaptcha/res` — Check result → returns `{status, token, score}`
- `GET /health` — Server health check
- `GET /docs` — Interactive API documentation (Swagger UI)

**Run the client simulation:**
```bash
# In a separate terminal (server must be running)
python task2_api/client_simulation.py --tasks 3
```

### Task 3: DOM Scraping

**Run the scraper:**
```bash
python task3_scraping/dom_scraper.py --url <TARGET_URL>
```

Outputs:
- `allimages.json` — All 100+ images as base64 encoded data
- `visible_images_only.json` — Only the 9 visually rendered images
- `visible_text.json` — Visible text instructions

**Visibility Detection:** The scraper evaluates CSS computed styles (`display`, `visibility`, `opacity`), bounding rectangles, `clip`/`clip-path`, overflow containers, and viewport intersections to determine what a human user would actually see on screen.

### Task 4: System Architecture

Full design documentation in `task4_architecture/architecture.md` covering:
- API Gateway with horizontal scaling
- RabbitMQ message queue for async task distribution
- Worker pool with auto-scaling and browser isolation
- PostgreSQL with replication and failover
- Monitoring: Prometheus + Grafana (health), ELK Stack (logging)
- Circuit breaker, dead letter queue, and recovery mechanisms

**Generate the diagram:**
```bash
python task4_architecture/diagrams/system_architecture.py
```

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| Browser Automation | undetected-chromedriver, Selenium |
| Stealth Patches | selenium-stealth, custom JS injections |
| API Framework | FastAPI, Uvicorn |
| DOM Scraping | Playwright (async) |
| Proxy Management | Webshare API |
| Architecture Diagrams | diagrams library, Mermaid |

---

## 📝 Notes

- **Proxy Setup:** Sign up at [webshare.io](https://www.webshare.io/) for free trial IPv4/IPv6 proxies. Add your API key to `.env`.
- **Chrome Required:** Task 1 requires Google Chrome installed locally for undetected-chromedriver.
- **Playwright Setup:** Run `playwright install chromium` before running Task 3.
- **API Docs:** When the FastAPI server is running, visit `http://localhost:8000/docs` for interactive Swagger documentation.
