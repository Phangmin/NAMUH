from .action_base import ActionBase


class ActionRSP(ActionBase):
    """가위바위보 연속 동작 액션

    순서: 준비 동작 → 가위 → 바위 → 보 → 뉴트럴로 복귀
    """

    def run(self, cancel_event=None) -> str:
        try:
            # ===== 포즈 정의 (왼팔 기준) =====
            # 준비 동작
            left_ready = [46, 45, 90, 45, 89, 90]

            # 가위 (왼팔: S5=180, 오른팔: S5=0)
            left_scissors = [90, 0, 90, 75, 180, 145]
            right_scissors = [90, 0, 90, 75, 0, 145]

            # 바위
            left_rock = [180, 45, 80, 0, 90, 90]

            # 보 (왼/오 동일)
            paper_angles = [90, 90, 90, 90, 90, 0]

            # ===== 타이밍 설정 =====
            ready_ms = int(self.config.get("rps_ready_ms", 1500))
            ready_overlap_ms = int(self.config.get("rps_ready_overlap_ms", 100))
            gesture_ms = int(self.config.get("rps_gesture_ms", 500))
            gesture_overlap_ms = int(self.config.get("rps_gesture_overlap_ms", 80))
            hold_between_s = 0.3  # 각 제스처 사이 홀드 시간

            # ===== 헬퍼 함수 =====
            def pick_ready(p):
                """준비 동작은 S1, S5만 미러링"""
                return (
                    p if self.robot_id_lower == "robot_left" else self.mirror_s1_s5(p)
                )

            def pick_rock(p):
                """바위도 S1, S5만 미러링"""
                return (
                    p if self.robot_id_lower == "robot_left" else self.mirror_s1_s5(p)
                )

            def pick_scissors():
                """가위는 왼/오 별도 정의"""
                return (
                    left_scissors
                    if self.robot_id_lower == "robot_left"
                    else right_scissors
                )

            # ===== 동작 시퀀스 =====
            # 1. 준비 동작
            if not self.write6_with_overlap(
                pick_ready(left_ready), ready_ms, ready_overlap_ms, cancel_event
            ):
                return "rsp_cancelled"

            # 2. 가위
            if not self.write6_with_overlap(
                pick_scissors(), gesture_ms, gesture_overlap_ms, cancel_event
            ):
                return "rsp_cancelled"

            # 홀드
            if not self.sleep_interruptible(hold_between_s, cancel_event):
                return "rsp_cancelled"

            # 3. 바위
            if not self.write6_with_overlap(
                pick_rock(left_rock), gesture_ms, gesture_overlap_ms, cancel_event
            ):
                return "rsp_cancelled"

            # 홀드
            if not self.sleep_interruptible(hold_between_s, cancel_event):
                return "rsp_cancelled"

            # 4. 보
            if not self.write6_with_overlap(
                paper_angles, gesture_ms, gesture_overlap_ms, cancel_event
            ):
                return "rsp_cancelled"

            # 홀드
            if not self.sleep_interruptible(hold_between_s, cancel_event):
                return "rsp_cancelled"

            # 5. 뉴트럴로 복귀
            neutral = self.neutral_pose()
            self.write6_reliable(neutral, 1000)
            if not self.sleep_interruptible(1.0, cancel_event):
                return "rsp_cancelled"

            return "rsp_completed"

        except Exception as e:
            return f"error:{e}"
