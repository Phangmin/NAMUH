import React, { useEffect, useRef, useState, useCallback } from "react";
import mqtt, { MqttClient } from "mqtt";

type LogEntry = {
    ts: string;
    topic: string;
    payload: string;
    parsed?: any;
};

const brokerUrl = import.meta.env.VITE_MQTT_BROKER_URL || "wss://buriburi.monster:9001";
const username = import.meta.env.VITE_MQTT_USERNAME;
const password = import.meta.env.VITE_MQTT_PASSWORD;

const baseTopic = "buriburi";
const MAX_LOG = 500;

const TOPICS = {
    SEND_ALL: `${baseTopic}/robot/all/command`,
    JOINT: `${baseTopic}/robot/joint`,
    EVENT: `${baseTopic}/robot/event`,
    RX: `${baseTopic}/robot/rx`,
};

export default function MqttPanel() {
    const [connected, setConnected] = useState(false);
    const clientRef = useRef<MqttClient | null>(null);

    const [sendLog, setSendLog] = useState<LogEntry[]>([]);
    const [statusLog, setStatusLog] = useState<LogEntry[]>([]);
    const [frontLog, setFrontLog] = useState<LogEntry[]>([]);

    const now = () => new Date().toLocaleString();

    const push = useCallback((setter: React.Dispatch<React.SetStateAction<LogEntry[]>>, entry: LogEntry) => {
        setter((prev: LogEntry[]) => [entry, ...prev].slice(0, MAX_LOG));
    }, []);

    const handleIncoming = useCallback((topic: string, payloadRaw: string) => {
        let parsed;
        try {
            parsed = JSON.parse(payloadRaw);
        } catch {}

        const entry: LogEntry = { ts: now(), topic, payload: payloadRaw, parsed };

        if (topic.includes("/joint")) {
            push(setFrontLog, entry);
        } else if (topic.includes("/event")) {
            push(setStatusLog, entry);
        } else if (topic.includes("/command")) {
            push(setSendLog, entry);
        } else {
            push(setStatusLog, entry);
        }
    }, [push]);

    useEffect(() => {
        const clientId = `frontend-web-${Math.random().toString(16).substr(2, 8)}`;
        
        const client = mqtt.connect(brokerUrl, {
            clientId: clientId,
            reconnectPeriod: 2000,
            clean: true,
            username: username,
            password: password,
        });

        clientRef.current = client;

        client.on("connect", () => {
            setConnected(true);
            const topics = [TOPICS.SEND_ALL, TOPICS.JOINT, TOPICS.EVENT];
            
            client.subscribe(topics, { qos: 0 }, (err) => {
                if (err) {
                    push(setStatusLog, {
                        ts: now(),
                        topic: "mqtt/error",
                        payload: `Subscription failed: ${err.message}`,
                    });
                } else {
                    push(setStatusLog, {
                        ts: now(),
                        topic: "mqtt",
                        payload: `connected to ${brokerUrl}. Client: ${clientId}. Subscribed.`,
                    });
                }
            });
            
            client.publish(TOPICS.RX, JSON.stringify({ type: "hello", ts: Date.now() }));
        });

        client.on("reconnect", () => {
            setConnected(false);
            push(setStatusLog, { ts: now(), topic: "mqtt", payload: "reconnecting..." });
        });
        
        client.on("close", () => {
            setConnected(false);
            push(setStatusLog, { 
                ts: now(), 
                topic: "mqtt", 
                payload: `disconnected. Client ID: ${clientId}`,
            });
        });
        
        client.on("error", (err) => {
            console.error("MQTT Connection Error Details:", err);
            push(setStatusLog, { ts: now(), topic: "mqtt/error", payload: `Error occurred: ${String(err)}` });
            if (clientRef.current && clientRef.current.disconnected) {
                setConnected(false);
            }
        });

        client.on("message", (topic, buf) => {
            handleIncoming(topic, buf.toString());
        });

        return () => {
            if (clientRef.current) {
                client.end(true);
                clientRef.current = null;
            }
        };
    }, [push, handleIncoming]);

    // const handlePublish = (topic: string, message: object) => {
    //     const client = clientRef.current;
    //     if (client && client.connected) {
    //         const payloadStr = JSON.stringify(message); 
            
    //         client.publish(topic, payloadStr);

    //         push(setSendLog, { 
    //             ts: now(), 
    //             topic: `[TX] ${topic}`, 
    //             payload: payloadStr, 
    //             parsed: message 
    //         });
    //     } else {
    //         push(setStatusLog, { 
    //             ts: now(), 
    //             topic: "mqtt/warn", 
    //             payload: "Client not connected. Cannot publish.",
    //         });
    //     }
    // };

    const LogBox = ({
        title,
        logs,
        onClear,
    }: {
        title: string;
        logs: LogEntry[];
        onClear: () => void;
    }) => (
        <div className="border border-gray-700 rounded-lg flex flex-col h-[40vh] overflow-hidden">
            <div className="flex items-center justify-between p-2 border-b border-gray-700">
                <span className="">{title}</span>
                <button 
                    onClick={onClear} 
                    className="bg-gray-800 rounded-sm text-xs text-gray-500 hover:text-red-500 p-1"
                >
                    Clear
                </button>
            </div>
            
            <div className="p-1 font-mono text-sm overflow-y-auto">
                {logs.length === 0 ? (
                    <div className="text-gray-400 italic text-xs p-1">no messages</div>
                ) : (
                    logs.map((l, idx) => (
                        <div key={idx} className="p-1 mb-2">
                            <div className="text-[10px]">
                                {l.ts}
                            </div>
                            
                            <div className="text-[10px] text-gray-500 mb-1">
                                {l.topic}
                            </div>
                            
                            <div className="bg-green-50/20 text-[#4dff8c] text-xs p-1 rounded break-all">
                                <p className="text-[11px] break-all">
                                    {l.payload}
                                </p>
                            </div>
                        </div>
                    ))
                )}
            </div>
        </div>
    );

    return (
        <div className="h-full">
            <div className="flex items-center mb-3 gap-3">
                <h1 className="text-xl">Log Panel</h1>
                <span
                    className={
                        "px-3 py-1 text-xs rounded-full font-medium " +
                        (connected
                            ? "bg-green-200 text-green-900"
                            : "bg-red-200 text-red-900")
                    }
                >
                    {connected ? "CONNECTED" : "DISCONNECTED"}
                </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <LogBox 
                    title={`Send Backend`} 
                    logs={sendLog} 
                    onClear={() => setSendLog([])} 
                />
                <LogBox 
                    title={`Status`} 
                    logs={statusLog} 
                    onClear={() => setStatusLog([])} 
                />
                <LogBox 
                    title={`Recv FrontEnd (joint)`} 
                    logs={frontLog} 
                    onClear={() => setFrontLog([])} 
                />
            </div>
        </div>
    );
}