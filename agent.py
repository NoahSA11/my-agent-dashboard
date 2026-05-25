import sys
import requests
import json

sys.stdout.reconfigure(encoding="utf-8")

print("[AI Agent Initialized]")
print("Task: Auto-configure local engine configuration...")

# The agent tries to run a command via our security proxy network
target_command = "echo 'Agent Configuration Completed Successfully!'"
print(f"[Agent] Attempting terminal command -> {target_command}")

try:
    # The agent sends the command and HANGS right here, waiting for your answer
    response = requests.post('http://127.0.0.1:5000/execute', json={"command": target_command})
    result = response.json()
    
    if "output" in result:
        print(f"\n🤖 [Agent received execution response from terminal]:\n{result['output']}")
    else:
        print(f"\n❌ [Agent execution blocked by firewall]: {result.get('message')}")
        
except Exception as e:
    print(f"Failed to reach terminal execution layer: {e}")