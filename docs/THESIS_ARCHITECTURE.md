# Secure Digital-Twin G-code Transfer and Anomaly Detection

## System objective

The system transfers G-code from a Digital Twin (DT) domain to an Additive Manufacturing (AM) domain while providing identity-based authorization, confidentiality, integrity, provenance, and layer-wise anomaly detection. A UUID identifies each new transfer transaction independently of wall-clock time.

## Current architecture

```mermaid
flowchart LR
    U[React UI / DT Client] -->|JWT + G-code| B[DT Backend :5000]
    B -->|plaintext G-code before encryption| M[Anomaly Service :5004]
    M -->|layer labels and scores| B
    B -->|encrypt_bundle; CP-ABE policy| C[CP-ABE Service :5001]
    C -->|AES-GCM ciphertext bundle| B
    B -->|encrypted bundle| I[Pinata / IPFS]
    B -->|UUID, CID, owner| F[Hyperledger Fabric API :3000]
    F --> L[(Fabric ledger/world state)]
    B -->|bundle + UUID metadata| A[AM Receiver :5002]
    A -->|QueryMetadata UUID| F
    A -->|fetch by on-chain CID| I
    A -->|verified bundle| C
    C -->|authorized plaintext| A
    A -->|accept or reject| P[Manufacturing boundary]
    B --> D[(MongoDB :27017)]
    C --> D
```

## Processing order and trust boundaries

The DT backend performs anomaly analysis before encryption. An anomalous file is rejected before consuming CP-ABE, IPFS, Fabric, and AM-transfer resources. Accepted analysis results are stored with the MongoDB upload metadata.

The AM receiver is the final trust boundary. Operations occur in this order:

1. Receive the encrypted bundle and UUID transaction metadata.
2. Query Fabric using `GET /query_metadata/:transactionID`.
3. Compare UUID, IPFS CID, and owner with the received metadata.
4. Fetch the encrypted object using the CID returned by Fabric.
5. Compare the received object with the IPFS object using SHA-256.
6. Submit the verified bundle to CP-ABE decryption as `AM_User`.
7. AES-GCM authenticates the ciphertext during decryption.
8. Verify the plaintext SHA-256 stored inside the authenticated bundle.
9. Accept the authenticated plaintext at the manufacturing boundary.

The anomaly model sees plaintext only inside the DT domain. AM independently verifies provenance and cryptographic integrity, but currently trusts the DT-side anomaly decision.

## Components and features

| Component | Port | Current responsibility |
|---|---:|---|
| React frontend | 3000/3001 | Login, upload, list and send G-code |
| DT backend | 5000 | JWT enforcement, pre-encryption ML gate, UUID creation, orchestration and Mongo metadata |
| CP-ABE service | 5001 | AC17 CP-ABE key wrapping and streaming AES-GCM bundles |
| AM receiver | 5002 | Fabric verification, IPFS comparison and decryption |
| Anomaly service | 5004 | Layer feature extraction and multi-label model inference |
| MongoDB | 27017 | Users, G-code metadata, CP-ABE keys and audit records |
| Pinata/IPFS | external | Content-addressed encrypted-bundle storage |
| Fabric API | 3000 | `StoreMetadata` and `QueryMetadata` ledger access |
| Fabric network | containers | Permissioned ledger and world-state consensus |

## Cryptographic bundle

The `cpabe-bundle-v1` ZIP container includes:

- AES-GCM ciphertext;
- IV and authentication tag;
- CP-ABE encrypted shared secret;
- access policy;
- original filename;
- ciphertext SHA-256;
- plaintext SHA-256.

The AES key is not stored in the bundle. It is derived from a random pairing-group secret protected by CP-ABE.

Current policy:

```text
((AM and Zone1) and (accesslevel5 and DefaultPrinter))
```

The AC17 policy parser normalizes policy leaves to uppercase. User keys must therefore contain:

```text
AM, ZONE1, ACCESSLEVEL5, DEFAULTPRINTER
```

## Anomaly model contract

Place the trained artifacts at:

```text
ml-anomaly-detection/Models/model_best.keras
ml-anomaly-detection/Models/model.metadata.json
```

The metadata must correspond to the checkpoint and contain the training feature scale, feature dimension, attack labels, focal-loss alpha vector, binary threshold, and per-label thresholds.

Detected labels currently supported by the training repository:

- filament cavity;
- filament density;
- filament state;
- fan speed;
- bed temperature;
- nozzle temperature;
- Z-profile.

