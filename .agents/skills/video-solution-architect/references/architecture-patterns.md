# Reference Patterns

## Canonical zones

Sources | Edge / AI Runtime | Media Distribution | Backend / Storage | Applications / External Systems | Control Plane | Cross-Cutting Management

## Canonical paths

- Video: RTSP/RTP -> edge processing -> media ingest/router -> WebRTC or HLS/DASH; recording via S3-compatible object storage.
- Metadata/events: AI runtime -> JSON/Protobuf -> MQTT/TLS or HTTPS -> event bus -> metadata store and external consumers.
- Control/configuration: application/control plane -> HTTPS/gRPC -> MQTT/TLS -> edge/device/model runtime.
- Storage/playback: recorder -> object storage; metadata index -> API query -> signed playback URL or HLS/DASH.

## Common decisions to surface

Inference placement, edge offline buffering, event ordering and deduplication, stream fan-out, transcoding cost, timestamp synchronization, retention, tenant isolation, RTO/RPO, model rollout, and external integration contracts.
