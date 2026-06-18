import sys
from agent import BrowserAgent

def main():
    print("=" * 60)
    print("           AI BROWSER AGENT - PLAYWRIGHT & LLM")
    print("=" * 60)
    
    goal = input("Enter the goal for the browser agent: ").strip()
    if not goal:
        print("[!] Goal cannot be empty.")
        sys.exit(1)
        
    # Launch browser with headless=False so the user can watch execution
    agent = BrowserAgent(headless=False)
    
    try:
        agent.start()
        
        max_steps = 15
        for step in range(max_steps):
            print(f"\n--- STEP {step + 1} / {max_steps} ---")
            action = agent.run_step(goal)
            
            if action == "finish":
                print(f"\n[Success] Goal achieved in {step + 1} steps!")
                break
        else:
            print("\n[Timeout] Maximum steps reached without completing the goal.")
            
    except Exception as e:
        print(f"\n[Fatal Error] {e}")
    finally:
        agent.close()

if __name__ == "__main__":
    main()
