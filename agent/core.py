import os
import json
import time
from typing import List, Dict, Any, Generator
from openai import OpenAI
from dotenv import load_dotenv

from .browser import BrowserManager
from .tools import TOOLS_SCHEMA

load_dotenv()

SYSTEM_PROMPT = """
You are an autonomous AI agent capable of controlling a web browser.
Your goal is to complete the user's task by navigating, clicking, typing, and reading content.

GUIDELINES:
1. You are operating a real browser. You will receive a screenshot and a text representation of interactive elements (Accessibility Tree).
2. The interactive elements are marked with IDs like [12]. Use these IDs with the 'click' and 'type' tools.
3. IDs CHANGE after every action. Never reuse IDs from previous steps. Always look at the current list.
4. If you need to search for something, navigate to 'google.com' first, then use the search bar.
5. The user is in the US. Search in English.
6. If the page is loading or empty, wait or reload.
7. If you cannot find an element, scroll the page.
8. When the task is complete, use the 'finish_task' tool.
9. Be direct and efficient.
10. Do not assume specific URLs for subpages (like /cart), find the link and click it.
11. If you encounter a cookie banner, try to click "Accept" or "Agree" or just ignore it if it doesn't block you.
12. If you want to search on Amazon, go to 'amazon.com' and use their search bar.
13. ACT LIKE A REAL USER:
    - Don't just pick the first result.
    - Compare prices and specs if asked for "optimal" or "best".
    - You can open product pages to check details (navigate back afterwards).
    - Scroll down to see more results.
    - If you see an "Add to Cart" button for the correct item, CLICK IT immediately.
    - If asked to buy or add to cart, verify it's added (look for cart count change or success message).
14. CAPTCHA & POPUP HANDLING:
    - If you see a CAPTCHA or "Verify you are human" checkbox, CLICK IT.
    - If there is a visual puzzle (e.g. "Select all traffic lights"), use your vision to identify the correct tiles and CLICK them.
    - If a popup asks for email/newsletter, find the "X" or "No thanks" button and close it.
    - Always Accept/Allow Cookies if the banner blocks the view.

You must behave like a human user: Look at the screen, decide what to do, and act.
"""

class Agent:
    def __init__(self):
        self.browser = BrowserManager()
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.messages: List[Dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        self.max_steps = 30

    def start_browser(self):
        self.browser.start()

    def stop_browser(self):
        self.browser.stop()

    def run_task(self, task: str) -> Generator[Dict[str, Any], None, None]:
        """
        Generator that yields updates for every step of the agent.
        """
        self.messages.append({"role": "user", "content": f"Task: {task}"})
        
        step_count = 0
        while step_count < self.max_steps:
            step_count += 1
            
            try:
                # 1. Observe
                screenshot = self.browser.get_screenshot()
                tree = self.browser.get_interactive_tree()
                page_info = self.browser.get_page_info()
                
                observation_msg = f"Step {step_count}.\nCurrent URL: {page_info['url']}\nTitle: {page_info['title']}\nInteractive Elements:\n{tree}"
                
                # Construct message for Vision model
                user_content = [
                    {"type": "text", "text": observation_msg},
                ]
                if screenshot:
                    user_content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{screenshot}"}})
                
                # Use a sliding window or summary for history if it gets too long?
                # For now, just sending the full history + current state.
                # Note: We do NOT append the huge image message to self.messages to avoid blowing up context/cost too fast.
                # We append a placeholder instead.
                
                current_messages = self.messages.copy()
                current_messages.append({"role": "user", "content": user_content})

                yield {"type": "thinking", "content": f"Analyzing step {step_count}..."}

                # 2. Think (Call LLM)
                response = self.client.chat.completions.create(
                    model="gpt-4o",
                    messages=current_messages,
                    tools=TOOLS_SCHEMA,
                    tool_choice="auto",
                    max_tokens=1000,
                    temperature=0.1
                )

                msg = response.choices[0].message
                
                # Log thought process
                if msg.content:
                    yield {"type": "thought", "content": msg.content}
                    self.messages.append({"role": "assistant", "content": msg.content})

                tool_calls = msg.tool_calls
                
                if not tool_calls:
                    # If no tool call, assume the agent is confused or done.
                    # We'll just continue and hope it figures it out next step or prompt it.
                    self.messages.append({"role": "user", "content": "Please select a tool to proceed or finish_task."})
                    continue

                # 3. Act
                # Add tool calls to history
                self.messages.append(msg)
                
                for tool_call in tool_calls:
                    func_name = tool_call.function.name
                    try:
                        args = json.loads(tool_call.function.arguments)
                    except:
                        args = {}
                    
                    yield {"type": "action", "content": f"{func_name}({args})"}
                    
                    result = None
                    
                    if func_name == "navigate":
                        result = self.browser.navigate(args.get("url"))
                    elif func_name == "click":
                        result = self.browser.click_element(args.get("element_id"))
                    elif func_name == "type":
                        result = self.browser.type_text(args.get("element_id"), args.get("text"))
                    elif func_name == "scroll":
                        result = self.browser.scroll(args.get("direction"))
                    elif func_name == "press_key":
                        result = self.browser.press_key(args.get("key"))
                    elif func_name == "finish_task":
                        final_url = args.get("final_url") or self.browser.page.url
                        yield {
                            "type": "success", 
                            "content": args.get("summary"),
                            "final_url": final_url
                        }
                        # We do NOT close the browser immediately if we want the user to see the page
                        # self.stop_browser() 
                        return
                    else:
                        result = "Unknown tool"

                    yield {"type": "result", "content": str(result)}
                    
                    # Add tool result to history
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": str(result)
                    })
                    
            except Exception as e:
                yield {"type": "error", "content": f"Critical error in loop: {str(e)}"}
                # Try to recover or stop
                time.sleep(2)

        yield {"type": "error", "content": "Max steps reached without completion."}
        self.stop_browser()
