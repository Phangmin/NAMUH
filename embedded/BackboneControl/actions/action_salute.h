#pragma once
#include "../config.h"
#include "../utils/action_utils.h"

void handleSaluteAction() {
  static const char* ACTION_NAME = "Salute";

  switch (actionStep) {
    case 0: // 머리와 허리를 센터로 이동
      logActionStep(ACTION_NAME, "Step 0 (Center Head & Waist)");
      moveTo(0, SERVO_NECK_YAW_INIT, 300);    // 머리 Yaw 센터 (90도)
      moveTo(1, SERVO_NECK_PITCH_INIT, 300);  // 머리 Pitch 센터 (75도)
      moveTo(2, SERVO_WAIST_YAW_INIT, 300);   // 허리 Yaw 센터 (90도)
      actionStep = 1;
      break;
    
    case 1: // 센터 이동 완료 대기
      if (!isMoving()) {
        logActionStep(ACTION_NAME, "Step 1 (Center Complete, Hold)");
        // 경례 자세 유지 시간 (5초) - 실제로는 팔 동작이 처리
        // 백본은 정면 유지만 담당
        actionStep = 2;
        actionLastStepTime = millis();
      }
      break;

    case 2: // 경례 유지 시간 대기 (5초)
      if (millis() - actionLastStepTime >= 5000) {
        logActionStep(ACTION_NAME, "Step 2 (Finish)");
        finishAction();
      }
      break;
  }
}