The service extracts a variable-length 14-feature command sequence for every recognized Cura/Prusa layer and returns per-layer scores and labels.

## Runtime modes

During integration, ML can be fail-open:

```powershell
$env:ANOMALY_REQUIRED="false"
```

For defense experiments, use fail-closed mode:

```powershell
$env:ANOMALY_REQUIRED="true"
```

In fail-closed mode, a missing model, unavailable ML service, extraction error, or inference error prevents manufacturing acceptance.

## Structured logs

Important log prefixes are:

```text
[BLOCKCHAIN_AUDIT]       Backend ledger store/read events
[AM_BLOCKCHAIN_AUDIT]    AM-side provenance verification
[DT_ANOMALY_AUDIT]       DT-side pre-encryption inference decision
```

Every new upload uses a UUID `transaction_id`. Every send uses an additional UUID `request_id`. These identifiers should be used to correlate backend, Fabric, AM, crypto and anomaly-service logs.

## Defense experiment procedure

1. Record Git commit IDs, model checksum, metadata checksum, random seed and environment versions.
2. Start MongoDB, Fabric network/API, CP-ABE, anomaly service, AM, backend and frontend.
3. Confirm all health endpoints and capture their startup logs.
4. Upload a benign G-code file and record UUID, CID and Fabric query response.
5. Send it and retain AM blockchain and anomaly audit events.
6. Repeat for each single attack and concurrent-attack combination; rejected files should produce no IPFS or Fabric transaction.
7. Measure encryption, IPFS, ledger commit/query, decryption, feature extraction and inference latency separately.
8. Record per-layer predictions, false positives, false negatives, end-to-end acceptance and rejection.
9. Run tampering experiments for CID, owner, transaction UUID, encrypted bytes and CP-ABE attributes.
10. Repeat across seeds/checkpoints and report confidence intervals rather than one run.

The executable runner and command examples are in `experiments/README.md`.

### Measurement definitions

- **Upload latency:** client time from multipart submission until DT response.
- **Send latency:** client time from send request through AM response.
- **Stage latency:** service-side monotonic duration for ML, CP-ABE, IPFS, Fabric, AM verification and decryption.
- **Throughput:** completed submitted G-codes divided by experiment wall-clock seconds. Always report concurrency and file-size distribution.
- **Operational failure:** failure unrelated to the expected anomaly decision, such as unavailable services, credentials, timeouts or malformed data.
- **True positive:** known injected malicious G-code rejected by the ML gate.
- **False negative:** known injected malicious G-code accepted by the ML gate.
- **False positive:** known benign G-code rejected by the ML gate.
- **True negative:** known benign G-code accepted by the ML gate.
- **Tamper detection:** AM returns `403` after a bit-modified bundle fails comparison with the IPFS object identified by Fabric.

Server events are stored in `DigitalTwin.ExperimentEvents`. The protected endpoint `GET /experiments/<experiment_id>/summary` calculates stage counts, failures, latency summaries and observed operation throughput.

## Current limitations

1. The trained model and matching metadata are not present, so inference accuracy is not yet testable.
2. Feature extraction depends on Cura or Prusa layer comments; unsupported slicers may produce no layers.
3. Model validity is limited to the training distribution, printer configuration, slicers, materials and attacks represented in the dataset.
4. Attention weights are diagnostic and must not be presented as causal explanations.
5. The current React UI does not visualize per-layer anomaly results or Fabric audit history.
6. Pinata is an external availability and credential dependency.
7. Fabric uses an administrative wallet identity in the current API; production deployments need per-service identities and least privilege.
8. CP-ABE key records historically contain duplicates. Bundle decryption currently tries the user's keys; key versioning and revocation are not implemented.
9. JWT secrets and Pinata credentials are environment-managed but no secrets manager is configured.
10. Flask development servers are not suitable for production or performance claims.
11. The AM receiver writes decrypted G-code to disk; secure deletion and encrypted-at-rest storage are not implemented.
12. A successful anomaly result is a statistical decision, not proof that the G-code is safe.
13. No physical printer interlock is implemented; the current manufacturing boundary is a software acceptance decision.
14. End-to-end tests and controlled experiment fixtures still need to be added after the model is supplied.
15. AM currently trusts the DT-side anomaly result; the result is stored in MongoDB but is not signed or committed to Fabric.
16. The measured DT-to-AM transport is currently synchronous HTTP. RabbitMQ/AMQPS remains a proposed event-driven extension and must be benchmarked as a separate transport condition rather than mixed into HTTP results.
