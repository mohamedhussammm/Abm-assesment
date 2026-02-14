# Task 1 — Q&A Answers

## Q1: How do you improve or lower the reCAPTCHA v3 score? Mention the parameters.

reCAPTCHA v3 assigns a score from 0.0 (bot) to 1.0 (human) based on behavioral analysis. The following parameters influence the score:

### Parameters That IMPROVE the Score (→ closer to 1.0)

| # | Parameter | Explanation |
|---|-----------|-------------|
| 1 | **Browser Fingerprint Consistency** | Use a real browser (not headless phantoms). `undetected-chromedriver` patches `navigator.webdriver` and other automation flags. Consistent WebGL, Canvas, and AudioContext fingerprints signal a real machine. |
| 2 | **Human-Like Mouse Movements** | Natural, non-linear mouse trajectories with random pauses. Sudden teleportation or no mouse activity lowers the score. Bezier curves with jitter simulate realistic motion. |
| 3 | **Natural Scrolling Patterns** | Varying scroll speeds, occasional reverse scrolls, and pauses simulate reading behavior. Instant scroll-to-bottom is flagged. |
| 4 | **Realistic Timing & Delays** | Time on page before interaction, typing speed variance (30–120ms per character), and random pauses between actions. Bots act instantly; humans don't. |
| 5 | **IP Reputation** | Clean residential/ISP IPs score higher. Datacenter IPs and blacklisted ranges score lower. IPv4/IPv6 rotation helps avoid IP-based tracking. |
| 6 | **User-Agent & Headers** | Consistent, modern User-Agent strings matching the actual browser. Accept-Language, referer, and DNT headers should be realistic. |
| 7 | **Cookie History & Session** | Having Google cookies (NID, SID) and prior browsing history signals a real user. Fresh profiles score lower. |
| 8 | **Action Name** | Using contextually appropriate action names (e.g., `submit`, `login`) that match the page context. |
| 9 | **Page Interaction Depth** | Interacting with multiple elements (form fields, links, images) before triggering reCAPTCHA shows genuine engagement. |
| 10 | **Screen Resolution & Viewport** | Realistic, varied viewport sizes (not 800×600 or unusual dimensions). Match to common desktop/laptop resolutions. |

### Parameters That LOWER the Score (→ closer to 0.0)

| # | Parameter | Effect |
|---|-----------|--------|
| 1 | Headless mode detection | `navigator.webdriver = true`, missing plugins, zero-dimension viewport |
| 2 | Datacenter IP addresses | Known bot-hosting ranges on AWS, GCP, Azure |
| 3 | No mouse/keyboard events | Zero interaction before submission |
| 4 | Rapid repeated requests | Same IP hitting captcha endpoint at fixed intervals |
| 5 | Inconsistent fingerprints | User-Agent says Chrome/Linux but WebGL says Windows/NVIDIA |
| 6 | Missing or blocked JS APIs | Canvas, WebGL, AudioContext failing or returning uniform values |
| 7 | No referrer or direct navigation | Coming without referer header to a form page |

---

## Q2: reCAPTCHA v3 Research

### 2a. Different Types of reCAPTCHA v3

reCAPTCHA v3 itself does not have "subtypes" in the traditional sense, but it is implemented in two distinct integration variants:

| Type | Description |
|------|-------------|
| **Score-Based (Standard)** | The default v3 implementation. Returns a score (0.0–1.0) with every `grecaptcha.execute()` call. The site owner decides the threshold and action. No user-facing challenge is ever shown. |
| **Enterprise (reCAPTCHA Enterprise)** | Google's paid, advanced version. Offers the same invisible scoring PLUS additional features: reason codes for low scores, password breach detection, account defender integration, fine-grained analytics, and multi-factor risk assessment with WAF integration. |

**Additionally, v3 can be implemented in two architectural patterns:**

