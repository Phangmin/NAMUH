#pragma once

#include "../config.h"
#include "../utils/action_utils.h"

void handleHeadDownAction() {
  static const char* ACTION_NAME = "Head Down";

  switch (actionStep) {
    case 0:
      logActionStep(ACTION_NAME, "Step 0: Move head down");
      // 전역 변수에서 목표 각도와 시간을 가져와서 목 피치(servo 1)를 움직임
      moveTo(1, targetHeadAngle, moveHeadTimeMs); 
      actionStep = 1;
      break;
    case 1:
      // 움직임이 끝날 때까지 대기
      if (!isMoving()) {
        logActionStep(ACTION_NAME, "Step 1: Finished");
        finishAction(); // 액션 종료
      }
      break;
  }
}
