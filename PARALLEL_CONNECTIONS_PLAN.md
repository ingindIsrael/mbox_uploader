# Parallel Connections Implementation Plan

## Overview
Implement parallel IMAP connections to speed up MBOX uploads by 3-5x. This plan uses 5 concurrent connections, which is well within Gmail's 15-connection limit.

---

## Key Research Findings

### Gmail IMAP Rate Limits
- **Concurrent Connections**: Up to 15 simultaneous IMAP connections per account
- **Safety Margin**: Using 5 connections = 33% of limit (safe)
- **Bandwidth Limits**: Per-user upload/download limits (not publicly specified)
- **Error Codes**: 
  - "Too many simultaneous connections" (if >15)
  - 429 "Too Many Requests" (rate limit exceeded)
  - Temporary bandwidth restrictions

### Current Code Analysis
- **Checkpoint System**: NOT thread-safe (needs locking)
- **Upload Loop**: Sequential (one message at a time)
- **Error Handling**: Good for single connection, needs per-connection handling
- **OAuth Token Refresh**: Already has callback mechanism (good)

---

## Architecture Overview

### Current Flow (Sequential)
```
MBOX File → Parse → Message 1 → Upload → Message 2 → Upload → ...
```

### New Flow (Parallel)
```
MBOX File → Parse → Message Queue
                         ↓
            ┌────────────┼────────────┐
            ↓            ↓            ↓
    Connection 1   Connection 2   Connection 3
    Connection 4   Connection 5
            ↓            ↓            ↓
            └────────────┼────────────┘
                         ↓
              Thread-Safe Checkpoint
```

---

## Implementation Phases

### Phase 1: Thread-Safe Checkpoint System
**Goal**: Make checkpoint operations safe for concurrent access

**Changes**:
1. Add `threading.Lock()` to `UploadCheckpoint` class
2. Protect all read/write operations:
   - `is_message_processed()` - read with lock
   - `mark_message_processed()` - write with lock
   - `save()` - write with lock
   - `add_failed_message()` - write with lock
3. Batch checkpoint saves (reduce lock contention)
   - Save every N messages instead of every message
   - Use separate lock for batching

**Files to Modify**:
- `mbox_uploader/checkpoint.py`

**Complexity**: Low
**Risk**: Low
**Estimated Time**: 30 minutes

---

### Phase 2: Connection Pool Manager
**Goal**: Create and manage multiple IMAP connections

**Changes**:
1. Create `ImapConnectionPool` class:
   - Manages 5 `ImapUploader` instances
   - Each connection has its own OAuth token (shared, but independent)
   - Connection health tracking
   - Automatic connection replacement on failure
2. Connection initialization:
   - Create 5 connections on startup
   - Each connection authenticates independently
   - Share OAuth token refresh callback
3. Connection lifecycle:
   - Lazy initialization (create on first use)
   - Health checks (ping connection periodically)
   - Cleanup on shutdown

**Files to Create**:
- `mbox_uploader/connection_pool.py`

**Files to Modify**:
- `mbox_uploader/imap_client.py` (minor - ensure thread-safety)

**Complexity**: Medium
**Risk**: Medium
**Estimated Time**: 2-3 hours

---

### Phase 3: Parallel Upload Worker
**Goal**: Distribute messages across connections using thread pool

**Changes**:
1. Create `ParallelUploadWorker` class:
   - Uses `ThreadPoolExecutor` with 5 workers
   - Each worker gets messages from queue
   - Each worker uses one connection from pool
   - Handles errors per-worker
2. Message queue:
   - Use `queue.Queue` for thread-safe message distribution
   - Pre-load messages into queue (or use generator)
   - Workers pull messages until queue empty
