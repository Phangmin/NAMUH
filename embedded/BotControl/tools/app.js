const $ = (id) => document.getElementById(id);

// DOM Elements
const statusEl = $("status");
const logLeftEl = $("logLeft");
const logSendEl = $("logSend");
const logRightEl = $("logRight");
const logFrontendEl = $("logFrontend");
const logStatusEl = $("logStatus");
const logSpringBootEl = $("logSpringBoot");
const naturalSwayStatusEl = $("naturalSwayStatus");

// State
let client = null;
let topics = { base: null, cmdAll: null, joint: null, event: null, cmdForRobot: (rid) => "", cmdBackbone: null };
const sliderState = {
	robot_left: { dragging: new Set(), timers: new Map() },
	robot_right: { dragging: new Set(), timers: new Map() },
};
let isNaturalSwayActive = false;

// 현재 머리/허리 각도 추적
const currentBackboneAngles = {
	neckYaw: 90,
	neckPitch: 75,
	waistYaw: 90,
};

// 매트릭스 이동 시간 (기본값: 1000ms)
let headMatrixTimeMs = 1000;
let waistMatrixTimeMs = 1000;

// ===== Config Loading =====
function loadConfig() {
	try {
		// config.js 파일이 로드되면 window.dashboardConfig가 존재함
		if (!window.dashboardConfig) {
			console.warn("config.js not found, using default values");
			return;
		}

		const config = window.dashboardConfig;

		if (config.mqtt) {
			if (config.mqtt.brokerUrl) $("brokerUrl").value = config.mqtt.brokerUrl;
			if (config.mqtt.baseTopic) $("baseTopic").value = config.mqtt.baseTopic;
			if (config.mqtt.clientId) $("clientId").value = config.mqtt.clientId;
			if (config.mqtt.username) $("brokerUser").value = config.mqtt.username;
			if (config.mqtt.password) $("brokerPass").value = config.mqtt.password;
		}

		console.log("Configuration loaded from config.js");
	} catch (error) {
		console.warn("Failed to load config:", error.message);
	}
}

// ===== Utility Functions =====
function setStatus(text) {
	statusEl.textContent = text;
	statusEl.classList.remove("connected", "disconnected");
	statusEl.classList.add(text === "connected" ? "connected" : "disconnected");
}

function appendLog(targetEl, msg, ok, asClass) {
	if (ok === undefined) ok = true;
	const t = new Date().toISOString();
	const line = `[${t}] ${msg}`;
	const div = document.createElement("div");
	div.textContent = line;
	let cls = "ok";
	if (asClass) cls = asClass;
	else if (!ok) cls = "err";
	div.className = cls;
	targetEl.appendChild(div);
	targetEl.scrollTop = targetEl.scrollHeight;
}

function logSend(msg, ok, asClass) {
	appendLog(logSendEl, msg, ok, asClass);
}
function logStatus(msg, ok, asClass) {
	appendLog(logStatusEl, msg, ok, asClass);
}
function logLeft(msg, ok, asClass) {
	appendLog(logLeftEl, msg, ok, asClass);
}
function logRight(msg, ok, asClass) {
	appendLog(logRightEl, msg, ok, asClass);
}
function logFrontend(msg, ok, asClass) {
	appendLog(logFrontendEl, msg, ok, asClass);
}
function logSpringBoot(msg, ok, asClass) {
	appendLog(logSpringBootEl, msg, ok, asClass);
}

function updateNaturalSwayStatus(active) {
	isNaturalSwayActive = active;
	if (active) {
		naturalSwayStatusEl.textContent = "ON";
		naturalSwayStatusEl.style.background = "#d1fae5";
		naturalSwayStatusEl.style.color = "#065f46";
		naturalSwayStatusEl.style.borderColor = "#6ee7b7";
	} else {
		naturalSwayStatusEl.textContent = "OFF";
		naturalSwayStatusEl.style.background = "#f3f4f6";
		naturalSwayStatusEl.style.color = "#6b7280";
		naturalSwayStatusEl.style.borderColor = "#d1d5db";
	}
}

