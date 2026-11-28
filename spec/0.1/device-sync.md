# Encrypted device sync binding

This working document describes the reference owner client and relay. A vault can participate in the aVault agent protocol without supporting this extension. Agent tokens and account sessions grant no access to these endpoints.

## Encoding and identities

Use HTTPS and UTF-8 JSON. In this binding, hash means SHA-256 of the UTF-8 bytes produced by ECMAScript `JSON.stringify`. Preserve member insertion order when verifying an incoming object or hashing a received signed envelope. Use unpadded base64url for digests, signatures, keys and encrypted fields. The signing key is an Ed25519 DER SubjectPublicKeyInfo. The box key is a 65-byte uncompressed P-256 point.

A signed object is emitted in order as `{payload, issued_at, nonce, public_key, signature}`. The signature covers the JSON array `["avault-owner-1", origin, purpose, issued_at, nonce, payload]`. The timestamp is Unix milliseconds and the nonce is 32 random bytes. For a relay request, purpose is its absolute path on the provider. The relay accepts a 60-second clock window and consumes each device nonce once. For a detached signed object, purpose is `avault-sync/1/` followed by its kind. Both the agent and the browser account are outside this exchange.

## Pair and manage devices

The group identifier is the hash of `["avault-detail-sync/1", origin, managerPublicKey]`. Each device generates and retains its own box private key. The manager must already be linked to a provider account to create the group. The two human-verified codes are `av1.` followed by the base64url representation of the UTF-8 signed object. Both expire in ten minutes.

- The joining device signs an `invite` carrying `{box}`. On the managing device compare the first 24 hex characters of the SHA-256 hash of the entire signed invitation against the code displayed on the joining device. Display six groups of four characters.
- The manager signs a `roster` carrying `{group,epoch,members}`. Members are ordered pairs of properties `{sign,box}`. The manager occupies the first entry. Signing and encryption keys must each be unique across the group. The first epoch is 1. Subsequent membership changes take the revision number of the replacement snapshot.
- After the relay accepts that snapshot, the manager signs an `admit` carrying `{invite,revision,head,epoch,roster}`. The invite, head and roster fields are hashes of the corresponding signed objects. The joining device verifies its own invitation digest and obtains the managing public key from the signed approval. Compare the first 24 hex characters of the hash of `[origin,managerPublicKey]` on both devices before trusting this key.

## Snapshot

Use HPKE suite IDs 0x0010, 0x0001 and 0x0002 in base mode. For each snapshot generate a new random 32-byte content key and 12-byte AES-GCM nonce. The associated-data and HPKE info value is UTF-8 JSON of `["avault-detail-sync/1",origin,rosterDigest,revision,previous]`. Encrypt a JSON object with `items` and `receipts`. Each item has an opaque ID, label, type and JSON value. The receipts object maps each current writer’s signing key to its latest random UUID upload identifier. Preserve other current members’ receipts. Remove entries for departed members. Send zero or more items in a complete snapshot.

Encode content ciphertext as nonce, 16-byte GCM tag, then encrypted bytes, all concatenated and base64url encoded. For each roster member, HPKE-seal the same content key to its box public key, with its base64url signing-key string as UTF-8 associated data. Store the resulting `{enc,key}` in roster order, where key holds the HPKE ciphertext. An authorized writer signs the `snapshot` payload `{roster,revision,previous,ciphertext,envelopes}`. The first revision is 1 and its previous digest is null. All later revisions increment by one and bind the digest of the previous signed head. A bundle consists of the signed roster and signed head.

## Relay

| POST endpoint | Signed request payload | Result |
| --- | --- | --- |
| `/owner/sync/read` | `{group,known?}` where known is a cached head digest | `{bundle}`, or `{unchanged:true}` for the same digest |
| `/owner/sync/write` | `{group,bundle}` | `{head}` carrying the accepted signed-head digest |