3. Worker function:
   - Get message from queue
   - Get connection from pool
   - Upload message
   - Update checkpoint (thread-safe)
   - Handle errors (per-worker, don't stop others)

**Files to Create**:
- `mbox_uploader/parallel_uploader.py`

**Files to Modify**:
- `mbox_uploader/cli.py` (replace sequential upload with parallel)

**Complexity**: Medium-High
**Risk**: Medium
**Estimated Time**: 3-4 hours

---

### Phase 4: Error Handling & Coordination
**Goal**: Handle errors gracefully across parallel connections

**Changes**:
1. Per-connection error handling:
   - Each worker catches errors independently
   - Failed messages go to failed queue
   - Worker continues with next message
   - Don't stop other workers on single failure
2. Connection error handling:
   - If connection fails, mark as unhealthy
   - Replace connection from pool
   - Retry message on new connection
   - If all connections fail, pause and retry
3. OAuth token refresh coordination:
   - Use `threading.Lock()` for token refresh
   - Only one thread refreshes token
   - Other threads wait for refresh
   - Update all connections after refresh
4. Rate limit detection (basic):
   - Detect "Too many simultaneous connections" error
   - Reduce connection count temporarily
   - Back off and retry
   - Log rate limit events

**Files to Modify**:
- `mbox_uploader/parallel_uploader.py`
- `mbox_uploader/connection_pool.py`
- `mbox_uploader/imap_client.py` (enhance error detection)

**Complexity**: Medium
**Risk**: Medium
**Estimated Time**: 2-3 hours

---

### Phase 5: CLI Integration & Testing
**Goal**: Integrate parallel uploads into CLI and test

**Changes**:
1. CLI arguments:
   - `--parallel` flag (default: True)
   - `--connections N` (default: 5, max: 10)
   - `--sequential` flag (fallback to old method)
2. Progress reporting:
   - Update progress bar from multiple threads
   - Thread-safe progress counter
   - Show per-connection stats (optional, verbose mode)
3. Testing:
   - Test with 2-3 small MBOX files
   - Verify checkpoint thread-safety
   - Test connection failure scenarios
   - Test OAuth token refresh during upload
   - Test rate limit handling

**Files to Modify**:
- `mbox_uploader/cli.py`
- Add tests (optional but recommended)

**Complexity**: Low-Medium
**Risk**: Low
**Estimated Time**: 1-2 hours

---

## Safety Considerations

### Connection Count (5 connections)
- **Gmail Limit**: 15 connections
- **Our Usage**: 5 connections (33% of limit)
- **Safety Margin**: 10 connections remaining
- **Risk Level**: Low

### Bandwidth Considerations
- **Upload Size**: 6.69GB over ~41,913 messages
- **Average Message**: ~160KB
- **5 Connections**: ~800KB/s theoretical max
- **Risk**: May hit bandwidth limits with 5 connections
- **Mitigation**: Monitor for 429 errors, reduce connections if needed

### Error Recovery
- **Connection Failure**: Replace failed connection automatically
- **Rate Limit**: Detect and back off, reduce connections temporarily
- **Token Expiry**: Coordinated refresh across all connections
- **Checkpoint Safety**: Thread-safe, atomic file operations

---

## Error Handling Strategy

### Per-Connection Errors
- **Transient Errors**: Retry with exponential backoff (per connection)
- **Permanent Errors**: Mark message as failed, continue with next
- **Connection Errors**: Replace connection, retry message

### Global Errors
- **Rate Limits**: 
  - Detect 429 or "Too many connections"
  - Reduce connection count to 2-3
  - Back off for 1-5 minutes
  - Gradually increase back to 5
- **OAuth Token Expiry**:
  - One thread refreshes token (with lock)
  - Other threads wait
  - Update all connections after refresh
- **All Connections Failed**:
  - Pause all workers
  - Wait 30 seconds
  - Recreate connection pool
  - Resume uploads

### Error Logging
- Log per-connection errors (with connection ID)
- Log rate limit events
- Log connection pool health
- Track failed messages per connection

---

## Performance Expectations

### Current Performance
- **Speed**: 5-10 seconds per message
- **Total Time**: 30-40 hours for 41,913 messages
- **Bottleneck**: Network latency (sequential)

### Expected Performance (5 connections)
- **Speed**: 1-2 seconds per message (per connection)
- **Effective Speed**: 5-10 messages/second (5 connections × 1-2s)
- **Total Time**: 8-15 hours (3-5x speedup)
- **Bottleneck**: Bandwidth or Gmail rate limits

### Realistic Expectations
- **Best Case**: 8-10 hours (5x speedup)
- **Typical Case**: 12-15 hours (3-4x speedup)
- **Worst Case**: 20-25 hours (if rate limited, falls back to 2-3 connections)

---

## Rollback Plan

### If Rate Limits Hit
1. Automatically reduce to 2-3 connections
2. Continue with reduced parallelism
3. Log rate limit events

### If Errors Persist
1. Add `--sequential` flag to CLI
2. Fall back to single-connection upload
3. Keep parallel code for future use

### If Checkpoint Issues
1. Checkpoint uses atomic file operations (already safe)
2. Add file locking if needed
3. Verify checkpoint integrity on resume

---

## Implementation Order

1. **Phase 1** (Thread-Safe Checkpoint) - Foundation
2. **Phase 2** (Connection Pool) - Infrastructure
3. **Phase 3** (Parallel Upload Worker) - Core functionality
4. **Phase 4** (Error Handling) - Reliability
5. **Phase 5** (CLI Integration) - User interface

**Total Estimated Time**: 8-12 hours of development

---

## Testing Strategy

### Unit Tests
- Thread-safe checkpoint operations
- Connection pool creation/destruction
- Message queue distribution
- Error handling per connection

### Integration Tests
- Upload 100-1000 messages with 5 connections
- Test connection failure scenarios
- Test OAuth token refresh
- Test rate limit handling

### Real-World Test
- Start with small MBOX file (1000 messages)
- Monitor for errors
- Gradually increase to full 41,913 messages
- Monitor rate limits and adjust if needed

---

## Monitoring & Observability

### Metrics to Track
- Messages uploaded per connection
- Connection health (success/failure rate)
- Rate limit events
- OAuth token refresh events
- Checkpoint save frequency
- Overall upload speed (messages/second)

### Logging
- Per-connection logs (with connection ID)
- Rate limit warnings
- Connection pool health
- Error summaries

---

## Future Enhancements (Optional)

### Phase 6: Adaptive Connection Management
- Monitor error rates
- Automatically adjust connection count
- Optimize based on actual performance

### Phase 7: Advanced Rate Limit Handling
- Parse Retry-After headers
- Implement token bucket algorithm
- Predictive rate limit avoidance

### Phase 8: Connection Health Monitoring
- Track latency per connection
- Remove slow/unhealthy connections
- Automatic connection replacement

---

## Success Criteria

### Must Have
- ✅ 5 parallel connections working
- ✅ Thread-safe checkpoint
- ✅ 3-5x speedup
- ✅ Graceful error handling
- ✅ OAuth token refresh coordination

### Nice to Have
- ⭐ Rate limit detection
- ⭐ Adaptive connection management
- ⭐ Per-connection statistics
- ⭐ Connection health monitoring

---

## Risk Assessment

### Low Risk
- Thread-safe checkpoint (well-understood pattern)
- Connection pool (standard pattern)
- 5 connections (well under limit)

### Medium Risk
- Rate limits (mitigated by detection and backoff)
- Bandwidth limits (mitigated by monitoring)
- OAuth token coordination (mitigated by locking)

### Mitigation
- Start with 5 connections
- Monitor for errors
- Automatically reduce if rate limited
- Fall back to sequential if needed

---

## Next Steps

1. Review and approve this plan
2. Start with Phase 1 (Thread-Safe Checkpoint)
3. Implement phases sequentially
4. Test after each phase
5. Monitor real-world performance
6. Adjust based on actual results