// ===== MQTT Functions =====
function resolveTopics() {
	const base = $("baseTopic").value.trim() || "buriburi";
	topics.base = base;
	topics.cmdAll = `${base}/robot/all/command`;
	topics.joint = `${base}/robot/joint`;
	topics.event = `${base}/robot/event`;
	topics.cmdForRobot = (rid) => `${base}/robot/${rid}/command`;
	topics.cmdBackbone = `${base}/robot/robot_backbone/command`;
}

function connect() {
	if (client) return;
	resolveTopics();
	let url = $("brokerUrl").value.trim();
	if (url.startsWith("ssl://") || url.startsWith("mqtts://")) {
		const after = url.replace(/^ssl:\/\//, "wss://").replace(/^mqtts:\/\//, "wss://");
		logSend(`info: converted broker URL to ${after} (browsers need wss://)`, true, "ok");
		url = after;
	}
	const clientId = ($("clientId").value.trim() || "backend-web") + "-" + Math.random().toString(16).slice(2);
	const username = $("brokerUser").value.trim();
	const password = $("brokerPass").value;
	try {
		const opts = { clientId, keepalive: 30, reconnectPeriod: 2000 };
		if (username) Object.assign(opts, { username });
		if (password) Object.assign(opts, { password });
		client = mqtt.connect(url, opts);
	} catch (e) {
		logSend("mqtt connect error: " + e.message, false);
		return;
	}
	client.on("connect", () => {
		setStatus("connected");
		logStatus(`connected to ${url} as ${clientId}`);
		client.subscribe([topics.joint, topics.event], (err) => {
			if (err) logStatus("subscribe error: " + err.message, false);
			else logStatus(`subscribed: ${topics.joint}, ${topics.event}`);
		});
	});
	client.on("message", handleMessage);

	function handleMessage(topic, payload) {
		const { data, raw } = safeParse(payload);
		const cls = classify(data);

		handleNaturalSwayMessage(data);

		if (isJointMessage(topic, data)) {
			renderJointState(data);
			logFrontend(`recv ${topic}: ${raw}`, true, "recv");
			routeLog(data.robot_id, `recv ${topic}: ${raw}`, "recv");
			return;
		}
		if (isEventMessage(topic, data)) {
			logSpringBoot(`recv ${topic}: ${raw}`, true, cls);
			return;
		}
		routeLog(data && data.robot_id, `recv ${topic}: ${raw}`, cls);
	}

	function safeParse(p) {
		const text = p.toString();
		try {
			const obj = JSON.parse(text);
			return { data: obj, raw: JSON.stringify(obj) };
		} catch (err) {
			return { data: null, raw: text };
		}
	}
	function classify(d) {
		if (!d) return "recv";
		if (d.type === "ack") return "ack";
		if (d.type === "progress") return "progress";
		if (d.type === "result") return "result";
		return "recv";
	}
	function isJointMessage(topic, d) {
		return topic === topics.joint && d && Array.isArray(d.angles);
	}
	function isEventMessage(topic, d) {
		return topic === topics.event && !!d;
	}
	function routeLog(rid, msg, cls) {
		if (rid === "robot_left") logLeft(msg, true, cls);
		else if (rid === "robot_right") logRight(msg, true, cls);
		else logSend(msg, true, cls);
	}
	function handleNaturalSwayMessage(d) {
		if (d && d.type === "progress" && d.action === "natural_sway") {
			if (d.status === "started") {
				updateNaturalSwayStatus(true);
			} else if (d.status === "stopped") {
				updateNaturalSwayStatus(false);
			}
		} else if (d && d.type === "result" && (d.command === "start_natural_sway" || d.command === "stop_natural_sway")) {
			if (d.status === "started" || d.status === "already_running") {
				updateNaturalSwayStatus(true);
			} else if (d.status === "stopped" || d.status === "not_running") {
				updateNaturalSwayStatus(false);
			}
		}
	}
	function renderJointState(d) {
		const rid = d.robot_id || "unknown";
		const a = d.angles;

		// Backbone 각도 업데이트
		if (rid === "robot_backbone" && a && a.length >= 3) {
			if (a[0] !== null && a[0] !== undefined) currentBackboneAngles.neckYaw = a[0];
			if (a[1] !== null && a[1] !== undefined) currentBackboneAngles.neckPitch = a[1];
			if (a[2] !== null && a[2] !== undefined) currentBackboneAngles.waistYaw = a[2];
			updateMatrixHighlight();
			return;
		}

		const prefix = rid === "robot_left" ? "l" : rid === "robot_right" ? "r" : null;
		if (!prefix) return;
		const state = sliderState[rid];
		for (let i = 1; i <= 6; i++) {
			const val = a[i - 1];
			const readEl = document.getElementById(`${prefix}_a${i}`);
			if (readEl) readEl.textContent = val === null || val === undefined ? "-" : String(val);
			const sEl = document.getElementById(`${prefix}_s${i}`);
			const svEl = document.getElementById(`${prefix}_sv${i}`);
			if (sEl && svEl && !state.dragging.has(i) && val !== null && val !== undefined) {
				sEl.value = String(val);
				svEl.textContent = String(val);
			}
		}
	}
	client.on("error", (err) => {
		logStatus("mqtt error: " + err.message, false);
	});
	client.on("reconnect", () => logStatus("reconnecting..."));
	client.on("close", () => {
		setStatus("disconnected");
		logStatus("disconnected");
	});
}

function disconnect() {
	if (!client) return;
	try {
		client.end(true);
	} catch (e) {
		logStatus("disconnect error: " + e.message, false);
	}
	client = null;
	setStatus("disconnected");
	logStatus("disconnected by user");
}

function publish(obj) {
	if (!client) {
		logSend("mqtt not connected", false);
		return;
	}
	try {
		const payload = JSON.stringify(obj);
		client.publish(topics.cmdAll, payload);
		logSend(`send ${topics.cmdAll}: ${payload}`, true, "send");
	} catch (e) {
		logSend("publish error: " + e.message, false);
	}
}

function publishBroadcast(obj) {
	publish(obj);
}

function publishTo(rid, obj) {
	if (!client) {
		logSend("mqtt not connected", false);
		return;
	}
	try {
		const payload = JSON.stringify({ ...obj, robot_id: rid });
		const dest = topics.cmdForRobot(rid);
		client.publish(dest, payload);
		logSend(`send ${dest}: ${payload}`, true, "send");
	} catch (e) {
		logSend("publish error: " + e.message, false);
	}
}

function publishBackbone(obj) {
	if (!client) {
		logSend("mqtt not connected", false);
		return;
	}
	try {
		const payload = JSON.stringify(obj);
		client.publish(topics.cmdBackbone, payload);
		logSend(`send ${topics.cmdBackbone}: ${payload}`, true, "send");
	} catch (e) {
		logSend("publish error: " + e.message, false);
	}
}

function publishSetJoint(rid, sid, angle, time_ms = 150) {
	publishTo(rid, { type: "command", command: "set_joint", id: sid, angle, time_ms, who: "backend" });
}

function sendCommand(command) {
	publish({ type: "command", command, who: "backend" });
	logSend("send command: " + command, true, "send");
}

function sendText(command) {
	let text = "";
	if (command == "good_morning") {
		text = "굿모닝";
	} else if (command == "do_exercise") {
		text = "체조하자";
	} else if (command == "make_hug") {
		text = "안아줘";
	}
	const res = fetch("https://api.buriburi.monster/fastapi/v1/stt-tts/text-to-text", {
		method: "POST",
		mode: "no-cors",
		headers: {
			"Content-Type": "application/json",
		},
		body: JSON.stringify({ text: text }),
	});
	return res.json();
}

// ===== Scenario Command Helper =====
globalThis.sendCommand = function (command) {
	publishBroadcast({ type: "command", command: command, who: "backend" });
	logSend("send command: " + command, true, "send");
};

globalThis.sendCommandToBackbone = function (id, angle) {
	if (!client) {
		logSend("mqtt not connected", false);
		return;
	}
	const payload = JSON.stringify({
		type: "command",
		command: "set_joint",
		id: id,
		angle: angle,
		time_ms: 1000,
		who: "frontend",
	});
	client.publish(topics.cmdBackbone, payload);
	logSend(`send ${topics.cmdBackbone}: ${payload}`, true, "send");
};

// ===== Matrix Functions =====
function createHeadMatrix() {
	const matrixEl = document.getElementById("headMatrix");
	if (!matrixEl) return;

	const yawMin = 10,
		yawMax = 170;
	const pitchMin = 45,
		pitchMax = 110;

	const yawSteps = [];
	const pitchSteps = [];
	for (let i = 0; i < 7; i++) {
		yawSteps.push(Math.round(yawMin + ((yawMax - yawMin) * i) / 6));
		pitchSteps.push(Math.round(pitchMin + ((pitchMax - pitchMin) * i) / 6));
	}

	for (let row = 0; row < 7; row++) {
		for (let col = 0; col < 7; col++) {
			const btn = document.createElement("button");
			btn.className = "btn head-matrix-btn";
			btn.style.cssText = "padding: 0; width: 40px; height: 40px; font-size: 10px; margin: 0";

			const yaw = yawSteps[6 - col];
			const pitch = pitchSteps[6 - row];

			btn.dataset.yaw = yaw;
			btn.dataset.pitch = pitch;

			if (row === 3 && col === 3) {
				btn.textContent = "C";
				btn.title = `Center (Yaw: ${yaw}°, Pitch: ${pitch}°)`;
			} else {
				btn.textContent = "•";
				btn.title = `Yaw: ${yaw}°, Pitch: ${pitch}°`;
			}

			btn.onclick = () => {
				if (!client) {
					logSend("mqtt not connected", false);
					return;
				}
				const time_ms = headMatrixTimeMs;
				const payload = JSON.stringify({
					type: "command",
					command: "set_joint",
					id: 1,
					angle: yaw,
					time_ms: time_ms,
					who: "frontend",
				});
				client.publish(topics.cmdBackbone, payload);
				logSend(`send ${topics.cmdBackbone}: ${payload}`, true, "send");

				const payload2 = JSON.stringify({
					type: "command",
					command: "set_joint",
					id: 2,
					angle: pitch,
					time_ms: time_ms,
					who: "frontend",
				});
				client.publish(topics.cmdBackbone, payload2);
				logSend(`send ${topics.cmdBackbone}: ${payload2}`, true, "send");
			};

			matrixEl.appendChild(btn);
		}
	}
}

function createWaistMatrix() {
	const matrixEl = document.getElementById("waistMatrix");
	if (!matrixEl) return;

	const waistMin = 30,
		waistMax = 150;

	const waistSteps = [];
	for (let i = 0; i < 7; i++) {
		waistSteps.push(Math.round(waistMin + ((waistMax - waistMin) * i) / 6));
	}

	for (let i = 0; i < 7; i++) {
		const btn = document.createElement("button");
		btn.className = "btn waist-matrix-btn";
		btn.style.cssText = "padding: 8px; width: 50px; height: 40px; font-size: 11px; margin: 0";

		const waist = waistSteps[6 - i];
		btn.dataset.waist = waist;

		if (i === 3) {
			btn.textContent = `C\n${waist}°`;
			btn.title = `Center (${waist}°)`;
		} else {
			btn.textContent = `${waist}°`;
			btn.title = `Waist: ${waist}°`;
		}

		btn.onclick = () => {
			if (!client) {
				logSend("mqtt not connected", false);
				return;
			}
			const time_ms = waistMatrixTimeMs;
			const payload = JSON.stringify({
				type: "command",
				command: "set_joint",
				id: 3,
				angle: waist,
				time_ms: time_ms,
				who: "frontend",
			});
			client.publish(topics.cmdBackbone, payload);
			logSend(`send ${topics.cmdBackbone}: ${payload}`, true, "send");
		};

		matrixEl.appendChild(btn);
	}
}

function updateMatrixHighlight() {
	const headBtns = document.querySelectorAll(".head-matrix-btn");
	let closestHeadBtn = null;
	let minHeadDist = Infinity;
	let previousActiveHeadBtn = null;

	headBtns.forEach((btn) => {
		const yaw = parseFloat(btn.dataset.yaw);
		const pitch = parseFloat(btn.dataset.pitch);
		const dist = Math.sqrt(Math.pow(yaw - currentBackboneAngles.neckYaw, 2) + Math.pow(pitch - currentBackboneAngles.neckPitch, 2));

		if (dist < minHeadDist) {
			minHeadDist = dist;
			closestHeadBtn = btn;
		}

		// Find previously active button
		if (btn.style.background === "rgb(16, 185, 129)" || btn.style.background === "#10b981") {
			previousActiveHeadBtn = btn;
		}

		btn.style.background = "";
		btn.style.borderColor = "";
		btn.style.color = "";
		btn.classList.remove("fadeout");
	});

	// Add fadeout to previous active if it's different from new active
	if (previousActiveHeadBtn && previousActiveHeadBtn !== closestHeadBtn) {
		previousActiveHeadBtn.classList.add("fadeout");
	}

	if (closestHeadBtn) {
		closestHeadBtn.style.background = "#10b981";
		closestHeadBtn.style.borderColor = "#059669";
		closestHeadBtn.style.color = "#fff";
		closestHeadBtn.classList.remove("fadeout");
	}

	const waistBtns = document.querySelectorAll(".waist-matrix-btn");
	let closestWaistBtn = null;
	let minWaistDist = Infinity;
	let previousActiveWaistBtn = null;

	waistBtns.forEach((btn) => {
		const waist = parseFloat(btn.dataset.waist);
		const dist = Math.abs(waist - currentBackboneAngles.waistYaw);

		if (dist < minWaistDist) {
			minWaistDist = dist;
			closestWaistBtn = btn;
		}

		// Find previously active button
		if (btn.style.background === "rgb(16, 185, 129)" || btn.style.background === "#10b981") {
			previousActiveWaistBtn = btn;
		}

		btn.style.background = "";
		btn.style.borderColor = "";
		btn.style.color = "";
		btn.classList.remove("fadeout");
	});

	// Add fadeout to previous active if it's different from new active
	if (previousActiveWaistBtn && previousActiveWaistBtn !== closestWaistBtn) {
		previousActiveWaistBtn.classList.add("fadeout");
	}

	if (closestWaistBtn) {
		closestWaistBtn.style.background = "#10b981";
		closestWaistBtn.style.borderColor = "#059669";
		closestWaistBtn.style.color = "#fff";
		closestWaistBtn.classList.remove("fadeout");
	}
}

// ===== Slider Functions =====
function bindSliders(prefix, rid) {
	for (let i = 1; i <= 6; i++) {
		const sEl = document.getElementById(`${prefix}_s${i}`);
		const svEl = document.getElementById(`${prefix}_sv${i}`);
		if (!sEl || !svEl) continue;
		sEl.addEventListener("pointerdown", () => sliderState[rid].dragging.add(i));
		sEl.addEventListener("pointerup", () => sliderState[rid].dragging.delete(i));
		sEl.addEventListener("pointercancel", () => sliderState[rid].dragging.delete(i));
		sEl.addEventListener("mouseleave", () => sliderState[rid].dragging.delete(i));

		sEl.addEventListener("input", () => {
			const angle = Math.max(0, Math.min(180, Number.parseInt(sEl.value, 10) || 0));
			svEl.textContent = String(angle);
			const key = i;
			const map = sliderState[rid].timers;
			if (map.has(key)) {
				clearTimeout(map.get(key));
			}
			const h = setTimeout(() => {
				const tEl = document.getElementById(`${prefix}_set_joint_ms`);
				const t = Math.max(0, Number.parseInt(tEl && tEl.value, 10) || 160);
				publishSetJoint(rid, i, angle, t);
				map.delete(key);
			}, 80);
			map.set(key, h);
		});
	}
}

// ===== Global Functions =====
globalThis.nudgeLeft = function (id, delta) {
	publishTo("robot_left", { type: "command", command: "nudge_joint", id, delta, who: "backend" });
};
globalThis.nudgeRight = function (id, delta) {
	publishTo("robot_right", { type: "command", command: "nudge_joint", id, delta, who: "backend" });
};

globalThis.applyAnglesLeft = function () {
	const vals = [];
	for (let i = 1; i <= 6; i++) {
		const raw = document.getElementById("l_i" + i).value;
		const v = Number.parseInt(raw, 10);
		vals.push(Number.isNaN(v) ? 0 : Math.max(0, Math.min(180, v)));
	}
	const tRaw = document.getElementById("l_set_joints_ms")?.value;
	const time_ms = Math.max(0, Number.parseInt(tRaw, 10) || 600);
	publishTo("robot_left", { type: "command", command: "set_joints", angles: vals, time_ms, who: "backend" });
};

globalThis.applyAnglesRight = function () {
	const vals = [];
	for (let i = 1; i <= 6; i++) {
		const raw = document.getElementById("r_i" + i).value;
		const v = Number.parseInt(raw, 10);
		vals.push(Number.isNaN(v) ? 0 : Math.max(0, Math.min(180, v)));
	}
	const tRaw = document.getElementById("r_set_joints_ms")?.value;
	const time_ms = Math.max(0, Number.parseInt(tRaw, 10) || 600);
	publishTo("robot_right", { type: "command", command: "set_joints", angles: vals, time_ms, who: "backend" });
};

// ===== Event Listeners =====
function initializeEventListeners() {
	// Clear buttons
	$("btnClearSend").onclick = () => (logSendEl.innerHTML = "");
	$("btnClearStatus").onclick = () => (logStatusEl.innerHTML = "");
	$("btnClearLeft").onclick = () => (logLeftEl.innerHTML = "");
	$("btnClearRight").onclick = () => (logRightEl.innerHTML = "");
	$("btnClearFrontend").onclick = () => (logFrontendEl.innerHTML = "");
	$("btnClearSpringBoot").onclick = () => (logSpringBootEl.innerHTML = "");

	// Connection buttons
	$("btnConnect").onclick = connect;
	$("btnDisconnect").onclick = disconnect;

	// Robot arm commands
	$("cmdStartTrack").onclick = () => publishBroadcast({ type: "command", command: "start_face_tracking", who: "backend" });
	$("cmdStopTrack").onclick = () => publishBroadcast({ type: "command", command: "stop_face_tracking", who: "backend" });
	$("cmdInit").onclick = () => publishBroadcast({ type: "command", command: "init_pose", who: "backend" });
	$("cmdHeart").onclick = () => publishBroadcast({ type: "command", command: "make_heart", who: "backend" });
	$("cmdHug").onclick = () => publishBroadcast({ type: "command", command: "make_hug", who: "backend" });
	$("cmdHello").onclick = () => publishBroadcast({ type: "command", command: "make_hello", who: "backend" });
	$("cmdHelloMini").onclick = () => publishBroadcast({ type: "command", command: "hello_mini", who: "backend" });
	$("cmdHandShake").onclick = () => publishBroadcast({ type: "command", command: "hand_shake", who: "backend" });
	$("cmdSalute").onclick = () => publishBroadcast({ type: "command", command: "salute", who: "backend" });
	$("cmdRobotLike").onclick = () => publishBroadcast({ type: "command", command: "robot_like", who: "backend" });
	$("cmdCheerUp").onclick = () => publishBroadcast({ type: "command", command: "cheer_up", who: "backend" });
	$("cmdDance").onclick = () => publishBroadcast({ type: "command", command: "dance", who: "backend" });
	$("cmdScissors").onclick = () => publishBroadcast({ type: "command", command: "scissors", who: "backend" });
	$("cmdRock").onclick = () => publishBroadcast({ type: "command", command: "rock", who: "backend" });
	$("cmdPaper").onclick = () => publishBroadcast({ type: "command", command: "paper", who: "backend" });
	$("cmdRSP").onclick = () => publishBroadcast({ type: "command", command: "rsp", who: "backend" });
	$("cmdGoodMorning").onclick = () => publishBroadcast({ type: "command", command: "good_morning", who: "backend" });
	$("cmdGoodNight").onclick = () => publishBroadcast({ type: "command", command: "good_night", who: "backend" });
	$("cmdHungry").onclick = () => publishBroadcast({ type: "command", command: "hungry", who: "backend" });
	$("cmdAteAll").onclick = () => publishBroadcast({ type: "command", command: "ate_all", who: "backend" });
	$("cmdRoar").onclick = () => publishBroadcast({ type: "command", command: "tiger_roar", who: "backend" });
	$("cmdLookingCenter").onclick = () => publishBroadcast({ type: "command", command: "looking_center", who: "backend" });
	$("cmdLookingCenterEnd").onclick = () => publishBroadcast({ type: "command", command: "looking_center_end", who: "backend" });
	$("cmdCallTori").onclick = () => publishBroadcast({ type: "command", command: "call_tori", who: "backend" });
	$("cmdStartFollow").onclick = () => {
		const tRaw = document.getElementById("r_set_joint_ms")?.value;
		const time_ms = Math.max(0, Number.parseInt(tRaw, 10) || 160);
		publishBroadcast({ type: "command", command: "start_follow", leader: "robot_left", follower: "robot_right", time_ms, who: "backend" });
	};
	$("cmdEndFollow").onclick = () => publishBroadcast({ type: "command", command: "end_follow", who: "backend" });

	// Torque control
	const sendTorqueCommand = (rid, enable) => {
		const command = enable ? "torque_on" : "torque_off";
		publishTo(rid, { type: "command", command, who: "frontend" });
	};
	$("torqueLeftOn").onclick = () => sendTorqueCommand("robot_left", true);
	$("torqueLeftOff").onclick = () => sendTorqueCommand("robot_left", false);
	$("torqueRightOn").onclick = () => sendTorqueCommand("robot_right", true);
	$("torqueRightOff").onclick = () => sendTorqueCommand("robot_right", false);

	// Natural sway
	$("btnStartNaturalSway").onclick = () => {
		publishBroadcast({ type: "command", command: "start_natural_sway", who: "backend" });
		logSend("send command: start_natural_sway", true, "send");
	};
	$("btnStopNaturalSway").onclick = () => {
		publishBroadcast({ type: "command", command: "stop_natural_sway", who: "backend" });
		logSend("send command: stop_natural_sway", true, "send");
	};

	// Idle movement control (백본)
	$("btnIdleOn").onclick = () => {
		publishBackbone({ type: "command", command: "idle_on", who: "backend" });
		logSend("send command to backbone: idle_on", true, "send");
		const statusEl = $("idleStatus");
		statusEl.textContent = "ON";
		statusEl.style.background = "#d1fae5";
		statusEl.style.color = "#059669";
		statusEl.style.borderColor = "#a7f3d0";
	};
	$("btnIdleOff").onclick = () => {
		publishBackbone({ type: "command", command: "idle_off", who: "backend" });
		logSend("send command to backbone: idle_off", true, "send");
		const statusEl = $("idleStatus");
		statusEl.textContent = "OFF";
		statusEl.style.background = "#fef2f2";
		statusEl.style.color = "#dc2626";
		statusEl.style.borderColor = "#fecaca";
	};
	$("btnForceIdle").onclick = () => {
		publishBackbone({ type: "command", command: "force_idle", who: "backend" });
		logSend("send command to backbone: force_idle", true, "send");
		const statusEl = $("idleStatus");
		statusEl.textContent = "ON";
		statusEl.style.background = "#d1fae5";
		statusEl.style.color = "#059669";
		statusEl.style.borderColor = "#a7f3d0";
	};

	// Custom command
	$("btnSendCustomCommand").onclick = () => {
		const customCmd = $("customCommandInput").value.trim();
		if (!customCmd) {
			logSend("error: custom command is empty", false);
			return;
		}
		publishBroadcast({ type: "command", command: customCmd, who: "backend" });
		logSend("send custom command: " + customCmd, true, "send");
	};
	$("customCommandInput").addEventListener("keypress", (e) => {
		if (e.key === "Enter") {
			$("btnSendCustomCommand").click();
		}
	});

	// Custom MQTT message
	$("btnSendCustomMqtt").onclick = () => {
		const jsonText = $("customMqttJson").value.trim();
		if (!jsonText) {
			logSend("error: JSON payload is empty", false);
			return;
		}
		let payload;
		try {
			payload = JSON.parse(jsonText);
		} catch (e) {
			logSend("error: invalid JSON - " + e.message, false);
			return;
		}
		const selectedTopic = document.querySelector('input[name="customTopic"]:checked')?.value || "cmdAll";
		if (!client) {
			logSend("mqtt not connected", false);
			return;
		}
		let targetTopic;
		switch (selectedTopic) {
			case "cmdAll":
				targetTopic = topics.cmdAll;
				break;
			case "cmdLeft":
				targetTopic = topics.cmdForRobot("robot_left");
				break;
			case "cmdRight":
				targetTopic = topics.cmdForRobot("robot_right");
				break;
			case "cmdBackbone":
				targetTopic = topics.cmdBackbone;
				break;
			case "joint":
				targetTopic = topics.joint;
				break;
			case "event":
				targetTopic = topics.event;
				break;
			default:
				logSend("error: unknown topic selection", false);
				return;
		}
		try {
			const payloadStr = JSON.stringify(payload);
			client.publish(targetTopic, payloadStr);
			logSend(`send ${targetTopic}: ${payloadStr}`, true, "send");
		} catch (e) {
			logSend("publish error: " + e.message, false);
		}
	};

	// Send text commands
	$("sendGoodMorning").onclick = () => sendText("good_morning");
	$("sendDoExercise").onclick = () => sendText("do_exercise");
	$("sendMakeHug").onclick = () => sendText("make_hug");

	// Matrix time inputs
	$("headMatrixTime").addEventListener("input", (e) => {
		headMatrixTimeMs = Math.max(0, Number.parseInt(e.target.value, 10) || 1000);
	});
	$("waistMatrixTime").addEventListener("input", (e) => {
		waistMatrixTimeMs = Math.max(0, Number.parseInt(e.target.value, 10) || 1000);
	});
}

// ===== Tab Navigation =====
function initTabNavigation() {
	const tabButtons = document.querySelectorAll(".tab-btn");
	const tabContents = document.querySelectorAll(".tab-content");

	tabButtons.forEach((btn) => {
		btn.addEventListener("click", () => {
			const targetTab = btn.getAttribute("data-tab");

			// Remove active class from all buttons and contents
			tabButtons.forEach((b) => b.classList.remove("active"));
			tabContents.forEach((c) => c.classList.remove("active"));

			// Add active class to clicked button and corresponding content
			btn.classList.add("active");
			const targetContent = document.querySelector(`.tab-content[data-tab="${targetTab}"]`);
			if (targetContent) {
				targetContent.classList.add("active");
			}
		});
	});
}

// ===== Initialize =====
document.addEventListener("DOMContentLoaded", () => {
	loadConfig();
	initializeEventListeners();
	bindSliders("l", "robot_left");
	bindSliders("r", "robot_right");
	createHeadMatrix();
	createWaistMatrix();
	updateMatrixHighlight();
	initTabNavigation();
});