| Pattern | Description |
|---------|-------------|
| **Action-Based** | `grecaptcha.execute(siteKey, {action: 'login'})` — tied to a specific user action. The action label is sent to Google for contextual scoring and appears in the admin console. Best practice: one action per meaningful user interaction. |
| **Page-Load Based** | `grecaptcha.execute(siteKey, {action: 'homepage'})` — triggered on page load to score passive visitors. Used to detect bots that scrape without interacting. |

### 2b. Parameter-Issue-Solution Report

#### Standard reCAPTCHA v3 (Score-Based)

| Parameter | Issue | Solution |
|-----------|-------|----------|
| `score` (0.0–1.0) | Low scores block legitimate automation | Use `undetected-chromedriver`, simulate realistic behavior, use clean IPs |
| `action` | Mismatched action name between frontend execute and backend verify causes token rejection | Ensure the action name in `grecaptcha.execute()` matches the `action` field validated in the server-side `siteverify` call |
| `sitekey` | Public key embedded in HTML; wrong key = invalid request | Extract sitekey from page source dynamically (regex or DOM parse) |
| `hostname` | Token is domain-locked; using it on a different domain fails | Generate token on the same domain it will be verified on |
| `timeout` | Tokens expire after 2 minutes | Use tokens immediately after generation; implement retry logic |
| `challenge_ts` | Timestamp mismatch between generation and verification | Ensure server clocks are synced; submit within the expiration window |

#### reCAPTCHA Enterprise

| Parameter | Issue | Solution |
|-----------|-------|----------|
| `riskAnalysis.reasons` | Enterprise returns detailed reason codes (e.g., `AUTOMATION`, `TOO_MUCH_TRAFFIC`) | Analyze reason codes to adapt automation strategy per-failure type |
| `accountDefenderAssessment` | Tracks user accounts across sessions | Rotate browser profiles and clear storage between sessions |
| `tokenProperties.valid` | Token validity is stricter in Enterprise | Implement faster solve-and-submit pipeline; reduce latency |
| `WAF integration` | Cloudflare/Akamai may perform additional checks | Also bypass WAF fingerprinting (TLS JA3, HTTP/2 AEAD settings) |
| `passwordLeakVerification` | Enterprise can flag known-breached credentials | Not relevant for automation; only for login protection |

### 2c. Two Ways to Inject Tokens

#### Method 1: Callback-Based Injection
```javascript
// The reCAPTCHA widget is configured with a callback function
// When solved, it calls the callback with the token
grecaptcha.execute('SITE_KEY', {action: 'submit'}).then(function(token) {
    // Inject into hidden form field
    document.getElementById('g-recaptcha-response').value = token;
    // Or call the site's callback directly
    onCaptchaSuccess(token);
});
```
**How it works**: Intercept or override the page's JavaScript callback function. When reCAPTCHA generates a token, the callback fires and you capture the token programmatically. You can also define a custom callback via the `data-callback` attribute on the reCAPTCHA div and handle the token in your own function.

#### Method 2: Direct Form Field Injection
```javascript
// Directly set the hidden textarea value used by the form
document.getElementById('g-recaptcha-response').value = 'SOLVED_TOKEN_HERE';

// Or for v3 with named fields:
document.querySelector('[name="g-recaptcha-response"]').value = 'SOLVED_TOKEN_HERE';

// Then submit the form
document.querySelector('form').submit();
```
**How it works**: reCAPTCHA stores its token in a hidden `<textarea>` element with `id="g-recaptcha-response"`. By directly setting this field's value to a valid token (obtained externally from a solving service or another session), you bypass the need for the browser to solve the captcha itself. The form submits with the injected token, and the server-side `siteverify` call validates it.

**Key Difference**: 
- **Callback injection** works within the reCAPTCHA SDK flow — you execute `grecaptcha.execute()` in the browser and capture the resulting token.
- **Form field injection** bypasses the SDK entirely — you obtain a token externally and paste it into the DOM before form submission.
