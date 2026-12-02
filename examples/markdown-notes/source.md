# Sprint 14 Planning — Meeting Notes

**Team:** Platform API · **Date:** Monday, 30 November 2026 · **Facilitator:** Dev Malhotra  
**Attendees:** Dev Malhotra, Sana Qureshi, Kabir Anand, Tanvi Joshi, Rahul Bedi

> **Goal for this sprint:** cut checkout latency below 250 ms (p95) and close out the legacy webhook migration. All names and numbers in this sample are fictional.

## 1. Decisions

1. **Adopt a checkout canary.** A synthetic add-to-cart and pay run every minute in both regions.
2. **Freeze new webhook consumers** on the old queue from 4 December; new work goes to the v2 queue only.
3. **Move the nightly reports job** off the primary database and onto a read replica.

## 2. Capacity

| Person | Days available | Focus | Notes |
| --- | ---: | --- | --- |
| Dev | 8 | Webhook migration | Out on 7 Dec |
| Sana | 10 | Checkout canary | Full sprint |
| Kabir | 9 | Reports on replica | Half day on 11 Dec |
| Tanvi | 10 | Latency profiling | Pairs with Sana |
| Rahul | 6 | On-call and bugs | Shared with Support |

Total capacity: **43 person-days**, with 6 held back for unplanned work.

## 3. Committed work

- [ ] **API-412** — Canary for checkout in both regions *(Sana, 5 days)*
- [ ] **API-418** — Move reports job to replica *(Kabir, 4 days)*
- [ ] **API-421** — Migrate 12 remaining webhook consumers *(Dev, 6 days)*
- [ ] **API-425** — Profile slow `GET /cart` calls *(Tanvi, 3 days)*
- [ ] **API-430** — Fix retry storm on payment timeouts *(Rahul, 3 days)*

## 4. Technical notes

The canary calls a dedicated test merchant so it never touches real orders. A minimal probe looks like this:

```python
import time, requests

def probe(base_url: str) -> float:
    start = time.perf_counter()
    cart = requests.post(f"{base_url}/cart", json={"sku": "CANARY-1"}, timeout=5).json()
    requests.post(f"{base_url}/pay", json={"cart": cart["id"], "method": "test"}, timeout=5)
    return (time.perf_counter() - start) * 1000  # milliseconds
```

Alert when the 5-minute p95 exceeds **250 ms** or when two probes in a row fail.

## 5. Risks

| Risk | Likelihood | Mitigation |
| --- | --- | --- |
| Replica lag makes reports stale | Medium | Show "data as of" time on every report |
| Webhook partners miss the freeze notice | Low | Email partners on 2 December; keep the old queue read-only for two weeks |
| Canary adds load to checkout | Low | One request per minute per region; test merchant has no side effects |

## 6. Action items

- **Sana** — draft the canary alert thresholds and share by Wednesday.
- **Kabir** — confirm replica capacity with the infrastructure team.
- **Dev** — send the partner notice about the webhook freeze.
- **Tanvi** — post the first latency profile in the team channel on Friday.

*Next planning session: Monday, 14 December 2026.*
