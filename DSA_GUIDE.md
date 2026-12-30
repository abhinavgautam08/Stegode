# Stegode DSA Guide (Beginner-Friendly)

A plain-English guide to every **Data Structure & Algorithm (DSA)** concept actually used inside **Stegode**. If you are learning Python, Django, or preparing for coding interviews, this shows how textbook DSA concepts power a real web app—without scary jargon.

---

## Quick Map: Where Each DSA Concept Lives

| DSA Concept | Simple Meaning | Where It's Used in Stegode | Time Complexity |
| --- | --- | --- | --- |
| **Hash Map (`dict` / Redis Cache)** | Label → value lookup box | **Upstash Redis** (`REDIS_URL`) or `LocMemCache` for rate limits (`utils/rate_limit.py`), QR login (`accounts/views.py`), chat online/typing status (`chat/views.py`), WebRTC signaling (`meetings/views.py`), site settings (`accounts/models.py`) | **O(1)** average |
| **Hash Set (`set`)** | Bag of unique items for instant "is it inside?" checks | Excluding friends/pending requests in search & deduplicating `@mentions` (`blog/views.py`) | **O(1)** lookup |
| **Sorted Cursor / Filter** | Ask only for items newer than the last ID you saw | Chat polling `?after=<last_id>` (`chat/views.py`) | **O(log n + k)** |
| **Sliding Window / Fixed Window Counter** | Count tries inside a time window, block if too high | Login, 2FA, QR, and OTP rate limiting (`utils/rate_limit.py`) | **O(1)** |
| **Queue / List + Pagination** | Show a small slice of items per page instead of everything | Blog feed (`Paginator(posts, 6)` in `blog/views.py`) & notifications (`[:50]` in `accounts/views.py`) | **O(page size)** |
| **String Scanning / Regex Parsing** | Find patterns in text (code blocks, links, `@names`) | Safe Markdown renderer (`blog/templatetags/stegode_text.py`) | **O(n)** |
| **Stack / Placeholders (Stash & Restore)** | Save pieces aside so later rules don't touch them | Stashing inline `` `code` `` before formatting bold/links (`blog/templatetags/stegode_text.py`) | **O(n)** |
| **Cryptographic Hashing (`SHA-256`)** | Turn any text into a fixed 32-byte fingerprint | Building a Fernet encryption key from `SECRET_KEY` (`utils/encryption.py`) | **O(n)** |
| **Database Index + Canonical Ordering** | Always store pairs in `(small_id, big_id)` order so duplicates can't exist | 1-to-1 chat room lookup (`Conversation.get_or_create_between` in `chat/models.py`) | **O(log n)** |
| **Client-Side Array Filtering** | Loop through a tiny list in the browser as you type | `Ctrl+K` Command Palette (`templates/base.html`) & Contributors leaderboard sort/filter (`templates/blog/contributors.html`) | **O(n)** / **O(n log n)** |
| **Subquery + Aggregation** | Combine multiple counts/lookups into 1 SQL query instead of a loop | Chat inbox (`chat/views.py` `inbox`) eliminating `2N+1` queries | **O(1)** queries |
| **Chunked Streaming (`iterator`)** | Process large tables in small fixed batches to save RAM | `logout_other_sessions` & session counter (`accounts/views.py`) | **O(1)** RAM |
| **Unified Diff (`difflib`)** | Compare old and new file lines to show `+` / `-` changes | Hub Pull Requests diff viewer (`hub/views.py` `pr_detail`) | **O(n + m)** typical |
| **Bucket Counting (Date Hash Map)** | Count how many commits happened on each `YYYY-MM-DD` date | Year commit heatmap (`templates/accounts/profile.html` & `public_profile.html`) | **O(n)** |

---

## Step-by-Step Explanations (With Real Code)

### 1. Hash Map (Dictionary / Cache) — Instant **O(1)** Lookup
Think of a **Hash Map** like a locker room: if you know the locker number (the *key*), you open it immediately without checking every other locker.

