#pragma once
struct Servo { void attach(int, int, int) {} void detach() {} void writeMicroseconds(int us) { simServo = us; } };
