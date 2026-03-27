#pragma once
#include "../config.h"
#include "../utils/action_utils.h"

// 로봇같은 랜덤 움직임: 머리/허리를 랜덤 각도로 100ms 동안 빠르게 움직임
void handleRobotLikeAction() {
    static const char* ACTION_NAME = "Robot Like";

    if (actionStep == 0) {
        logActionStep(ACTION_NAME, "Generating random angles");
        
        // 랜덤 각도 생성 (가동 범위 내)
        // Neck Yaw: 10-170도
        // Neck Pitch: 45-110도
        // Waist Yaw: 30-150도
        int randomNeckYaw = random(10, 171);
        int randomNeckPitch = random(45, 111);
        int randomWaistYaw = random(30, 151);
        
        char logMsg[100];
        sprintf(logMsg, "Yaw=%d Pitch=%d Waist=%d (100ms)", randomNeckYaw, randomNeckPitch, randomWaistYaw);
        logActionStep(ACTION_NAME, logMsg);
        
        // 100ms 동안 빠르게 움직임
        moveTo(0, randomNeckYaw, 100);    // Neck Yaw
        moveTo(1, randomNeckPitch, 100);  // Neck Pitch
        moveTo(2, randomWaistYaw, 100);   // Waist Yaw
        
        actionStep = 1;
    }

    if (actionStep == 1) {
        if (!isMoving()) {
            logActionStep(ACTION_NAME, "Finished - returning to idle");
            currentAction = ACTION_NONE;
            actionStep = 0;
            isIdle = true; // 즉시 Idle 모드로 복귀
            lastIdleMoveTime = millis();
            nextIdleMoveInterval = random(idleMinInterval, idleMaxInterval + 1);
            detachWaistServo(); // 허리만 전원 차단
        }
    }
}
