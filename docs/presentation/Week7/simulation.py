import random
import math

def calculate_edge_weight(length, base_speed, h_water, signal_delay, alpha, h_safe):
    # 1. Hard Safety Gate
    if h_water >= h_safe:
        return float("inf")
    
    # 2. Decomposition
    base_time = length / (base_speed / 3.6) # in seconds
    if h_water >= 0.05:
        ratio = (h_water - 0.05) / (h_safe - 0.05)
        drag_factor = 1.0 + 2.0 * ratio
        t_transit = base_time * drag_factor
        risk_penalty = base_time * 4.0 * ratio
    else:
        t_transit = base_time
        risk_penalty = 0.0
        
    t_travel = t_transit + signal_delay
    return alpha * t_travel + (1.0 - alpha) * risk_penalty

def solve_route(alpha, h_safe):
    # Route 1: Flooded corridor (2 segments of 600m, speed 30km/h, h=0.15m, signal=15s each)
    w_wet1 = calculate_edge_weight(600, 30, 0.15, 15, alpha, h_safe)
    w_wet2 = calculate_edge_weight(600, 30, 0.15, 15, alpha, h_safe)
    cost_wet = w_wet1 + w_wet2
    
    # Route 2: Dry detour (2 segments of 1400m, speed 40km/h, h=0.0m, signal=45s each)
    w_dry1 = calculate_edge_weight(1400, 40, 0.0, 45, alpha, h_safe)
    w_dry2 = calculate_edge_weight(1400, 40, 0.0, 45, alpha, h_safe)
    cost_dry = w_dry1 + w_dry2
    
    if cost_wet < cost_dry:
        return "P_wet (Flooded)", cost_wet, cost_dry
    else:
        return "P_dry (Detour)", cost_wet, cost_dry

def run_monte_carlo(n_samples=1000, seed=42):
    random.seed(seed)
    results = []
    
    for i in range(n_samples):
        is_scooter = (i < n_samples // 2)
        vehicle = "Vision Scooter" if is_scooter else "Fortuner SUV"
        h_safe = 0.20 if is_scooter else 0.50
        alpha = random.random() # Uniform(0, 1)
        
        choice, c_wet, c_dry = solve_route(alpha, h_safe)
        results.append({
            "id": i,
            "vehicle": vehicle,
            "h_safe": h_safe,
            "alpha": alpha,
            "choice": choice,
            "cost_wet": c_wet,
            "cost_dry": c_dry
        })
    return results

if __name__ == "__main__":
    results = run_monte_carlo(1000)
    print("===============================================================")
    print("       MONTE CARLO SIMULATION RESULTS (N = 1,000 SAMPLES)      ")
    print("===============================================================")
    
    for v_name in ["Vision Scooter", "Fortuner SUV"]:
        sub = [r for r in results if r["vehicle"] == v_name]
        wet_trials = [r for r in sub if "wet" in r["choice"]]
        dry_trials = [r for r in sub if "dry" in r["choice"]]
        
        wet_alphas = [r["alpha"] for r in wet_trials]
        
        print(f"\n--- {v_name} (H_safe = {sub[0]['h_safe']}m) ---")
        print(f"Total Trials: {len(sub)}")
        print(f"  Detour Choice (P_dry):  {len(dry_trials):4d} ({len(dry_trials)/len(sub)*100:5.1f}%)")
        print(f"  Flooded Choice (P_wet): {len(wet_trials):4d} ({len(wet_trials)/len(sub)*100:5.1f}%)")
        
        if wet_alphas:
            alpha_star_empirical = min(wet_alphas)
            print(f"  Empirical Phase Transition Point (alpha*): {alpha_star_empirical:.4f}")
        else:
            print(f"  Empirical Phase Transition Point (alpha*): > 1.0 (Never wades)")

    # Analytical verification:
    print("\n===============================================================")
    print("                   ANALYTICAL CLOSED-FORM CHECK                ")
    print("===============================================================")
    # Wet: L=1200m, V=30/3.6, T_base=144s, sig=30s
    # Dry: L=2800m, V=40/3.6, T_base=252s, sig=90s => T_travel_dry = 342s
    t_dry = 252 + 90
    t_base = 144
    for h_safe, v_name in [(0.20, "Vision Scooter"), (0.50, "Fortuner SUV")]:
        ratio = (0.15 - 0.05) / (h_safe - 0.05)
        phi = 1.0 + 2.0 * ratio
        t_tr = t_base * phi
        t_wet = t_tr + 30
        risk = t_base * 4.0 * ratio
        # alpha * t_wet + (1-alpha)*risk = alpha * t_dry
        # => risk = alpha * (t_dry - t_wet + risk)
        denom = (t_dry - t_wet + risk)
        alpha_star = risk / denom
        print(f"{v_name}:")
        print(f"  T_travel(P_wet) = {t_wet:.1f}s, RiskPenalty = {risk:.1f}s")
        print(f"  T_travel(P_dry) = {t_dry:.1f}s, RiskPenalty = 0.0s")
        print(f"  Analytical alpha* = {alpha_star:.4f}")
