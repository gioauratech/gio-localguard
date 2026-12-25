"""Demonstrate guarded control flow without inference or network access."""
from localguard import evaluate

def simulate():
    policy = {"models": ["qwen2.5:7b"], "port": 11434, "max_output_tokens": 512}
    base = {"model": "qwen2.5:7b", "endpoint": "http://127.0.0.1:11434", "max_output_tokens": 128}
    cases = [base, {**base, "endpoint": "http://example.invalid:11434"},
             {**base, "model": "unapproved"}, {**base, "max_output_tokens": 513}]
    results = []
    simulated_dispatches = 0
    for request in cases:
        decision = evaluate(policy, request)
        results.append(decision.reason)
        if decision.allowed:
            simulated_dispatches += 1  # no real transport; no prompt or model call
    return results, simulated_dispatches

if __name__ == "__main__":
    codes, count = simulate()
    print("Decisions:", ", ".join(codes))
    print("Simulated dispatches:", count)
