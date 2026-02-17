# asic_health_monitor.py
import socket
import json

def query_cgminer_api(ip, command, port=4028):
    """Query CGMiner/BMMiner API and return JSON response"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((ip, port))
        sock.send(json.dumps({"command": command}).encode())
        response = sock.recv(4096).decode()
        sock.close()
        return json.loads(response.replace('\x00', ''))
    except Exception as e:
        return {"error": str(e)}

def check_hashrate(ip, expected_hashrate_th, threshold_pct=80):
    """Alert if hashrate drops below 80% of expected"""
    stats = query_cgminer_api(ip, "summary")
    if "error" in stats:
        return {"status": "ERROR", "message": stats["error"]}
    
    current_ths = stats.get("SUMMARY", [{}])[0].get("GHS 5s", 0) / 1000  # Convert GH/s to TH/s
    threshold_ths = expected_hashrate_th * (threshold_pct / 100)
    
    if current_ths < threshold_ths:
        return {
            "status": "ALERT",
            "current_ths": round(current_ths, 2),
            "threshold_ths": round(threshold_ths, 2),
            "pct_of_expected": round((current_ths / expected_hashrate_th) * 100, 1),
            "message": f"Hashrate {current_ths:.2f} TH/s is below {threshold_pct}% threshold"
        }
    return {"status": "OK", "current_ths": round(current_ths, 2)}

def check_fan_speed(ip, min_rpm=1300):
    """Alert if any fan speed drops below 1300 RPM"""
    stats = query_cgminer_api(ip, "stats")
    if "error" in stats:
        return {"status": "ERROR", "message": stats["error"]}
    
    alerts = []
    for stat in stats.get("STATS", []):
        # Check fan1-fan4 (common naming in Antminer/Whatsminer)
        for i in range(1, 5):
            fan_key = f"fan{i}"
            if fan_key in stat:
                fan_rpm = stat[fan_key]
                if fan_rpm < min_rpm:
                    alerts.append({
                        "fan": fan_key,
                        "rpm": fan_rpm,
                        "message": f"{fan_key} at {fan_rpm} RPM (below {min_rpm} RPM threshold)"
                    })
    
    if alerts:
        return {"status": "ALERT", "fans": alerts}
    return {"status": "OK", "message": "All fans above 1300 RPM"}

def run_health_check(miners):
    """Run health check on list of miners"""
    results = []
    for miner in miners:
        ip = miner["ip"]
        expected_th = miner.get("expected_th", 100)  # Default 100 TH/s
        
        hashrate_check = check_hashrate(ip, expected_th, threshold_pct=80)
        fan_check = check_fan_speed(ip, min_rpm=1300)
        
        results.append({
            "ip": ip,
            "hashrate": hashrate_check,
            "fans": fan_check
        })
    return results

# Example usage
if __name__ == "__main__":
    miners = [
        {"ip": "192.168.1.174", "expected_th": 110},  # S19 Pro
    ]
    
    for result in run_health_check(miners):
        print(f"\n=== {result['ip']} ===")
        print(f"Hashrate: {result['hashrate']}")
        print(f"Fans: {result['fans']}")