- **QR Login (`accounts/views.py`):** Each QR code gets a secret random token key (`qr_login:<token>`) pointing to `{'status': 'pending', 'user_id': None}`. Checking or claiming it takes **O(1)** time, and we delete it right after use so it works only once.
- **Online & Typing Status (`chat/views.py`):** Instead of writing to the database every second, we save tiny expiring keys (`chat_online:<user_id>` for 60s, `chat_typing:<convo_id>:<user_id>` for 5s).
- **Rate Limiter (`utils/rate_limit.py`):** Stores `rl:<bucket>:<ip> -> count`. One lookup tells us if a bot is spamming login or OTPs.
- **WebRTC Signaling Relay (`meetings/views.py`):** Keeps active peers (`meeting_peers:<code>`) and pending offer/answer/ICE queues (`meeting_inbox:<code>:<peer>`) in Redis/cache with short 30s TTLs — zero database writes.

### 2. Hash Set (`set`) — Instant **O(1)** Duplicate & Membership Check
Checking `if x in my_list` scans item by item (**O(n)**). Checking `if x in my_set` jumps straight to the answer (**O(1)**).

- **Friend Exclusion in Search (`blog/views.py`):** We collect `friend_ids`, `sent_ids`, and `received_ids` as `set`s so checking each search result is instant instead of running a database query per user (avoiding the classic **N+1 query bug**).
- **`@mention` Notifications (`blog/views.py`):** Putting mentioned usernames in a `set` ensures mentioning `@alice` three times in one comment sends **only one** notification.

### 3. Canonical Pair Ordering — Preventing Duplicate Chats
In `chat/models.py`:
```python
u1, u2 = (a, b) if a.id < b.id else (b, a)
return cls.objects.get_or_create(user1=u1, user2=u2)
```
Why this simple `if` is clever:
- Whether **Alice messages Bob** or **Bob messages Alice**, both produce the exact same `(smaller_id, larger_id)` pair.
- Combined with `unique_together = ('user1', 'user2')`, two users can **never** accidentally create two separate chat threads.

### 4. Cursor-Based Fetching — Fast Chat Polling
Instead of re-downloading all 500 messages every 4 seconds, the browser remembers `lastId` and asks:
```text
GET /chat/12/messages/?after=42
```
The database filters `id__gt=42` — returning only brand-new messages (**O(log n + k)** where `k` is the number of new messages).

### 5. Single-Pass Text Parsing & Placeholder Stashing
In `blog/templatetags/stegode_text.py`, we format user posts **safely** in three simple steps:
1. **Escape HTML first** (`escape()`), so `<script>` becomes harmless text.
2. **Stash inline `` `code` ``** into a list (`code_slots`) and leave markers like `@@CODE0@@`, so `*` or `@` inside code isn't accidentally turned into italics or links.
3. **Restore the stashed code** back into place at the end.

That guarantees clean output in **O(n)** linear time (proportional to post length).

### 6. Fixed-Window Rate Limiting — Stopping Brute Force
In `utils/rate_limit.py`:
```python
key = f"rl:{bucket}:{identifier}"
attempts = cache.get(key, 0)
if attempts >= limit:
    return True
cache.set(key, attempts + 1, timeout=window_seconds)
return False
```
In plain English: *"Count how many times this IP tried in the last 5 minutes. If they hit the limit, politely ask them to wait."*

### 7. Cryptographic Randomness & Hashing
- **OTP & QR Tokens:** We use Python's `secrets` module (not `random`), because `random` is predictable and unsafe for passwords or login codes.
- **Key Derivation (`utils/encryption.py`):** `hashlib.sha256(SECRET_KEY)` turns Django's secret into a fixed 32-byte key required by **Fernet** (AES + HMAC encryption) so 2FA secrets stay encrypted at rest.

---

## Rules for Contributors

When writing new features for Stegode:
1. **Prefer clarity over clever tricks.** Code is read far more often than it is written.
2. **Avoid N+1 database queries.** Use `select_related()`, `set()`, and `Paginator` instead of looping database calls.
3. **Use `cache` for tiny temporary data** (online dots, typing pings, counters, API stats) so SQLite stays fast on low-RAM hosting.
4. **Always use `secrets` for tokens/OTPs** — never `random`.
5. **Comment *why*, not *what*.** One short plain-English line helps every future contributor understand your thinking instantly.

Happy coding! Read [ARCHITECTURE.md](ARCHITECTURE.md) next to see how all apps fit together.
