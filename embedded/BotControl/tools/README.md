# Carebot Robot Control Tools (MQTT)

이 폴더에는 Carebot 듀얼 로봇팔 시스템과 머리/허리 제어를 위한 웹 기반 MQTT 컨트롤 패널이 포함되어 있습니다. 브라우저에서 MQTT over WebSocket(WS/WSS)으로 브로커에 연결하여 실시간 로봇 제어가 가능합니다.

## 📁 파일 구조

```
tools/
├── index.html              # 메인 HTML (간결한 구조)
├── app.js                  # JavaScript 로직 (MQTT, 제어, 이벤트)
├── styles.css              # CSS 스타일시트
├── frontend_mqtt_dashboard_integrated_backup.html  # 레거시 통합 버전 (백업용)
└── README.md               # 이 문서
```

## ✨ 주요 기능

### 1. 듀얼 로봇팔 제어 (DOFBOT)

- **실시간 Joint 제어**: 6개 서보모터 슬라이더 제어 (Left/Right 독립 제어)
- **동작 프리셋**: 하트 만들기, 포옹, 인사, 가위바위보, 악수 등
- **Face Tracking**: 얼굴 추적 시작/중지
- **Follow Mode**: 한쪽 로봇이 다른 로봇을 미러링
- **Manual Control**: 각도 직접 입력 및 미세 조정 (±5°)
- **Torque Control**: 개별 로봇 토크 ON/OFF

### 2. 머리/허리 제어 (ESP32 Backbone)

- **7x7 Head Position Matrix**:
  - 목 Yaw: 10° ~ 170° (좌우)
  - 목 Pitch: 45° ~ 110° (상하)
  - 시간 설정 가능 (기본 1000ms)
  - 현재 각도에 가장 가까운 버튼 하이라이트 (녹색)
- **7-Step Waist Position**:

  - 허리 Yaw: 30° ~ 150° (회전)
  - 시간 설정 가능 (기본 1000ms)
  - 현재 각도 실시간 표시

- **Head/Waist Commands**:
  - Looking Center: 정면 응시
  - Call Tori: 토리 호출 동작

### 3. 자연스러운 움직임

- **Natural Sway**: 로봇이 자연스럽게 흔들리는 Idle 모드
- 상태 실시간 표시 (ON/OFF)

### 4. MQTT 통신

- **토픽 구조**:

  - `{base}/robot/all/command` - 모든 로봇에 명령
  - `{base}/robot/{robot_id}/command` - 개별 로봇 명령
  - `{base}/robot/robot_backbone/command` - 머리/허리 제어
  - `{base}/robot/joint` - Joint 상태 수신
  - `{base}/robot/event` - 이벤트 수신

- **실시간 로그**: Send, Status, Frontend, SpringBoot, Left, Right 분리된 로그 뷰

### 5. 고급 기능

- **Custom Command**: 사용자 정의 명령어 전송
- **Custom MQTT Message**: JSON 페이로드 직접 작성 및 전송
- **텍스트 음성 변환**: "굿모닝", "체조하자", "안아줘" 등 TTS 전송

## 🚀 빠른 시작

### 1. 프론트엔드 실행

브라우저에서 `index.html` 파일을 열거나, 로컬 서버 실행:

```bash
cd /home/ssafy/S13P31E108/embedded/BotControl/tools
python3 -m http.server 8000
# 브라우저에서 http://localhost:8000 접속
```

### 2. MQTT 브로커 연결

프론트엔드에서 다음 정보 입력:

- **Broker WS URL**: `wss://buriburi.monster:9001`
- **Base Topic**: `buriburi`
- **Client ID**: `backend-web` (자동 랜덤 접미사 추가)
- **Username/Password**: (선택사항)

**Connect** 버튼 클릭하여 연결

### 3. 로봇 앱 실행

각 로봇 장치에서:

```bash
# Left Robot
python app_mqtt_sep_topic.py

# Right Robot
python app_mqtt_sep_topic.py

# ESP32 Backbone (Arduino IDE로 업로드)
# BackboneControl/BackboneControl.ino
```

`BotControl/config.json` 설정 확인:

```json
{
	"mqtt_host": "buriburi.monster",
	"mqtt_port": 8883,
	"mqtt_base": "buriburi",
	"robot_id": "robot_left" // or "robot_right"
}
```

## 🎮 사용 방법

### 로봇팔 제어

