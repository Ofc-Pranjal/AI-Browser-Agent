import os
import json
import base64
import time
from io import BytesIO
from PIL import Image
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from openai import OpenAI
from google import genai
from google.genai import types

from dom_helper import JS_GET_INTERACTIVE_ELEMENTS, JS_CLEANUP_OVERLAYS
from prompts import SYSTEM_PROMPT, get_user_prompt

# Load environment variables
load_dotenv()

class BrowserAgent:
    def __init__(self, headless=False):
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.history = []

        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.openai_key = os.getenv("OPENAI_API_KEY")

        if self.gemini_key:
            print("[*] Initializing Gemini client...")
            self.gemini_client = genai.Client(api_key=self.gemini_key)
            self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
            self.provider = "gemini"
        elif self.openai_key and "your_openai_api_key_here" not in self.openai_key:
            print("[*] Initializing OpenAI client...")
            self.client = OpenAI(api_key=self.openai_key)
            self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o")
            self.provider = "openai"
        else:
            raise ValueError("Neither GEMINI_API_KEY nor a valid OPENAI_API_KEY environment variable is set. Please configure one in your .env file.")

    def start(self):
        print("[*] Starting browser...")
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.context = self.browser.new_context(viewport={"width": 1280, "height": 800})
        self.page = self.context.new_page()

    def close(self):
        print("[*] Closing browser...")
        if self.page:
            self.page.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def encode_image(self, image_bytes):
        return base64.b64encode(image_bytes).decode('utf-8')

    def get_observation(self):
        # 1. Inject DOM script to get interactive elements & draw overlays
        elements = self.page.evaluate(JS_GET_INTERACTIVE_ELEMENTS)
        
        # 2. Take screenshot with overlays
        screenshot_bytes = self.page.screenshot(type="png")
        
        # 3. Clean up overlays so they don't persist on page shifts
        self.page.evaluate(JS_CLEANUP_OVERLAYS)
        
        return elements, screenshot_bytes

    def execute_action(self, action, params, elements):
        print(f"[*] Executing Action: {action} with Params: {params}")
        
        if action == "navigate":
            url = params.get("url")
            if not url.startswith("http"):
                url = f"https://{url}"
            self.page.goto(url)
            self.page.wait_for_load_state("networkidle")
            time.sleep(2)
            
        elif action == "click":
            target_id = params.get("id")
            element = next((el for el in elements if el["id"] == target_id), None)
            if element:
                # Click by center coordinates to be resilient against standard selector shifts
                cx = element["box"]["cx"]
                cy = element["box"]["cy"]
                self.page.mouse.click(cx, cy)
                time.sleep(2)
            else:
                raise ValueError(f"Could not find element with ID {target_id}")
                
        elif action == "type":
            target_id = params.get("id")
            text = params.get("text")
            element = next((el for el in elements if el["id"] == target_id), None)
            if element:
                cx = element["box"]["cx"]
                cy = element["box"]["cy"]
                # Click the input field first, select all, then type
                self.page.mouse.click(cx, cy)
                self.page.keyboard.press("Meta+A") # Mac select all shortcut
                self.page.keyboard.press("Backspace")
                self.page.keyboard.type(text)
                self.page.keyboard.press("Enter") # Standard enter submit
                time.sleep(2)
            else:
                raise ValueError(f"Could not find element with ID {target_id}")
                
        elif action == "scroll":
            direction = params.get("direction", "down")
            if direction == "down":
                self.page.evaluate("window.scrollBy(0, 500)")
            else:
                self.page.evaluate("window.scrollBy(0, -500)")
            time.sleep(1)
            
        elif action == "wait":
            seconds = params.get("seconds", 3)
            time.sleep(seconds)
            
        elif action == "finish":
            print("[+] Agent completed the goal successfully!")
            
        else:
            raise ValueError(f"Unknown action: {action}")

    def run_step(self, goal):
        # 1. Get current state (overlays + screenshot)
        elements, screenshot_bytes = self.get_observation()
        
        # 2. Get prompt content
        user_prompt = get_user_prompt(goal, elements, self.history)
        
        # 3. Call LLM depending on provider
        print("[*] Waiting for agent decision...")
        
        if self.provider == "gemini":
            # Convert bytes to PIL Image for Gemini
            image = Image.open(BytesIO(screenshot_bytes))
            full_prompt = SYSTEM_PROMPT + "\n\n" + user_prompt
            
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response = self.gemini_client.models.generate_content(
                        model=self.gemini_model,
                        contents=[full_prompt, image],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json"
                        )
                    )
                    response_text = response.text
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    print(f"[!] Gemini API call failed (attempt {attempt + 1}/{max_retries}): {e}. Retrying in 4 seconds...")
                    time.sleep(4)
        else:
            base64_image = self.encode_image(screenshot_bytes)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ]
            
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response = self.client.chat.completions.create(
                        model=self.openai_model,
                        messages=messages,
                        response_format={"type": "json_object"},
                        max_tokens=800,
                        temperature=0.0
                    )
                    response_text = response.choices[0].message.content
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    print(f"[!] OpenAI API call failed (attempt {attempt + 1}/{max_retries}): {e}. Retrying in 4 seconds...")
                    time.sleep(4)
            
        # 4. Parse response
        if not response_text or not response_text.strip():
            raise ValueError("The AI model returned an empty response. This can happen if the content was flagged by safety filters or a temporary API glitch occurred.")

        # Clean markdown code blocks if present
        cleaned_text = response_text.strip()
        if cleaned_text.startswith("```"):
            lines = cleaned_text.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            cleaned_text = "\n".join(lines).strip()

        try:
            result_json = json.loads(cleaned_text)
        except json.JSONDecodeError as e:
            print(f"\n[Error] Failed to parse model response as JSON.")
            print(f"Raw response was:\n{response_text}\n")
            raise e
            
        thought = result_json.get("thought", "")
        action = result_json.get("action", "")
        params = result_json.get("params", {})
        
        print(f"[Thought]: {thought}")
        
        # 5. Execute action
        try:
            self.execute_action(action, params, elements)
            error_occurred = None
        except Exception as e:
            print(f"[Error]: {str(e)}")
            error_occurred = str(e)
            
        # 6. Record history
        self.history.append({
            "thought": thought,
            "action": action,
            "params": params,
            "error": error_occurred
        })
        
        return action
