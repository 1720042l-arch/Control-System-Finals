#include <SoftwareSerial.h>
#include <TinyGPS++.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

const int RXPin = 4;
const int TXPin = 3;
const uint32_t GPSBaud = 9600;
const int buzzerPin = 5;

TinyGPSPlus gps;
SoftwareSerial gpsSerial(RXPin, TXPin);
LiquidCrystal_I2C lcd(0x27, 16, 2); 

unsigned long lastGPSCheck = 0;
bool hasGpsFix = false;
String foodItems[5];
int itemIndex = 0;
bool parsingManualList = false;
unsigned long lastDisplayCycle = 0;
int currentCycleDisplay = 0;

void playFixTone() {
  tone(buzzerPin, 2000, 100); delay(150);
  tone(buzzerPin, 2000, 100);
}

void playSuccessTone() {
  tone(buzzerPin, 1000, 120); delay(150);
  tone(buzzerPin, 1400, 120); delay(150);
  tone(buzzerPin, 1900, 250);
}

void playCancelTone() {
  // A low-pitched descending double beep indicating action stopped
  tone(buzzerPin, 800, 150); delay(180);
  tone(buzzerPin, 600, 250);
}

void updateLCDDisplay(String text) {
  lcd.clear();
  if (text.length() <= 16) {
    lcd.setCursor(0, 0);
    lcd.print(text);
  } else {
    lcd.setCursor(0, 0);
    lcd.print(text.substring(0, 16));
    lcd.setCursor(0, 1);
    lcd.print(text.substring(16, 32)); 
  }
}

void showHomeScreen() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Select Mode On");
  lcd.setCursor(0, 1);
  lcd.print("Computer...");
}

void setup() {
  Serial.begin(115200);    
  gpsSerial.begin(GPSBaud); 
  pinMode(buzzerPin, OUTPUT);
  
  lcd.init();
  lcd.backlight();
  showHomeScreen();
  tone(buzzerPin, 1500, 200);
}

void loop() {
  // Listen for incoming GPS data stream from module
  while (gpsSerial.available() > 0) {
    if (gps.encode(gpsSerial.read())) {
      if (!hasGpsFix && gps.location.isValid()) {
        hasGpsFix = true;
        playFixTone(); 
      }
      if (millis() - lastGPSCheck > 10000 && gps.location.isValid()) {
        Serial.print("COORD:");
        Serial.print(gps.location.lat(), 6);
        Serial.print(",");
        Serial.println(gps.location.lng(), 6);
        lastGPSCheck = millis();
      }
    }
  }

  // Handle incoming Control Directives from Python
  if (Serial.available() > 0) {
    String incoming = Serial.readStringUntil('\n');
    incoming.trim();
    
    if (incoming.equals("MODE:GPS")) {
      parsingManualList = false;
      itemIndex = 0;
      lcd.clear();
      lcd.setCursor(0, 0);
      lcd.print("GPS Active Mode");
      lcd.setCursor(0, 1);
      lcd.print("Searching Fix...");
    } 
    else if (incoming.equals("MODE:CANCEL")) {
      parsingManualList = false;
      itemIndex = 0;
      playCancelTone();
      showHomeScreen();
    }
    else if (incoming.equals("MODE:MANUAL")) {
      parsingManualList = true;
      itemIndex = 0;
      lcd.clear();
      lcd.setCursor(0, 0);
      lcd.print("Fetching List...");
    } 
    else if (incoming.startsWith("FOOD:")) {
      String cleanFood = incoming.substring(5);
      
      if (!parsingManualList) {
        // GPS Mode path
        playSuccessTone();
        updateLCDDisplay(cleanFood);
      } else {
        // Manual input text stream loading path (collecting 5 values)
        if (itemIndex < 5) {
          foodItems[itemIndex] = cleanFood;
          itemIndex++;
        }
        if (itemIndex == 5) {
          playSuccessTone();
          currentCycleDisplay = 0;
          lastDisplayCycle = millis();
        }
      }
    }
  }

  // Continuously cycle through manual food items every 3.5 seconds
  if (parsingManualList && itemIndex == 5) {
    if (millis() - lastDisplayCycle > 3500) {
      updateLCDDisplay(foodItems[currentCycleDisplay]);
      currentCycleDisplay = (currentCycleDisplay + 1) % 5;
      lastDisplayCycle = millis();
    }
  }
}