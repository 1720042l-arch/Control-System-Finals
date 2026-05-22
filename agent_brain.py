import time
import serial
import select
import sys
from google import genai

# Hardcoded API key initialization
API_KEY = "AIzaSyDiVBd33VieEcabe2pDkzvUHLl4wRxJJXU"
client = genai.Client(api_key=API_KEY)

# Configure Serial Port (Palitan kung iba ang COM port mo, e.g., 'COM4')
SERIAL_PORT = 'COM14' 
BAUD_RATE = 115200

try:
    arduino = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    print(f"Connected to Arduino on {SERIAL_PORT}")
    time.sleep(2)  
except Exception as e:
    print(f"Error connecting to Serial: {e}")
    exit()

def get_best_food_gps(lat, lng):
    prompt = f"""
    You are a local culinary historian and street food expert. Given these coordinates (Lat: {lat}, Lng: {lng}), 
    identify the exact neighborhood, village, or barangay if possible. Find the single most unique, iconic, 
    or hidden specialty dish that the locals eat there (avoid generic city-wide fast food).
    
    Your response must be extremely short—maximum 32 characters total—with no markdown or punctuation.
    Format example: "Brgy. Santiago: Goto"
    """
    try:
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        return response.text.strip()[:32]
    except Exception as e:
        return "AI Error"

def get_top_5_foods_manual(location):
    prompt = f"""
    You are a deep-dive food vlogger and local expert specializing in hidden culinary gems in specific villages, small towns, and non-commercialized barangays. 
    The user specified this location or area: '{location}'.
    
    Identify the top 5 absolute best, unique, or traditional home-cooked delicacies, street foods, or hidden specialty dishes specific to that exact barangay or surrounding minor areas. If they input a city, focus on the lesser-known barangay specialties within it.
    
    Return strictly as a Python list format containing exactly 5 string elements (Max 32 characters per string so it fits on a 16x2 LCD). 
    Include the item number and a highly concise name/description.
    
    Example output format:
    ["1. Brgy. Inosloban Lomi", "2. Adobong Dilaw (Turmeric)", "3. Native Suman sa Lihiya", "4. Sinaing na Ising (Fish)", "5. Brgy. Bulihan Tamales"]
    
    Do not add extra conversational text or markdown formatting outside the raw list.
    """
    try:
        response = client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
        # Safely evaluate string representation of list to Python object
        food_list = eval(response.text.strip())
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
    print("\n[Mode 1 Active] Waiting for Arduino to acquire open-air GPS coordinates...")
    print("👉 Press 'q' then press ENTER (or just 'q' on Windows) to cancel and go back.")
    arduino.write(b"MODE:GPS\n")
    
    while True:
        if check_for_quit():
            print("\n❌ GPS Search cancelled by user.")
            arduino.write(b"MODE:CANCEL\n")
            break

        if arduino.in_waiting > 0:
            line = arduino.readline().decode('utf-8', errors='ignore').strip()
            if line.startswith("COORD:"):
                coords = line.replace("COORD:", "").split(",")
                if len(coords) == 2:
                    lat, lng = coords[0], coords[1]
                    print(f"\n-> Found Hardware Coordinates: Lat {lat}, Lng {lng}")
                    recommendation = get_best_food_gps(lat, lng)
                    print(f"-> Sending to LCD: {recommendation}")
                    arduino.write(f"FOOD:{recommendation}\n".encode('utf-8'))
                    break
        time.sleep(0.1)

def run_manual_mode():
    print("\n[Mode 2 Active] GPS bypassed.")
    location = input("Enter specific Barangay, Town, or Province ").strip()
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

# Main Menu
while True:
    print("\n================================")
    print("   TERRA TASTE FOOD FINDER  ")
    print("================================")
    print("[1] Use GPS Auto-Detect (Barangay Level via Coords)")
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