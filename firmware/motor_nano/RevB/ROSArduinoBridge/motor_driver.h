/***************************************************************
   Motor driver function definitions - by James Nugen
   *************************************************************/

#ifdef L298_MOTOR_DRIVER
  // RIGHT motor — L298N channel B (OUT3/OUT4)
  #define RIGHT_MOTOR_FORWARD   11  // IN4 -> OUT4
  #define RIGHT_MOTOR_BACKWARD  10  // IN3 -> OUT3

  // LEFT motor — L298N channel A (OUT1/OUT2)
  #define LEFT_MOTOR_FORWARD     3  // IN1 -> OUT1
  #define LEFT_MOTOR_BACKWARD    9  // IN2 -> OUT2

  // L298N ENA/ENB jumpers remain installed
  #define RIGHT_MOTOR_ENABLE   12
  #define LEFT_MOTOR_ENABLE    13
#endif

void initMotorController();
void setMotorSpeed(int i, int spd);
void setMotorSpeeds(int leftSpeed, int rightSpeed);
