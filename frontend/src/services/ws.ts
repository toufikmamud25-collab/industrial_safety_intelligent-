import { WS_BASE } from "./api";

const candidates = (plantId: string) => [
  `${WS_BASE}/ws/plant/${plantId}`,
  `${WS_BASE}/ws/${plantId}`,
  `${WS_BASE}/api/ws/plant/${plantId}`,
];

export class PlantSocket {
  private socket?: WebSocket;
  private stopped = false;
  private retry = 0;
  private candidateIndex = 0;
  private heartbeat?: number;

  constructor(
    private plantId: string,
    private onMessage: (data: unknown) => void,
    private onStatus: (connected: boolean, endpoint?: string) => void,
  ) {}

  start() {
    this.stopped = false;
    this.connect();
  }

  stop() {
    this.stopped = true;
    if (this.heartbeat) window.clearInterval(this.heartbeat);
    this.socket?.close();
  }

  private connect() {
    if (this.stopped) return;
    const endpoints = candidates(this.plantId);
    const endpoint = endpoints[this.candidateIndex % endpoints.length];

    try {
      this.socket = new WebSocket(endpoint);
    } catch {
      this.rotateAndRetry();
      return;
    }

    this.socket.onopen = () => {
      this.retry = 0;
      this.onStatus(true, endpoint);
      this.heartbeat = window.setInterval(() => {
        if (this.socket?.readyState === WebSocket.OPEN) this.socket.send("ping");
      }, 12000);
    };

    this.socket.onmessage = (event) => {
      try {
        this.onMessage(JSON.parse(event.data));
      } catch {
        // Ignore non-JSON heartbeat responses.
      }
    };

    this.socket.onerror = () => this.socket?.close();

    this.socket.onclose = () => {
      this.onStatus(false, endpoint);
      if (this.heartbeat) window.clearInterval(this.heartbeat);
      this.rotateAndRetry();
    };
  }

  private rotateAndRetry() {
    if (this.stopped) return;
    this.candidateIndex += 1;
    const delay = Math.min(8000, 700 * 2 ** Math.min(this.retry++, 4));
    window.setTimeout(() => this.connect(), delay);
  }
}
