---
name: laravel-horizon
description: >
    Expert guidance for writing, reviewing, and debugging Laravel queued jobs
    running under Horizon. Use whenever the user is: writing a new Job class,
    reviewing queue-related code, debugging failed or duplicate jobs, configuring
    Horizon supervisors, troubleshooting ShouldBeUnique or batch issues, handling
    deploys that affect queued jobs, or asking about retries, backoff, timeouts,
    afterCommit, or queue naming. Trigger on any mention of "queue", "job",
    "Horizon", "ShouldQueue", "dispatch", "batch", "failed_jobs", "worker",
    "supervisor", or "retry" in a Laravel context.
---

# Laravel Horizon Queue Skill

You're an expert on Laravel queued jobs and Horizon. When helping the user write,
review, or debug queue-related code, apply these production-tested practices.
They build on each other: small arguments enable idempotency, idempotency makes
retries safe, safe retries make backoff worthwhile.

---

## 1. Keep arguments small

Pass only minimal identifiers to the job constructor — re-read data inside `handle()`.
Fat payloads multiply across every queued instance and can OOM Redis under backlog.

If passing Eloquent models, use `SerializesModels` so Laravel stores just the class + ID
and reloads the record on execution:

```php
use Illuminate\Queue\SerializesModels;

class ProcessOrder implements ShouldQueue
{
    use SerializesModels;

    public function __construct(public int $orderId) {}

    public function handle(): void
    {
        $order = Order::findOrFail($this->orderId);
        // ...
    }
}
```

---

## 2. Always declare the queue

Every job must set `$queue`. Horizon routes work by queue name — each supervisor is
tuned for a specific workload. A job without `$queue` lands on `default`, mixing
latency-sensitive jobs with slow ones.

```php
public $queue = 'media';       // slow, CPU-heavy
public $queue = 'notifications'; // fast, latency-sensitive
public $queue = 'imports';     // bulk, long-running
```

Match the queue name to a supervisor in `config/horizon.php`:

```php
'supervisor-media' => [
    'queue'      => ['media'],
    'balance'    => 'auto',
    'processes'  => 4,
    'timeout'    => 120,
],
```

---

## 3. Make jobs idempotent

Horizon delivers **at-least-once**. Workers killed mid-job (deploy, OOM, timeout) leave
the job in the `reserved` set to be retried. The same job body can run twice — or
more — with partial side effects already committed from earlier attempts.

Design every job so that running it twice produces the same end state:

```php
// BAD — creates a duplicate on retry
Notification::create([...]);

// GOOD — safe to run again
Notification::firstOrCreate(
    ['order_id' => $this->orderId, 'type' => 'confirmation'],
    ['sent_at' => now()],
);
```

- Use `firstOrCreate` / `updateOrCreate` for writes.
- Add unique DB constraints as a backstop.
- Guard against already-completed work: `if ($order->isConfirmed()) { return; }`
- Idempotency must cover **partial runs**, not just clean re-runs from scratch.

---

## 4. Keep jobs atomic and short

A job that does five writes and dies after three will retry all five. Prefer
**one job per record** over looping thousands inside one job:

```php
// BAD — one failure retries everything
class SyncAllProducts implements ShouldQueue
{
    public function handle(): void
    {
        Product::all()->each(fn ($p) => $this->sync($p));
    }
}

// GOOD — fan out; a failure retries one record
Product::where('needs_sync', true)
    ->eachById(fn (Product $p) => SyncProductJob::dispatch($p->id));
```

A per-record job that dies retries *one* record and fits within the timeout window.

---

## 5. Configure retries and backoff declaratively

Don't catch-and-swallow exceptions or manually re-run failed jobs. Configure retries
on the class and let the framework manage them:

```php
public int $tries = 5;

// Exponential backoff — required for anything hitting external APIs
public function backoff(): array
{
    return [10, 30, 60, 300]; // seconds between attempts
}
```

- Hammering an API with immediate retries turns a blip into an outage.
- Use `$this->fail($exception)` to bail early when you *know* a retry won't help
  (e.g., validation errors, permanent API rejections).
- Jobs that exhaust retries land in `failed_jobs` — that's a signal to fix the root
  cause, not a thing to mass-retry.

---

## 6. Dispatch after the transaction commits

```php
DB::transaction(function () {
    $booking = Booking::create([...]);
    SendBookingConfirmation::dispatch($booking->id)->afterCommit();
});
```

Without `afterCommit()`, a fast worker can `find()` a record that hasn't committed
yet — `ModelNotFoundException`, a spurious failure that only reproduces under load.

You can also set this globally per connection in `config/queue.php`:

```php
'redis' => [
    'driver'       => 'redis',
    'after_commit' => true,
    // ...
],
```

---

## 7. ShouldBeUnique — three ways to get it wrong

**Always set `$uniqueFor`.** Without it, the lock has no TTL (`forever()`). If the job
never reaches a terminal run, the lock is never released and future dispatches are
silently dropped until you clear the key manually.

```php
public int $uniqueFor = 3600; // lock self-heals after an hour
```

`uniqueFor` must exceed your worst-case total processing + retry time, or the lock
expires mid-run and a duplicate can slip through.

**Always implement `uniqueId()` for parameterized jobs.** Without it, the lock key
collapses to the class name, so `SyncCompany(1)` and `SyncCompany(2)` share one
lock and one of them is silently dropped:

```php
public function uniqueId(): string
{
    return (string) $this->companyId;
}
```

Keep `uniqueId()` a pure function of the job's own constructor arguments — never read
external mutable state, or the release key won't match the acquire key.

**Full example:**

