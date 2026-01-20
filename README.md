# Autonomous AI Browser Agent (Russian/RF Context)

This project implements an autonomous AI agent capable of controlling a web browser to perform complex tasks. It uses OpenAI's GPT-4o model for reasoning and vision, and Playwright for browser automation.

## 🚀 Features

- **Fully Autonomous**: No hardcoded selectors or templates. The agent analyzes the page structure and visual layout to decide actions.
- **Vision-Powered**: Uses GPT-4o Vision to "see" the webpage, allowing it to understand layout, popups, and context better than text-only agents.
- **Russian/RF Context**: Configured with Russian locale, Moscow timezone, and prompted to act as a Russian user.
- **Robust Grounding**: Uses a dynamic Accessibility Tree injection to assign unique IDs to interactive elements, ensuring precise clicks.
- **Interactive UI**: A Streamlit-based interface to watch the agent think and act in real-time.

## 🛠 Tech Stack

- **Python**: Core logic.
- **Playwright**: Browser automation engine.
- **OpenAI GPT-4o**: The "Brain" (Reasoning & Vision).
- **Streamlit**: User Interface.

## 🏃 How to Run

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   python -m playwright install chromium
   ```

2. **Configure API Key**:
   The `.env` file is already pre-configured with the provided key.

3. **Run the Agent**:
   Double-click `run.bat` OR run:
   ```bash
   streamlit run app.py
   ```

4. **Usage**:
   - Enter a task (e.g., "Find cheap tickets from Moscow to Sochi").
   - Click "Start Agent".
   - Watch the browser window and the UI logs.

## 🧠 Architectural Decisions

### 1. Observation Space (Vision + DOM)
We provide the agent with **both** a screenshot and a simplified "Interactive DOM Tree".
- **Screenshot**: Allows the agent to understand layout, visual hierarchy, and non-textual cues.
- **DOM Tree**: Provides text content and precise handles (IDs) for interaction.
This hybrid approach eliminates the need for brittle XPath/CSS selectors.

### 2. Action Space (Tools)
The agent has a limited set of low-level tools: `navigate`, `click`, `type`, `scroll`, `press_key`.
It does *not* have high-level tools like "search_google" or "buy_product". This forces the agent to plan and execute steps atomically, satisfying the requirement for "no templates".

### 3. Context Management
The agent maintains a history of its actions (Tool Calls) but receives a fresh "State" (Screenshot + DOM) at every step. This ensures it always acts on the *current* reality of the page.

### 4. Locale & Identity
The browser context is initialized with `locale='ru-RU'` and `timezone_id='Europe/Moscow'` to ensure websites serve the correct regional content (RF context).
