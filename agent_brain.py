import time
import serial
import select
import sys
from google import genai

# Hardcoded API key initialization
API_KEY = "AIzaSyDiVBd33VieEcabe2pDkzvUHLl4wRxJJXU"
client = genai.Client(api_key=API_KEY)

# Configure Serial Port (Adjust based on your system)
SERIAL_PORT = 'COM14' 
BAUD_RATE = 115200

try:
    # Small timeout value chosen specifically for hyper-responsive real-time data loops
    arduino = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
    print(f"Connected to Arduino on {SERIAL_PORT}")
    time.sleep(2)  # Allow hardware serial pipeline to completely reset
except Exception as e:
    print(f"Error connecting to Serial: {e}")
    exit()

def get_top_5_foods_gps(lat, lng):
    prompt = f"""
    You are a local culinary historian and street food expert. Given these precise coordinates (Lat: {lat}, Lng: {lng}), 
    identify the exact neighborhood, village, or barangay if possible. Find the top 5 absolute best, unique, 
    or traditional home-cooked delicacies, street foods, or hidden specialty dishes specific to that exact area.
    
    Return strictly as a Python list format containing exactly 5 string elements (Max 32 characters per string so it fits on a 16x2 LCD). 
    Include the item number and a highly concise name/description.
    
    Example output format:
    ["1. Brgy. Inosloban Lomi", "2. Adobong Dilaw (Turmeric)", "3. Native Suman sa Lihiya", "4. Sinaing na Ising (Fish)", "5. Brgy. Bulihan Tamales"]
    
    Do not add extra conversational text or markdown formatting outside the raw list representation.
    """
    try:
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_data = response.text.strip()
        
        # Strip out fallback markdown block strings if returned by model
        if text_data.startswith("```"):
            text_data = text_data.split("\n", 1)[1].rsplit("\n", 1)[0].strip()
            if text_data.startswith("python"):
                text_data = text_data.split("\n", 1)[1].strip()
        
        food_list = eval(text_data)
        if isinstance(food_list, list) and len(food_list) == 5:
            return food_list
    except Exception as e:
        print(f"Error parsing GPS list: {e}")
    
    return ["Coords Area Delicacies", "1. Local Secret 1", "2. Local Secret 2", "3. Local Secret 3", "4. Local Secret 4"]

def get_top_5_foods_manual(location):
    prompt = f"""
    You are a deep-dive food vlogger and local expert specializing in hidden culinary gems in specific villages, small towns, and non-commercialized barangays. 
    The user specified this location or area: '{location}'.
    
    Identify the top 5 absolute best, unique, or traditional home-cooked delicacies, street foods, or hidden specialty dishes specific to that exact barangay or surrounding minor areas.
    
    Return strictly as a Python list format containing exactly 5 string elements (Max 32 characters per string so it fits on a 16x2 LCD). 
    Include the item number and a highly concise name/description.
    
    Example output format:
    ["1. Brgy. Inosloban Lomi", "2. Adobong Dilaw (Turmeric)", "3. Native Suman sa Lihiya", "4. Sinaing na Ising (Fish)", "5. Brgy. Bulihan Tamales"]
    
    Do not add extra conversational text or markdown formatting outside the raw list representation.
    """
    try:
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        text_data = response.text.strip()
        
        if text_data.startswith("```"):
            text_data = text_data.split("\n", 1)[1].rsplit("\n", 1)[0].strip()
            if text_data.startswith("python"):
                text_data = text_data.split("\n", 1)[1].strip()
                
        food_list = eval(text_data)
        if isinstance(food_list, list) and len(food_list) == 5:
            return food_list
    except Exception as e:
        print(f"Error parsing manual list: {e}")
    
    return [f"Foods in {location[:10]}", "1. Barangay Secret 1", "2. Barangay Secret 2", "3. Barangay Secret 3", "4. Barangay Secret 4"]