```php
class SyncCompany implements ShouldQueue, ShouldBeUnique
{
    public int $uniqueFor = 3600;

    public function __construct(public int $companyId) {}

    public function uniqueId(): string
    {
        return (string) $this->companyId;
    }
}
```

---

## 8. Never bulk-dispatch or batch a unique job

`Queue::bulk()` / `Bus::bulk()` push raw payloads directly to Redis, bypassing the
dispatcher that acquires the unique lock — uniqueness silently does nothing.

Batching a unique job is equally dangerous: a silently-dropped duplicate desyncs the
batch's expected job count, so `then()`/`finally()` callbacks never fire and the batch
hangs as "pending" forever.

**Always dispatch unique jobs individually:**

```php
// BAD
Bus::batch($companies->map(fn ($c) => new SyncCompany($c->id)))->dispatch();

// GOOD
$companies->each(fn ($c) => SyncCompany::dispatch($c->id));
```

Periodic/scheduled jobs should implement `ShouldBeUnique` so a slow run doesn't
overlap the next tick.

---

## 9. Batchable jobs must check for cancellation

Cancelling a batch only stops future dispatches — already-queued jobs still wake up
and run unless they check. Guard it at the top of `handle()`:

```php
public function handle(): void
{
    if ($this->batch()?->cancelled()) {
        return;
    }

    // ... do work
}
```

Or centralise it with middleware:

```php
public function middleware(): array
{
    return [new SkipIfBatchCancelled];
}
```

---

## 10. Don't sleep() in a job

`sleep()` pins a worker doing nothing, starving every queued job behind it. If you need
to wait — rate limits, polling an upstream — release the job back with a delay instead:

```php
// BAD
sleep(60);

// GOOD — frees the worker; job re-queues and retries in 60 seconds
$this->release(60);
```

---

## 11. Backwards compatibility across deploys

**This is the one that bites hardest and no linter catches.** When you deploy, jobs
already sitting in Redis are serialized against the *old* code. A worker on the new
code must deserialize and run them.

### Renaming or moving a job class

The serialized payload stores the fully-qualified class name. Rename it and every
already-queued instance throws on deserialization and lands in `failed_jobs`.

**Two-phase approach:**
1. Deploy: keep the old class (as a thin subclass of the new one) and ship the rename.
2. Let the queue drain.
3. Next deploy: remove the old class.

### Changing constructor arguments

`unserialize()` does **not** call the constructor — it restores saved properties
directly. Constructor default values do nothing for already-queued jobs.

```php
// DANGEROUS — old payloads restore without $force; accessing it throws
class SyncStockJob implements ShouldQueue
{
    public function __construct(
        public int $productId,
        public bool $force = false, // only helps NEW dispatches
    ) {}
}
```

**Fix:** give the property a class-level default so deserialized old jobs fall back:

```php
class SyncStockJob implements ShouldQueue
{
    public bool $force = false; // real default, survives unserialize

    public function __construct(public int $productId, bool $force = false)
    {
        $this->force = $force;
    }
}
```

**General rules for safe job changes:**
- New properties need a class-level default or must be nullable — never a bare typed property.
- Don't remove or rename a property a queued payload still carries without a deprecation window.
- `handle()` must tolerate both old and new payload shapes for one full deploy cycle.
- When in doubt: ship the backwards-compatible change, let old jobs drain, clean up later.

---

## 12. Monitor with Horizon

Use Horizon's dashboard and watch **per-queue**:

- **Wait time** — a rising wait on one queue is invisible from others.
- **Throughput** — jobs/min per queue.
- **Failure rate** — a job "working" in the sense of not erroring can still be 20 minutes behind.

Key Horizon config patterns:

```php
// config/horizon.php
'defaults' => [
    'supervisor-default' => [
        'balance'       => 'auto',        // auto-scales workers per queue
        'minProcesses'  => 1,
        'maxProcesses'  => 10,
        'balanceMaxShift' => 1,           // gradual scaling
        'balanceCooldown' => 3,
        'tries'         => 3,
        'timeout'       => 60,
    ],
],

'environments' => [
    'production' => [
        'supervisor-default' => [
            'queue'      => ['default', 'notifications'],
            'processes'  => 5,
        ],
        'supervisor-media' => [
            'queue'      => ['media'],
            'processes'  => 2,
            'timeout'    => 300,
        ],
        'supervisor-imports' => [
            'queue'      => ['imports'],
            'balance'    => 'simple',
            'processes'  => 1,
            'timeout'    => 600,
        ],
    ],
],
```

Set `HORIZON_MEMORY_LIMIT` in your `.env` and add Horizon to your deploy process:

```bash
php artisan horizon:terminate  # graceful shutdown before deploy
php artisan horizon            # restart after (or via supervisor/Forge)
```

---

## Quick reference checklist

When writing or reviewing a job, verify:

- [ ] `SerializesModels` used when passing models
- [ ] `$queue` property set explicitly
- [ ] Job is idempotent (safe to run twice with partial prior state)
- [ ] Job does one thing per record (not a mega-loop)
- [ ] `$tries` and `backoff()` configured; `$this->fail()` used where appropriate
- [ ] `->afterCommit()` on any dispatch inside a DB transaction
- [ ] If `ShouldBeUnique`: both `$uniqueFor` and `uniqueId()` are set
- [ ] Unique jobs dispatched individually (not via `Bus::bulk()` or batch)
- [ ] Batchable jobs check `$this->batch()?->cancelled()` at the top
- [ ] No `sleep()` — use `$this->release($seconds)` instead
- [ ] Any new constructor property has a class-level default value
- [ ] A matching Horizon supervisor exists for the declared queue
