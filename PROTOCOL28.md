# Study 28 prospective comparison

Compare uncached Study 26, fixed Study 27 LRU and adaptive admission at four replay slots per cached controller. Use independent SQLite histories built from 26 majority worlds, seeds 281000 through 281025. Inspect a single transfer, a one-pass scan, one repeated transfer, alternating hot pairs separated by scans, a changing hot set and a cycle larger than capacity. Require identical full views for every request. Count hits, misses, admissions, evictions and retained encoded bytes. No prior workload labels are available to the controller.

Measure wall time with fresh controllers and nine rounds rotating arm order, library warmed and setup excluded. Use a separate pass for Python allocations with tracemalloc and report retained and peak bytes. Keep timing out of CI. Record raw measurements on both Python versions. Check memory limits and invalidation. No change to the default path. Compare speed and footprint separately and report regressions.
