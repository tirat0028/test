import time
from agent.core import Agent

def main():
    print("Initializing Agent...")
    agent = Agent()
    
    task = "Найти SSD 1TB в Санкт-Петербурге в DNS по самой оптимальной цене-качеству"
    print(f"Starting task: {task}")
    
    try:
        agent.start_browser()
        time.sleep(2)
        
        for update in agent.run_task(task):
            print(f"[{update['type'].upper()}] {update['content']}", flush=True)
            
    except KeyboardInterrupt:
        print("Stopped by user.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        print("Cleaning up...")
        agent.stop_browser()

if __name__ == "__main__":
    main()
