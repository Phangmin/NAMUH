import time
from typing import Optional, Dict, Any, List
from .action_base import ActionBase


class ActionDance(ActionBase):
    """로봇팔 댄스 동작

    - 3가지 포즈를 반복하며 춤추는 동작
    - 왼팔과 오른팔이 각각 다른 각도로 움직임
    """

    def __init__(
        self,
        arm_device,
        robot_id: Optional[str] = None,
        arm_lock=None,
        config: Optional[Dict[str, Any]] = None,
        send_callback=None,
    ):
        super().__init__(
            arm_device,
            robot_id=robot_id,
            arm_lock=arm_lock,
            config=config,
            send_callback=send_callback,
        )

    def run(self, cancel_event=None) -> str:
        try:
            # 왼팔 포즈 정의
            left_pose1 = [180, 90, 135, 45, 180, 170]
            left_pose2 = [180, 90, 90, 90, 180, 170]
            left_pose3 = [180, 90, 45, 135, 180, 170]

            # 오른팔 포즈 정의
            right_pose1 = [0, 90, 45, 143, 180, 170]
            right_pose2 = [0, 90, 96, 90, 180, 170]
            right_pose3 = [0, 90, 145, 45, 180, 170]

            # 로봇별 포즈 선택
            is_left = self.robot_id_lower == "robot_left"

            if is_left:
                poses = [left_pose1, left_pose2, left_pose3]
            else:
                poses = [right_pose1, right_pose2, right_pose3]

            # 댄스 반복 (취소될 때까지 계속)
            while True:
                for pose in poses:
                    if not self.write6_with_overlap(pose, 600, 50, cancel_event):
                        # 취소되면 neutral로 복귀
                        self.return_to_neutral_and_notify(1000, cancel_event)
                        return "dance_cancelled"

            return "dance_completed"
        except Exception as e:
            return f"error:{e}"
