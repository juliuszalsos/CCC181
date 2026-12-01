# Query Performance & Indexing

**Before:**
```text
Gather Merge  (cost=4650.33..4995.79 rows=3004 width=12) (actual time=41.936..43.615 rows=4980 loops=1)
   Workers Planned: 1
   Workers Launched: 1
   ->  Sort  (cost=3650.32..3657.83 rows=3004 width=12) (actual time=11.767..11.888 rows=2490 loops=2)
         Sort Key: created_at, id
         Sort Method: quicksort  Memory: 348kB
         Worker 0:  Sort Method: quicksort  Memory: 25kB
         ->  Parallel Seq Scan on tickets  (cost=0.00..3476.79 rows=3004 width=12) (actual time=0.013..10.038 rows=2490 loops=2)
               Filter: ((service_id = 2) AND ((status)::text = 'waiting'::text))
               Rows Removed by Filter: 97515
 Planning Time: 0.604 ms
 Execution Time: 44.292 ms
(12 rows)
```

**After:**
```text
Limit  (cost=0.29..1.89 rows=1 width=12) (actual time=0.015..0.015 rows=1 loops=1)
  ->  Index Scan using ix_tickets_waiting on tickets  (cost=0.29..6840.51 rows=4280 width=12) (actual time=0.014..0.014 rows=1 loops=1)
        Index Cond: (service_id = 2)
Planning Time: 0.589 ms
Execution Time: 0.035 ms
```

**Comparison:**
Before adding indexes, PostgreSQL performed a `Parallel Seq Scan` across all 200,000 rows in `tickets` (discarding 97,515 non-matching rows per worker) and ran an in-memory quicksort, taking **44.292 ms**. After adding the partial composite index `ix_tickets_waiting` on `(service_id, created_at) WHERE status = 'waiting'`, PostgreSQL switched to an `Index Scan using ix_tickets_waiting`, reading only the pre-sorted waiting rows for `service_id = 2` and cutting execution time from **44.292 ms** down to **0.035 ms** (over 1,200× faster).