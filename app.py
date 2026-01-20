import streamlit as st
import base64
import time
from agent.core import Agent

st.set_page_config(layout="wide", page_title="Autonomous Browser Agent")

st.title("🤖 Autonomous Browser Agent (US Context)")
st.markdown("""
This agent acts like a human: it opens a browser, looks at the screen, and performs actions to complete your task.
**Note:** The browser window will open on your screen.
""")

if "agent" not in st.session_state:
    st.session_state.agent = None

task = st.text_area("Enter your task (in English):", height=100, value="Find the recommended GPU for 'ARC Raiders' at 4K Ultra settings, then find this GPU on Amazon.com and add it to the cart.")

col1, col2 = st.columns([1, 1])

with col1:
    start_btn = st.button("🚀 Start Agent", type="primary")

with col2:
    stop_btn = st.button("🛑 Stop Agent")

# Container for logs
log_container = st.container()
# Container for live view
view_container = st.empty()

if stop_btn:
    if st.session_state.agent:
        st.session_state.agent.stop_browser()
        st.session_state.agent = None
    st.warning("Agent stopped.")

if start_btn and task:
    if st.session_state.agent:
        st.session_state.agent.stop_browser()
    
    st.session_state.agent = Agent()
    agent = st.session_state.agent
    
    try:
        with st.spinner("Starting browser..."):
            agent.start_browser()
            time.sleep(2) # Wait for browser to open
        
        st.success("Browser started! Executing task...")
        
        # Generator loop
        for update in agent.run_task(task):
            # Check for stop signal (not perfect in sync loop but works if user clicks stop)
            # Actually Streamlit stop button triggers rerun, so this loop will break automatically 
            # but we need to ensure browser cleanup.
            
            with log_container:
                if update["type"] == "thinking":
                    with st.status("🧠 Analyzing page...", expanded=False) as status:
                        st.write(update["content"])
                elif update["type"] == "thought":
                    st.info(f"**Thought:** {update['content']}")
                elif update["type"] == "action":
                    st.warning(f"**Action:** {update['content']}")
                elif update["type"] == "result":
                    st.caption(f"Result: {update['content']}")
                elif update["type"] == "error":
                    st.error(f"Error: {update['content']}")
                elif update["type"] == "success":
                    st.success(f"**DONE:** {update['content']}")
                    if "final_url" in update and update["final_url"]:
                        st.markdown(f"🔗 **[Open Final Page]({update['final_url']})**")
                        st.caption(f"Final URL: {update['final_url']}")
                    st.balloons()
            
            # Update screenshot
            try:
                b64_img = agent.browser.get_screenshot()
                img_bytes = base64.b64decode(b64_img)
                view_container.image(img_bytes, caption="Agent's View", use_container_width=True)
            except Exception:
                pass

    except Exception as e:
        import traceback
        st.error(f"An error occurred: {str(e)}")
        st.code(traceback.format_exc())
        print(traceback.format_exc()) # Print to terminal
    finally:
        # We don't auto-close the browser so the user can see the result, 
        # unless they click stop.
        pass

st.markdown("---")
st.caption("Powered by Playwright & OpenAI GPT-4o")
