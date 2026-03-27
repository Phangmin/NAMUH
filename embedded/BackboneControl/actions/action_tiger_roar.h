#pragma once

void handleTigerRoarAction() {
  // 어흥(호랑이) 동작 시퀀스
  // 1. 팔을 들어올린다 (3.5초)
  // 2. 빠르게 손을 벌리면서 팔을 돌린다 (0.3초)
  // 3. 잠시 대기 (2초) - 목을 아래로 숙임
  // 4. S6 꿈틀거림 (0.2초 * 6회 = 1.2초) - 목을 좌우로 흔듦
  // 5. 3초 대기 - 목 정면 유지
  // 6. 뉴트럴 복귀 (1초)

  switch(actionStep) {
    case 0:
      // 팔이 들어올려지는 3.5초 동안 목은 정면 유지, 허리는 HYEWON_POSITION으로 이동
      Serial.println("[TIGER_ROAR] Step 0: Raise arms (3.5s) + Waist to HYEWON_POSITION");
      moveTo(2, HYEWON_POSITION, 1000); // Waist를 HYEWON_POSITION으로
      actionLastStepTime = millis();
      actionStep = 1;
      break;

    case 1:
      // 3.5초 대기
      if (millis() - actionLastStepTime > 3500) {
        actionStep = 2;
      }
      break;

    case 2:
      // 빠른 손 벌림 동작 (0.3초)
      Serial.println("[TIGER_ROAR] Step 2: Quick snap (0.3s)");
      actionLastStepTime = millis();
      actionStep = 3;
      break;

    case 3:
      // 0.3초 대기
      if (millis() - actionLastStepTime > 300) {
        actionStep = 4;
      }
      break;

    case 4:
      // 2초 대기하면서 목을 아래로 숙임 (위협적인 자세)
      Serial.println("[TIGER_ROAR] Step 4: Head down (2s)");
      moveTo(1, 110, 1500); // Neck Pitch를 110도로 (아래로 숙임)
      actionLastStepTime = millis();
      actionStep = 5;
      break;

    case 5:
      // 2초 대기
      if (millis() - actionLastStepTime > 2000) {
        actionStep = 6;
      }
      break;

    case 6:
      // S6 꿈틀거림 시작 (좌우 흔들기 시작) - 1회차
      Serial.println("[TIGER_ROAR] Step 6: Wiggle 1/3");
      moveTo(0, SERVO_NECK_YAW_INIT - 15, 200); // 목 좌측
      actionLastStepTime = millis();
      actionStep = 7;
      break;

    case 7:
      if (millis() - actionLastStepTime > 200) {
        moveTo(0, SERVO_NECK_YAW_INIT + 15, 200); // 목 우측
        actionLastStepTime = millis();
        actionStep = 8;
      }
      break;

    case 8:
      if (millis() - actionLastStepTime > 200) {
        actionStep = 9; // 2회차로
      }
      break;

    case 9:
      // 2회차
      Serial.println("[TIGER_ROAR] Step 9: Wiggle 2/3");
      moveTo(0, SERVO_NECK_YAW_INIT - 15, 200);
      actionLastStepTime = millis();
      actionStep = 10;
      break;

    case 10:
      if (millis() - actionLastStepTime > 200) {
        moveTo(0, SERVO_NECK_YAW_INIT + 15, 200);
        actionLastStepTime = millis();
        actionStep = 11;
      }
      break;

    case 11:
      if (millis() - actionLastStepTime > 200) {
        actionStep = 12; // 3회차로
      }
      break;

    case 12:
      // 3회차
      Serial.println("[TIGER_ROAR] Step 12: Wiggle 3/3");
      moveTo(0, SERVO_NECK_YAW_INIT - 15, 200);
      actionLastStepTime = millis();
      actionStep = 13;
      break;

    case 13:
      if (millis() - actionLastStepTime > 200) {
        moveTo(0, SERVO_NECK_YAW_INIT + 15, 200);
        actionLastStepTime = millis();
        actionStep = 14;
      }
      break;

    case 14:
      if (millis() - actionLastStepTime > 200) {
        actionStep = 15;
      }
      break;

    case 15:
      // 목을 정면으로 복귀하고 3초 대기
      Serial.println("[TIGER_ROAR] Step 15: Center neck and hold (3s)");
      moveTo(0, SERVO_NECK_YAW_INIT, 500);
      moveTo(1, SERVO_NECK_PITCH_INIT, 500);
      actionLastStepTime = millis();
      actionStep = 16;
      break;

    case 16:
      // 3초 대기
      if (millis() - actionLastStepTime > 3000) {
        actionStep = 17;
      }
      break;

    case 17:
      // 뉴트럴 복귀 (허리 포함)
      Serial.println("[TIGER_ROAR] Step 17: Return to neutral (with waist)");
      moveTo(2, SERVO_WAIST_YAW_INIT, 1000); // Waist를 SERVO_WAIST_YAW_INIT으로
      moveInitPose();
      actionLastStepTime = millis();
      actionStep = 18;
      break;

    case 18:
      // 동작 완료 대기 후 종료
      if (!isMoving()) {
        Serial.println("[TIGER_ROAR] Action complete");
        currentAction = ACTION_NONE;
        actionStep = 0;
        isIdle = true;
        lastIdleMoveTime = millis();
        nextIdleMoveInterval = random(idleMinInterval, idleMaxInterval + 1);
        detachWaistServo();
      }
      break;
  }
}