The relay authenticates the request signer, checks read and write membership and verifies both detached signatures. Compare the proposed parent and revision against current values in one transaction. Accept a membership change only from the managing identity and with a fresh epoch. Creation starts with the manager as sole member. A repeated write with the current identical head succeeds. A stale write returns HTTP 409. Denied membership returns HTTP 403 and an unknown group returns HTTP 404. The implementation accepts at most 12 members, 10,000 items, 16 MiB of encrypted-content plaintext and 24 MiB per write request.

Clients independently verify the signed roster against the pinned managing key and verify the head signature, membership, epoch and revision. Apply fetched detail changes and their baseline atomically. Preserve both versions when a concurrent edit or deletion conflicts. Retain a local encrypted journal until the result of an uncertain upload can be established. The reference client checks its remembered checkpoint as described in the [security design](../../SYSTEM.md#encrypted-device-sync-in-the-reference-client). The relay can withhold a newer checkpoint from a device that has never observed it.

### Joining from Android

The Android owner app implements the member role. Its managing Mac creates the group and controls membership and recovery. The phone checks for changes while unlocked on its details screen or when the owner selects **Sync now**. It supports the reference vault’s ten saved-detail types. If a remote snapshot contains an unsupported detail, it leaves the local vault and relay snapshot intact. The owner can continue on a client that supports that type.

The Android client retains an encrypted manifest of detail digests for its last merge. Before upload it persists the proposed manifest and writer receipt in the same transaction as local changes. After an interrupted write, a later authenticated snapshot carrying that receipt establishes which manifest to use as the merge baseline. Conflicting edits and deletions require an explicit choice. Independent implementations may use different local storage strategies.

## Optional managing-device recovery

An owner can opt in while the manager is available. This extension adds an optional final `recovery` property to the signed roster payload. An older implementation that expects the original three properties must reject this roster. Upgrade group members before enabling recovery. The agent protocol and its tokens are independent of this extension.

### Offline key and public descriptor

The offline secret is 32 uniformly random bytes, represented as canonical unpadded base64url. Decode it locally. Compute `salt = SHA256(UTF8(JSON.stringify(["avault-manager-recovery/1", origin, managerPublicKey])))`. Use HKDF-SHA256 with this salt and the decoded secret as input key material. Derive 32 bytes for each of the UTF-8 info strings `snapshot recipient` and `manager replacement signature`. Apply `DHKEM(P-256, HKDF-SHA256).DeriveKeyPair` separately to each of the two outputs. Encode the first public key as an uncompressed P-256 point and the second as a DER SubjectPublicKeyInfo for named curve P-256. The resulting descriptor is `{box,proof}`, with both values base64url encoded. Keep both private keys local. [HKDF, RFC 5869](https://www.rfc-editor.org/rfc/rfc5869) · [HPKE key derivation, RFC 9180 §7.1.3](https://www.rfc-editor.org/rfc/rfc9180#section-7.1.3)

Append a final HPKE envelope after the member envelopes. Use the recovery `box` as the recipient public key and UTF-8 `recovery/` concatenated with the exact `proof` string as recipient associated data. Use the ordinary snapshot info and content key. The recovery recipient never signs ordinary snapshots. Check that its `box` is distinct from every member. Enabling, disabling and rotating this descriptor require a manager-signed membership update and full re-encryption. Every subsequent writer must honor the accepted roster.

### Replace an offline recovery key

An owner who still controls the managing device can replace a lost offline key locally. The device authenticates the owner and lets them save the replacement. For a group with recovery enabled, the manager publishes a signed roster with the new public descriptor and a freshly encrypted snapshot through the ordinary sync write. Existing member devices retain their membership and can use the updated snapshot. A group without a recovery recipient stays unenrolled.

Local activation and the provider’s acknowledgment can occur at different times. Keep the desired public descriptor available across restart and reconcile the latest signed roster after an interrupted write. An acknowledgment for an earlier descriptor cannot finish a newer replacement. Before reporting that remote recovery changed, verify that the accepted roster carries the expected descriptor. Previously retained snapshots remain readable using the keys that protected them.

### Replace the managing identity

| Endpoint | Authorization and input | Successful response |
| --- | --- | --- |
| `POST /account/device-recovery` | Same-origin browser request with a provider account session authenticated within five minutes. Use `Accept: application/json` for JSON. | `{recovery_url,account_fingerprint,owner_app_url}` |
| `POST /owner/recovery/read` | New device signs `{ticket}` inside the ordinary owner request envelope. | `{account,manager,bundle}` where `account` is the fingerprint shown to the signed-in browser. |
| `POST /owner/recovery/replace` | New device signs `{ticket,old_group,old_head,bundle,signature}`. The bundle belongs to the new group, and `signature` is the old offline key’s approval. | `{head}` containing the accepted new head digest. |

The invitation is an HTTPS URL with path `/recover-device/` plus a base64url ticket of 32 random bytes. Its lifetime is five minutes. Bind it to the account and current session, store only its digest, and invalidate the previous ticket when issuing a new one. Reading the encrypted snapshot leaves the ticket usable for confirmation. Destroy it on successful replacement. Browser logout or session expiry also prevents a new commit. Browsers and agent hosts must never receive either offline key.

The replacement app verifies both signed objects, the manager’s group identity, and the original key’s derived descriptor. It opens the recovery envelope, verifies the decrypted snapshot, and obtains explicit owner confirmation of the provider, browser account fingerprint, detail count and effects. Generate fresh device keys and use the replacement installation’s distinct new offline key to form the new descriptor. Create a group at revision and epoch 1 with a null parent, the replacement manager as its sole member and the recovered details in a fresh ciphertext. Sign this transcript with the former offline proof key using ECDSA P-256 and SHA-256 over compact UTF-8 JSON. Encode the 64-byte IEEE P1363 signature (`r || s`) as base64url.

```json
["avault-manager-replacement/1","<origin>","<account fingerprint>","<ticket>","<old group>","<old signed head digest>","<new manager signing public key>","<new signed head digest>"]
```

In one transaction the provider must match the current source group and head, verify the proof, authenticate the new signer, verify the new bundle, require a fresh offline recipient and reject a new manager already in the group, already linked or retired. Link the same account to the new manager, retire the old group and signing identity, revoke pending pairings and agent connections of both managing identities, and invalidate account sessions, linking invitations and recovery tickets. Preserve a commitment to the exact accepted payload and signer so a newly authenticated device envelope with an identical committed payload receives the original head after a lost response. Keep this receipt available after ticket consumption. Reject malformed input with HTTP 400, an invalid proof with 403, a competing or superseded replacement with 409, or an expired invitation with 410. Retry a stale proposal by fetching a fresh invitation and snapshot.

A relay restoring an older primary MUST preserve acknowledged membership changes, recovery-descriptor rotations, and manager retirements through its advertised recovery point. Before resuming access it MUST establish a trusted current head for each group or keep access disabled. The reference provider independently checkpoints the signed encrypted snapshot and checks it during restore. An independent implementation may use a different durable store. A new installation lacks an earlier trusted checkpoint for the former group. A malicious relay can withhold a newer authentic snapshot. Prior devices can retain downloaded plaintext, and a retained historical ciphertext remains decryptable with the matching historical key. An in-flight external delivery may finish. On the replacement device, merge locally held details after the provider acknowledges the takeover and surface concurrent edits for review. Re-enroll other devices explicitly and require fresh consent for agent grants.

Run `python3 checks/recovery-vector.py` from the offline specification kit with Python 3 and OpenSSL available. The checker derives both expected public keys from public fixture bytes and independently verifies the example signature. [Recovery vector](device-recovery-vector.json) · [Standalone verifier](../../checks/recovery-vector.py)
