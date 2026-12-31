#pragma once
#include <Arduino.h>
#include <math.h>

// Call from the existing sketch after Serial.begin(115200).
// Omit unavailable sensors by passing NAN. Use calibrated values only.
inline void sendNucLife(float air, float solution, float humidity,
                        float ph = NAN, float conductivity = NAN) {
    const float values[] = {air, solution, humidity, ph, conductivity};
    const char *names[] = {"AirTemp", "SolutionTemp", "RelativeHumidity", "pH", "Conductivity"};
    bool first = true;
    for (int i = 0; i < 5; ++i) {
        if (!isfinite(values[i])) continue;
        Serial.print(first ? '{' : ',');
        Serial.print('"');
        Serial.print(names[i]);
        Serial.print(F("\":"));
        Serial.print(values[i], 3);
        first = false;
    }
    if (!first) Serial.println('}');
}

