#pragma once
#include "../config.h"
#include "../utils/action_utils.h"

void handleMakeHugAction() {
    static const char* ACTION_NAME = "Make Hug";
    static float startPitch;

    switch (actionStep) {
        case 0: // 머리/허리 정면으로 정렬
            logActionStep(ACTION_NAME, "Step 0 (Align to front)");
            moveTo(0, SERVO_NECK_YAW_INIT, 300); // 목 좌우 정면
            moveTo(1, SERVO_NECK_PITCH_INIT, 300); // 목 상하 정면
            moveTo(2, HYEWON_POSITION, 300); // 허리 정렬
            actionStep = 1;
            break;
        case 1: // 2초 대기 (팔 벌리기 대기)
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 1 (Wait 2s for arm open)");
                actionLastStepTime = millis();
                actionStep = 2;
            }
            break;
        case 2:
            if (millis() - actionLastStepTime >= 2000) {
                logActionStep(ACTION_NAME, "Step 2 (Nod 1)");
                startPitch = servoAnims[1].currentAngle;
                moveTo(1, startPitch - 15, 150);
                actionStep = 3;
            }
            break;
        case 3:
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 3 (Return 1)");
                moveTo(1, startPitch, 150);
                actionStep = 4;
            }
            break;
        case 4:
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 4 (Nod 2)");
                moveTo(1, startPitch - 15, 150);
                actionStep = 5;
            }
            break;
        case 5:
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 5 (Return 2)");
                moveTo(1, startPitch, 150);
                actionStep = 6;
            }
            break;
        case 6:
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 6 (Nod 3)");
                moveTo(1, startPitch - 15, 150);
                actionStep = 7;
            }
            break;
        case 7:
            if (!isMoving()) {
                logActionStep(ACTION_NAME, "Step 7 (Return 3 & Finish)");
                moveTo(1, startPitch, 150);
                actionStep = 8;
            }
            break;
        case 8:
            if (!isMoving()) {
                finishAction();
            }
            break;
    }
}