def check_for_quit():
    if sys.platform == "win32":
        import msvcrt
        if msvcrt.kbhit():
            key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
            if key == 'q' or key == '\r': 
                return True
    else:
        rlist, _, _ = select.select([sys.stdin], [], [], 0.0)
        if rlist:
            line = sys.stdin.readline().strip().lower()
            if line == 'q':
                return True
    return False

def run_gps_mode():
    print("\n[Mode 1 Active] Listening to live, real-time telemetry from Arduino...")
    print("👉 Press 'q' to cancel and return to main menu.")
    
    # Flush older serial strings to keep incoming streams perfectly live
    arduino.reset_input_buffer()
    arduino.write(b"MODE:GPS\n")
    
    last_print_time = 0
    
    while True:
        if check_for_quit():
            print("\n❌ Live GPS streaming stopped by user.")
            arduino.write(b"MODE:CANCEL\n")
            break

        if arduino.in_waiting > 0:
            try:
                line = arduino.readline().decode('utf-8', errors='ignore').strip()
            except Exception:
                continue
            
            # Handler for hardware running fine but looking for satellite coverage
            if line.startswith("GPS:SEARCHING"):
                current_time = time.time()
                if current_time - last_print_time > 3:  # Rate-limits terminal feedback to avoid screen spam
                    print("📡 Live Feed: GPS active but still searching for satellite fix... (Go near a window/outdoors)")
                    last_print_time = current_time

            # Real-time event handler: Successful positioning hit caught!
            elif line.startswith("COORD:"):
                coords = line.replace("COORD:", "").split(",")
                if len(coords) == 2:
                    lat, lng = coords[0].strip(), coords[1].strip()
                    
                    # Ensure we skip invalid/dummy zero coordinate drops
                    if lat == "0.000000" or lng == "0.000000" or lat == "0.0" or lng == "0.0":
                        continue
                        
                    print(f"\n🎯 Real-time Sat Lock Acquired! Coordinates: Lat {lat}, Lng {lng}")
                    print(f"🧠 Querying Google Gemini API for the 5 best local dishes...")
                    
                    top_5 = get_top_5_foods_gps(lat, lng)
                    
                    print("\n[Top 5 Regional Delicacies Found via Live Coordinates]:")
                    for item in top_5:
                        print(f" - {item}")
                        
                    print("\n📤 Synchronizing and streaming food payload array to your I2C LCD display...")
                    arduino.write(b"MODE:GPS_FOUND\n")
                    time.sleep(0.5)
                    
                    for food_item in top_5:
                        arduino.write(f"FOOD:{food_item}\n".encode('utf-8'))
                        time.sleep(0.4)
                    break
                    
        time.sleep(0.01) # Ultra-short delay loop for dense real-time monitoring resolution

def run_manual_mode():
    print("\n[Mode 2 Active] GPS bypassed.")
    location = input("Enter specific Barangay, Town, or Province: ").strip()
    if not location:
        location = "Brgy. San Jose"
        
    print(f"-> Consulting GenAI for the 5 best hidden foods in '{location}'...")
    top_5 = get_top_5_foods_manual(location)
    
    print("\n[Top 5 Barangay Delicacies Found]:")
    for item in top_5:
        print(f" - {item}")
        
    print("\n-> Sending food cycle lists sequentially to Arduino...")
    arduino.write(b"MODE:MANUAL\n")
    time.sleep(0.5)
    
    for food_item in top_5:
        arduino.write(f"FOOD:{food_item}\n".encode('utf-8'))
        time.sleep(0.4)

# Execution Entry Point
while True:
    print("\n================================")
    print("   TERRA TASTE FOOD FINDER  ")
    print("================================")
    print("[1] Use GPS Auto-Detect (Live Real-Time Coords)")
    print("[2] Manual Input (Type specific Barangay/Town)")
    print("[3] Exit program")
    choice = input("Select an option (1-3): ").strip()

    if choice == '1':
        run_gps_mode()
    elif choice == '2':
        run_manual_mode()
    elif choice == '3':
        print("Goodbye!")
        break
    else:
        print("Invalid choice, select 1, 2, or 3.")
