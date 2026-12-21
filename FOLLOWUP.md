# Additional stress test | Declared after viewing the primary results

Use all 96 layouts from new seeds 62000–62023, same four generators. Keep the primary challenger and seven policies unchanged. Run the actual parent processes and check all recorded withdrawals. This is a fresh sample from the same design, not external validation. Reapply the original six comparisons and leave-one-seed-out rule.

Add two simpler target-aware selectors. Neighbors maximizes the number of targets at Hamming distance one, breaking ties by pool order. Kernel maximizes the sum over targets of 2 raised to (6 minus Hamming distance), using the same tie break. Both see the same candidate and target positions without labels. Score these as simulated withdrawals using the known environment and the confirmed rule that a single mismatch blocks every target. They are not additional live Zero calls. For these two additional comparisons use the same gate and report separately.

Check tie sensitivity with 32 deterministic shuffled permutations of each pool for the challenger and new controls. Fix scoring, permute only tie order. Also report exact uniform-random expectations over all eligible inputs. Do not use these analyses for tuning or revisions.
