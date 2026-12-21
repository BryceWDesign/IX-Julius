# Exploratory ordering study

After the main experiment, draw ten fresh suites 142000 through 142009. Hide block identity from the ordering heuristic. Shuffle the six source tasks. Estimate roughness as the fraction of one-bit neighboring training pairs with different labels. Place the three lowest fractions first, breaking ties by shuffled order. Compare supplied ordering, shuffled order, heuristic order, raw inputs and a guard that chooses raw if any two-input table fits current training perfectly, otherwise the inferred chain. Use the same audit points and nested 16 and 32 training examples. No retries after audit.

Each two-stage arm still scores 29,790 table partitions. The ordering heuristic additionally checks 2,268 training pairs per suite. The guard examines up to 15 more tables per task. Both the number and sizes of the blocks remain supplied. This separate test does not modify the primary comparison.
