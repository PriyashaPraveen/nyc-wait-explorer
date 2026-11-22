---
name: Parquet category compatibility
description: Distinguish harmless pandas category label storage changes from cache data loss.
---

Treat categorical label storage as distinct from category semantics when checking Parquet compatibility.

**Why:** In the project runtime, pandas string-backed category labels return from PyArrow Parquet as object-backed labels even though values, category ordering, and the ordered flag survive. Requiring identical label storage would reject a readable cache.

**How to apply:** Normalize only category label storage during comparisons. Continue checking that columns remain categorical and that category labels, ordering, values, nulls, and numeric/timestamp types survive.
