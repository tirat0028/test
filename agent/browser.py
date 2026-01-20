import asyncio
import sys

# Windows asyncio fix for Playwright/Subprocesses
if sys.platform == "win32":
    # Set the event loop policy to WindowsProactorEventLoopPolicy
    # This is required for Playwright to work correctly on Windows with asyncio
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except AttributeError:
        # Fallback or already set
        pass

import base64
import time
import io
from typing import Dict, Any, List, Optional
from playwright.sync_api import sync_playwright, Page, BrowserContext, Browser
from PIL import Image

class BrowserManager:
    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    def start(self):
        """Starts the browser session."""
        if self.page:
            return

        self.playwright = sync_playwright().start()
        # Launch headless=False so user can see
        self.browser = self.playwright.chromium.launch(headless=False, args=["--start-maximized"])
        
        # Setup context with US locale
        self.context = self.browser.new_context(
            viewport={"width": 1280, "height": 720}, # Standard size
            locale="en-US",
            timezone_id="America/New_York",
            geolocation={"latitude": 40.7128, "longitude": -74.0060}, # New York
            permissions=["geolocation"]
        )
        
        self.page = self.context.new_page()
        # Prevent detection slightly
        self.page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        # Auto-close/accept common cookie banners and popups
        self.page.add_init_script("""
            // Observer to auto-click cookie/popup buttons
            const observer = new MutationObserver((mutations) => {
                const keywords = [
                    'accept', 'agree', 'allow', 'cookie', 'consent', 'i agree', 'got it', 'accept all',
                    'yes, i agree', 'enable', 'ok', 'confirm'
                ];
                
                // Find buttons/links/divs that look like buttons
                const buttons = Array.from(document.querySelectorAll('button, a, div[role="button"], input[type="button"], input[type="submit"]'));
                
                for (const btn of buttons) {
                    const text = (btn.innerText || btn.value || '').toLowerCase();
                    const isVisible = btn.offsetWidth > 0 && btn.offsetHeight > 0;
                    
                    if (isVisible && keywords.some(kw => text.includes(kw))) {
                        // Context check: is it inside a likely banner?
                        const parent = btn.closest('div, section, footer, aside, dialog');
                        if (parent) {
                            const parentText = (parent.innerText || '').toLowerCase();
                            // Check for cookie/privacy/modal context
                            if (parentText.includes('cookie') || parentText.includes('privacy') || parentText.includes('policy') || parentText.includes('use your location')) {
                                console.log('Auto-clicking cookie/consent button:', text);
                                btn.click();
                            }
                        }
                    }
                }
                
                // Also try to close standard modal close buttons (X)
                const closeButtons = Array.from(document.querySelectorAll('button[aria-label="Close"], button[aria-label="close"], .close-button, .close-icon'));
                for (const btn of closeButtons) {
                    if (btn.offsetWidth > 0 && btn.offsetHeight > 0) {
                         console.log('Auto-clicking close button');
                         btn.click();
                    }
                }
            });
            
            observer.observe(document.body, { childList: true, subtree: true });
        """)

    def stop(self):
        """Stops the browser session."""
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception:
            pass
        self.page = None
        self.context = None
        self.browser = None
        self.playwright = None

    def navigate(self, url: str):
        print(f"DEBUG: Navigating to {url}")
        if not url.startswith("http"):
            url = "https://" + url
        try:
            print("DEBUG: Calling page.goto...")
            # Reduced timeout to fail faster if stuck, and changed wait_until to 'commit' or 'domcontentloaded'
            # 'domcontentloaded' is faster than 'load' or 'networkidle'
            self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            print("DEBUG: page.goto done. Waiting...")
            time.sleep(1) # Reduced wait time
        except Exception as e:
            print(f"DEBUG: Navigation error: {e}")
            return f"Error navigating to {url}: {str(e)}"
        return f"Navigated to {url}"

    def get_screenshot(self) -> str:
        """Returns base64 encoded screenshot, resized to save tokens."""
        try:
            # Playwright python uses 'type' instead of 'format' and defaults to png.
            # We want jpeg for size.
            screenshot_bytes = self.page.screenshot(type="jpeg", quality=50)
            image = Image.open(io.BytesIO(screenshot_bytes))
            # Resize max dimension to 1024 to save tokens while keeping readability
            image.thumbnail((1024, 1024))
            buffered = io.BytesIO()
            image.save(buffered, format="JPEG")
            return base64.b64encode(buffered.getvalue()).decode('utf-8')
        except Exception as e:
            print(f"Screenshot error: {e}")
            return ""

    def get_interactive_tree(self) -> str:
        """
        Injects JS to find interactive elements, assigns them IDs, 
        and returns a simplified text representation.
        """
        js_script = """
        () => {
            let idCounter = 1;
            const elements = [];
            
            function isVisible(elem) {
                if (!elem) return false;
                const style = window.getComputedStyle(elem);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                const rect = elem.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0 && rect.top < window.innerHeight && rect.bottom > 0;
            }

            function isInteractive(elem) {
                const tag = elem.tagName.toLowerCase();
                const role = elem.getAttribute('role');
                const href = elem.getAttribute('href');
                const onclick = elem.getAttribute('onclick') || elem.onclick;
                
                if (['a', 'button', 'input', 'textarea', 'select', 'option'].includes(tag)) return true;
                if (role && ['button', 'link', 'menuitem', 'tab', 'checkbox', 'radio'].includes(role)) return true;
                if (elem.getAttribute('tabindex') && elem.getAttribute('tabindex') !== '-1') return true;
                if (onclick) return true;
                
                if (elem.className && typeof elem.className === 'string' && 
                    (elem.className.toLowerCase().includes('btn') || elem.className.toLowerCase().includes('button'))) return true;
                
                return false;
            }

            // Clean previous IDs
            document.querySelectorAll('[data-agent-id]').forEach(el => el.removeAttribute('data-agent-id'));

            // Traverse and mark
            const allElements = document.querySelectorAll('*');
            allElements.forEach(el => {
                if (isVisible(el) && isInteractive(el)) {
                    const agentId = idCounter++;
                    el.setAttribute('data-agent-id', agentId);
                    
                    let label = el.innerText || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.value || '';
                    label = label.replace(/\\s+/g, ' ').trim().substring(0, 50);
                    
                    if (!label && el.tagName.toLowerCase() === 'input') label = '[Input]';
                    if (!label && el.tagName.toLowerCase() === 'a') label = '[Link]';
                    
                    elements.push(`[${agentId}] <${el.tagName.toLowerCase()}> ${label}`);
                }
            });

            return elements.join('\\n');
        }
        """
        try:
            tree = self.page.evaluate(js_script)
            return tree if tree else "No interactive elements found."
        except Exception as e:
            return f"Error getting DOM: {str(e)}"

    def click_element(self, element_id: int):
        try:
            selector = f"[data-agent-id='{element_id}']"
            loc = self.page.locator(selector)
            if loc.count() > 0:
                # Force click if necessary, but try normal first
                try:
                    loc.first.click(timeout=3000)
                except:
                    loc.first.click(force=True, timeout=3000)
                time.sleep(2) # Wait for reaction
                return f"Clicked element [{element_id}]"
            return f"Element [{element_id}] not found. The page structure might have changed. Please re-examine the page."
        except Exception as e:
            return f"Error clicking element [{element_id}]: {str(e)}"

    def type_text(self, element_id: int, text: str):
        try:
            selector = f"[data-agent-id='{element_id}']"
            loc = self.page.locator(selector)
            if loc.count() > 0:
                loc.first.fill(text)
                return f"Typed '{text}' into element [{element_id}]"
            return f"Element [{element_id}] not found"
        except Exception as e:
            return f"Error typing into element [{element_id}]: {str(e)}"

    def scroll(self, direction: str):
        try:
            if direction == "down":
                self.page.evaluate("window.scrollBy(0, 500)")
            elif direction == "up":
                self.page.evaluate("window.scrollBy(0, -500)")
            elif direction == "bottom":
                self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            elif direction == "top":
                self.page.evaluate("window.scrollTo(0, 0)")
            time.sleep(1)
            return f"Scrolled {direction}"
        except Exception as e:
            return f"Error scrolling: {str(e)}"
    
    def press_key(self, key: str):
        try:
            self.page.keyboard.press(key)
            time.sleep(2)
            return f"Pressed key: {key}"
        except Exception as e:
            return f"Error pressing key: {str(e)}"

    def get_page_info(self):
        try:
            return {
                "url": self.page.url,
                "title": self.page.title()
            }
        except:
            return {"url": "unknown", "title": "unknown"}
