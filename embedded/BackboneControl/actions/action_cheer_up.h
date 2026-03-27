#pragma once
#include "../config.h"
#include "../utils/action_utils.h"

// 아자아자 응원 동작: 허리 고정(HYEWON_POSITION), 머리로 응원
void handleCheerUpAction() {
    static const char* ACTION_NAME = "Cheer Up";

    switch (actionStep) {
        case 0: // 허리 HYEWON_POSITION으로 이동
            logActionStep(ACTION_NAME, "Step 0 (Waist to HYEWON_POSITION)");
            moveTo(2, HYEWON_POSITION, 800);
            actionStep = 1;
            break;
        
        case 1: // 대기 후 첫 번째 찌르기 준비 (고개 약간 숙임)
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 1 (Prepare 1)");
                moveTo(1, SERVO_NECK_PITCH_INIT + 10, 400);
                actionStep = 2;
            }
            break;
        
        case 2: // 첫 번째 찌르기 (고개 앞으로 쭉)
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 2 (Thrust 1)");
                moveTo(1, SERVO_NECK_PITCH_INIT - 15, 300);
                actionStep = 3;
            }
            break;
        
        case 3: // 500ms 대기
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 3 (Wait after thrust 1)");
                actionLastStepTime = millis();
                actionStep = 4;
            }
            break;
        
        case 4: // 두 번째 찌르기 준비 (고개 약간 숙임)
            if (millis() - actionLastStepTime >= 500) {
                logActionStep(ACTION_NAME, "Step 4 (Prepare 2)");
                moveTo(1, SERVO_NECK_PITCH_INIT + 10, 400);
                actionStep = 5;
            }
            break;
        
        case 5: // 두 번째 찌르기 (고개 앞으로 쭉)
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 5 (Thrust 2)");
                moveTo(1, SERVO_NECK_PITCH_INIT - 15, 300);
                actionStep = 6;
            }
            break;
        
        case 6: // 500ms 대기
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 6 (Wait after thrust 2)");
                actionLastStepTime = millis();
                actionStep = 7;
            }
            break;
        
        case 7: // 팔 들기 1 - 고개 위로 (좌측)
            if (millis() - actionLastStepTime >= 500) {
                logActionStep(ACTION_NAME, "Step 7 (Look up left)");
                moveTo(0, 110, 600); // Neck Yaw 좌측
                moveTo(1, SERVO_NECK_PITCH_INIT - 20, 600); // Pitch 위로
                actionStep = 8;
            }
            break;
        
        case 8: // 팔 살짝 내리기 1 - 고개 약간 내림
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 8 (Lower 1)");
                moveTo(1, SERVO_NECK_PITCH_INIT - 5, 400);
                actionStep = 9;
            }
            break;
        
        case 9: // 팔 들기 2 - 고개 위로 (우측)
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 9 (Look up right)");
                moveTo(0, 70, 600); // Neck Yaw 우측
                moveTo(1, SERVO_NECK_PITCH_INIT - 20, 600); // Pitch 위로
                actionStep = 10;
            }
            break;
        
        case 10: // 팔 살짝 내리기 2 - 고개 약간 내림
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 10 (Lower 2)");
                moveTo(1, SERVO_NECK_PITCH_INIT - 5, 400);
                actionStep = 11;
            }
            break;
        
        case 11: // 팔 들기 3 - 고개 위로 (중앙)
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 11 (Look up center)");
                moveTo(0, SERVO_NECK_YAW_INIT, 600); // Neck Yaw 중앙
                moveTo(1, SERVO_NECK_PITCH_INIT - 20, 600); // Pitch 위로
                actionStep = 12;
            }
            break;
        
        case 12: // 팔 살짝 내리기 3 - 고개 약간 내림
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 12 (Lower 3)");
                moveTo(1, SERVO_NECK_PITCH_INIT - 5, 400);
                actionStep = 13;
            }
            break;
        
        case 13: // 원위치 복귀
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 13 (Return to init)");
                moveInitPose();
                actionStep = 14;
            }
            break;
        
        case 14: // 종료
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Finished");
                finishAction();
            }
            break;
    }
}
