#pragma once
#include "../config.h"
#include "../utils/action_utils.h"

void handleSetJointAction() {
    static const char* ACTION_NAME = "Set Joint";

    if (actionStep == 0) {
        Serial.printf("[DEBUG] handleSetJointAction step 0: id=%d, angle=%d, time_ms=%d\n", targetServoId, targetAngle, moveTimeMs);
        
        char logMsg[100];
        sprintf(logMsg, "servo_id=%d to angle=%d in %dms", targetServoId, targetAngle, moveTimeMs);
        logActionStep(ACTION_NAME, logMsg);
        
        // 서보 ID를 인덱스로 변환 (1-based -> 0-based)
        // ID 1 = Neck Yaw (index 0)
        // ID 2 = Neck Pitch (index 1)
        // ID 3 = Waist Yaw (index 2)
        int servoIndex = targetServoId - 1;
        
        if (servoIndex >= 0 && servoIndex <= 2) {
            Serial.printf("[DEBUG] Calling moveTo(index=%d, angle=%d, time=%d)\n", servoIndex, targetAngle, moveTimeMs);
            moveTo(servoIndex, targetAngle, moveTimeMs);
        } else {
            Serial.printf("[ERROR] Invalid servo ID: %d\n", targetServoId);
        }
        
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