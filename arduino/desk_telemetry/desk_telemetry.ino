const int TRIG_PIN = 9;
const int ECHO_PIN = 10;
const int LDR_PIN = A0;
const int POT_PIN = A1;
const int LM35_PIN = A2;
const int BTN_START_PIN = 2;
const int BTN_FOCUS_PIN = 3;
const int BUZZER_PIN = 8;

bool sessionRunning = false;
bool focusMode = false;
bool lastBtn1 = HIGH;
bool lastBtn2 = HIGH;
unsigned long lastTick = 0;

long readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  long duration = pulseIn(ECHO_PIN, HIGH, 30000);
  if (duration == 0) return -1;
  return duration * 0.0343 / 2;
}

float readTempC() {
  long sum = 0;
  for (int i = 0; i < 8; i++) {
    sum += analogRead(LM35_PIN);
    delay(2);
  }
  float voltage = (sum / 8.0) * (5.0 / 1023.0);
  return voltage * 100.0;
}

void setup() {
  Serial.begin(9600);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  pinMode(BTN_START_PIN, INPUT_PULLUP);
  pinMode(BTN_FOCUS_PIN, INPUT_PULLUP);
  pinMode(BUZZER_PIN, OUTPUT);
}

void loop() {
  bool b1 = digitalRead(BTN_START_PIN);
  bool b2 = digitalRead(BTN_FOCUS_PIN);

  if (lastBtn1 == HIGH && b1 == LOW) {
    sessionRunning = !sessionRunning;
    tone(BUZZER_PIN, sessionRunning ? 1000 : 600, 100);
    delay(150);
  }
  lastBtn1 = b1;

  if (lastBtn2 == HIGH && b2 == LOW) {
    focusMode = !focusMode;
    tone(BUZZER_PIN, focusMode ? 1400 : 750, 100);
    delay(150);
  }
  lastBtn2 = b2;

  if (millis() - lastTick >= 1000) {
    lastTick = millis();

    long dist = readDistanceCm();
    int light = analogRead(LDR_PIN);
    int targetMin = map(analogRead(POT_PIN), 0, 1023, 15, 90);
    float tempC = readTempC();
    bool present = (dist > 0 && dist <= 85);

    Serial.print("{\"dist\":");
    Serial.print(dist);
    Serial.print(",\"present\":");
    Serial.print(present ? 1 : 0);
    Serial.print(",\"light\":");
    Serial.print(light);
    Serial.print(",\"target_min\":");
    Serial.print(targetMin);
    Serial.print(",\"temp_c\":");
    Serial.print(tempC, 1);
    Serial.print(",\"session\":");
    Serial.print(sessionRunning ? 1 : 0);
    Serial.print(",\"focus\":");
    Serial.print(focusMode ? 1 : 0);
    Serial.println("}");
  }
}