1. **슬라이더로 실시간 제어**:

   - S1~S6 슬라이더 드래그
   - 80ms 디바운스 후 자동 전송
   - `set_joint time_ms` 설정으로 이동 속도 조절

2. **동작 프리셋 사용**:

   - "Make Heart", "Make Hug" 등 버튼 클릭
   - 사전 정의된 시퀀스 자동 실행

3. **Manual Control**:
   - 각 Joint 각도 직접 입력
   - ±5° 버튼으로 미세 조정
   - "Apply All" 버튼으로 한번에 적용

### 머리/허리 제어

1. **Head Position Matrix**:

   - 7x7 그리드에서 원하는 위치 클릭
   - Time (ms) 입력으로 이동 속도 조절 (기본 1000ms)
   - 현재 위치는 녹색으로 표시

2. **Waist Position**:
   - 7개 버튼 중 하나 클릭 (30°~150°)
   - Time (ms) 입력으로 회전 속도 조절
   - 현재 각도 실시간 하이라이트

### Face Tracking

1. "Start Tracking" 클릭
2. 카메라로 얼굴 감지 시작
3. 로봇이 얼굴 위치에 따라 자동으로 움직임
4. "Stop Tracking"으로 중지

### Follow Mode (미러링)

1. "Start Follow" 클릭
2. Leader: `robot_left`, Follower: `robot_right` 설정
3. 왼쪽 로봇 움직임을 오른쪽 로봇이 실시간으로 따라함
4. "End Follow"로 종료

## 📊 실시간 모니터링

### Joint Angles

- 각 로봇의 현재 Joint 각도 실시간 표시
- MQTT `{base}/robot/joint` 토픽 구독

### Logs

- **Send Backend**: 프론트엔드에서 전송한 명령
- **Status**: 연결 상태 및 시스템 메시지
- **Recv FrontEnd**: Joint 상태 수신
- **Recv SpringBoot**: 이벤트 수신
- **Left/Right**: 각 로봇별 메시지

### Natural Sway Status

- ON: 녹색 배경
- OFF: 회색 배경

## 🔧 고급 설정

### Custom Command

```javascript
// 입력란에 명령어 입력
custom_action;
// Enter 또는 "Send Custom Command" 클릭
```

### Custom MQTT Message

```json
{
	"type": "command",
	"command": "set_joint",
	"id": 1,
	"angle": 90,
	"time_ms": 500,
	"who": "frontend"
}
```

토픽 선택:

- Command (All): 모든 로봇
- Command (Left): 왼쪽 로봇
- Command (Right): 오른쪽 로봇
- Command (Backbone): 머리/허리
- Joint: Joint 상태 발행
- Event: 이벤트 발행

## 🛠️ 기술 스택

- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **MQTT**: mqtt.js (WebSocket client)
- **Architecture**: 모듈화 (HTML/CSS/JS 분리)

## 📝 토픽 구조

```
buriburi/
├── robot/
│   ├── all/command          # 브로드캐스트 명령
│   ├── robot_left/command   # 왼쪽 로봇 명령
│   ├── robot_right/command  # 오른쪽 로봇 명령
│   ├── robot_backbone/command  # 머리/허리 명령
│   ├── joint                # Joint 상태 (robot_id별)
│   └── event                # 시스템 이벤트
```

## 🐛 문제 해결

### 연결 안 됨

- Broker URL 확인 (`wss://` 필수)
- 네트워크 방화벽 확인
- 브라우저 콘솔 로그 확인

### 로봇이 움직이지 않음

- MQTT 연결 상태 확인 (status: connected)
- 로봇 앱 실행 여부 확인
- Joint 상태 수신 확인 (로그 탭)
- Torque ON 상태 확인

### 매트릭스 버튼 응답 없음

- ESP32 연결 상태 확인
- `buriburi/robot/joint` 토픽에서 `robot_backbone` 메시지 수신 확인
- Serial Monitor에서 "[IMMEDIATE] moveTo" 로그 확인

## 📚 참고 자료

- [MQTT Protocol](https://mqtt.org/)
- [mqtt.js Documentation](https://github.com/mqttjs/MQTT.js)
- [DOFBOT Documentation](../README.md)
- [BackboneControl Documentation](../../BackboneControl/README.md)

## 🔄 버전 관리

- **현재 버전**: Separated Topics with Matrix Control
- **레거시 버전**: `frontend_mqtt_dashboard_integrated_backup.html` (단일 파일)

## 📄 라이센스

이 프로젝트는 SSAFY 13기 E108팀의 자율 프로젝트입니다.
