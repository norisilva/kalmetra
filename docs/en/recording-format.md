# Recording format

**English** | [Português (Brasil)](../pt-BR/recording-format.md)

Kalmetra saves every game session to its own `.f1pcap` file, format version 2. This page is enough to read a recording without Kalmetra.

## File names

```
2026-12-13_14-05-09_f1_25_race_jeddah_bc669339a25c924e.f1pcap
└─ start time ──────┘ └game┘ └type┘└track┘ └─ session ────┘
```

| Part | Meaning |
|---|---|
| start time | Local time of the first packet, `YYYY-MM-DD_HH-MM-SS` |
| game | Game id: `f1_25` |
| type, track | What the session was, decided by most of its session packets: `race_jeddah`, `one-shot-qualifying_miami`, `time-trial_monza`. Left out when the session sent no session packet |
| session | Session label from the game. For F1 25, `m_sessionUID` in 16 hex digits |
| `_part2`, `_part3`… | Packets of a session that arrived after its recording was already saved |
| `_interrupted` | Recovered after the recorder stopped unexpectedly, and classified from the packets it kept. Complete and readable; packets the recorder had not yet written, or that a power cut damaged, are missing. A recording with no packet left is deleted |
| `.f1pcap.part` | Recording in progress. Kalmetra turns leftovers into `_interrupted` files on the next start |
| `.claim` | Marks a file a Kalmetra process is writing or recovering, so no other one touches it. Removed when that process finishes; a leftover one is harmless |

Codes use `-` between words and never contain `_`. To read a name, take the start time (the first 19 characters) and split the rest at `_` from the end: `interrupted` and `partN` when present, then the session. What is left is the game id (today only `f1_25`), followed by the type and the track when the session was classified. A code the game sends that Kalmetra does not know keeps its number, as in `track-99`.

F1 25 codes:

- Session type: `practice-1`, `practice-2`, `practice-3`, `short-practice`, `qualifying-1`, `qualifying-2`, `qualifying-3`, `short-qualifying`, `one-shot-qualifying`, `sprint-shootout-1`, `sprint-shootout-2`, `sprint-shootout-3`, `short-sprint-shootout`, `one-shot-sprint-shootout`, `race`, `race-2`, `race-3`, `time-trial`, `unknown`
- Track: `melbourne`, `shanghai`, `sakhir`, `catalunya`, `monaco`, `montreal`, `silverstone`, `hungaroring`, `spa`, `monza`, `singapore`, `suzuka`, `abu-dhabi`, `texas`, `brazil`, `austria`, `mexico`, `baku`, `zandvoort`, `imola`, `jeddah`, `miami`, `las-vegas`, `losail`, `silverstone-reverse`, `austria-reverse`, `zandvoort-reverse`, `madrid`

A recorder restart in the middle of a session starts a new file with a new start time for the same session.

## Layout

All numbers are little-endian.

### Header, 12 bytes, uncompressed

| Offset | Size | Field |
|---|---|---|
| 0 | 6 | Magic `F1UDP\0` |
| 6 | 1 | Flags. Bits 0-3: compression, `2` = one LZMA stream for the whole body. Bits 4-7: reserved |
| 7 | 1 | Version. Bit 7: `1` = little-endian. Bits 4-6: major version, `2`. Bits 0-3: minor version, `0` |
| 8 | 4 | Packet count, `uint32` |

### Body

One XZ stream (LZMA2). Decompressed, it is a sequence of frames:

| Size | Field |
|---|---|
| 8 | Receive time, `float64`, seconds since the Unix epoch |
| 4 | Packet length, `uint32` |
| n | The UDP packet exactly as the game sent it |

## Reading it in Python

```python
import lzma, struct

with open("recording.f1pcap", "rb") as f:
    magic, flags, version, count = struct.unpack("<6sBBI", f.read(12))
    body = lzma.decompress(f.read())

position = 0
while position < len(body):
    received_at, length = struct.unpack_from("<dI", body, position)
    packet = body[position + 12 : position + 12 + length]
    position += 12 + length
```

## What a recording contains

- Every packet of one session, in arrival order, including the repeated final results.
- Only packets in the 2026 telemetry format with a known packet id and a session. Menu packets, with session UID 0, are not recorded.
