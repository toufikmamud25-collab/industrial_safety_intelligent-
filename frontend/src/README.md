# Professional SCADA Frontend Replacement

Replace your existing `src` directory with this folder.

Install dependencies:

```bash
npm install axios zustand lucide-react
```

Create `.env`:

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

Expected backend routes:

- `GET /api/simulation/state`
- `POST /api/simulation/start`
- `POST /api/simulation/pause`
- `POST /api/simulation/reset`
- `POST /api/simulation/inject`
- `POST /api/rag/query`
- WebSocket candidates:
  - `/ws/plant/PLANT-001`
  - `/ws/PLANT-001`
  - `/api/ws/plant/PLANT-001`

The frontend automatically falls back to HTTP polling every 2.5 seconds when WebSocket is unavailable.

Important design fix:
Backend coordinates are not used directly for the plant layout. Zones are mapped into stable industrial layout slots, and workers are placed relative to their assigned zones. This prevents every zone and worker from overlapping in the upper-left corner.
